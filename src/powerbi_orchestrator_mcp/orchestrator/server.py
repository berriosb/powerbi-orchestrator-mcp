"""MCPServer entrypoint - core orchestration tools, HTTP/stdio bootstrap, and tool re-exports.

Implements spec sections 3.1, 3.2, 3.3 of ``specs/01-orchestrator.md`` on top of
the MCP Python SDK v2 (``MCPServer``).

Plans created by ``plan_change`` are persisted in the SQLite-backed
``PlanStore`` with a bounded LRU cache in memory (``PLAN_CACHE_MAX_ENTRIES``)
and per-owner isolation. Domain tools are modularized under
``orchestrator/server_modules/`` and re-exported here so existing imports and
inspection hooks continue to work unchanged.
"""

from __future__ import annotations

import asyncio
import contextvars
import json
import os
import re
from collections import OrderedDict
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from mcp.server.mcpserver import Context
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field

from powerbi_orchestrator_mcp import __version__
from powerbi_orchestrator_mcp.cloud.auth import resolve_auth_mode

if TYPE_CHECKING:
    from powerbi_orchestrator_mcp.orchestrator.transport import HttpConfig

from powerbi_orchestrator_mcp.orchestrator.audit import AuditLog
from powerbi_orchestrator_mcp.orchestrator.audit_guard import (
    AuditUnavailableError,
    _fail_closed,
    audited,
)
from powerbi_orchestrator_mcp.orchestrator.authorization import (
    requires_scope,
)
from powerbi_orchestrator_mcp.orchestrator.context import (
    EngineStatus,
    SessionContext,
    SessionStore,
    Target,
)
from powerbi_orchestrator_mcp.orchestrator.elicitation import (
    ElicitationChoice,
    ElicitationRequest,
)
from powerbi_orchestrator_mcp.orchestrator.elicitation import (
    elicit as _elicit,
)
from powerbi_orchestrator_mcp.orchestrator.engine_detector import detect_all_engines
from powerbi_orchestrator_mcp.orchestrator.identifiers import (
    make_target_id,
    new_execution_id,
    new_rollback_handle,
    new_session_id,
)
from powerbi_orchestrator_mcp.orchestrator.plan_executions import (
    PlanExecution,
    PlanExecutionState,
    PlanExecutionStore,
)
from powerbi_orchestrator_mcp.orchestrator.plan_executions import (
    reconcile_orphan_executions_on_boot as reconcile_orphan_executions_on_boot,
)
from powerbi_orchestrator_mcp.orchestrator.plan_models import (
    EstimatedChanges,
    Plan,
    PlanOptions,
    PlanStep,
    PlanValidationError,
    RiskThresholdExceededError,
    UnknownTemplateError,
)
from powerbi_orchestrator_mcp.orchestrator.plan_store import PlanStore
from powerbi_orchestrator_mcp.orchestrator.planner import PlanBuilder
from powerbi_orchestrator_mcp.orchestrator.rollback import (
    NoRollbackAvailableError,
    RollbackEngine,
    RollbackResult,
    StepExecutor,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules._app import (
    MCP_INSTRUCTIONS as MCP_INSTRUCTIONS,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules._app import (
    _parse_json_arg as _parse_json_arg,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules._app import (
    mcp as mcp,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.annotations import (
    TOOL_ANNOTATIONS as TOOL_ANNOTATIONS,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.annotations import (
    tool_annotations,
)
from powerbi_orchestrator_mcp.orchestrator.step_executor import (
    get_default_registry,
)

# ---------------------------------------------------------------------------
# Output schemas (spec sections 3.1-3.3)
# ---------------------------------------------------------------------------


class ConnectResult(BaseModel):
    """Output schema for connect_target (spec section 3.1)."""

    session_id: str
    engines_available: dict[str, EngineStatus]
    warnings: list[str] = Field(default_factory=list)


class PlanResult(BaseModel):
    """Output schema for plan_change (spec section 3.2)."""

    plan_id: str
    plan_yaml: str
    steps: list[dict[str, Any]] = Field(default_factory=list)
    risk_score: float = Field(ge=0.0, le=1.0, default=0.0)
    estimated_changes: EstimatedChanges = Field(default_factory=EstimatedChanges)


class ApplyResult(BaseModel):
    """Output schema for apply_plan (spec section 3.3)."""

    result: str = "success"
    executed_steps: list[dict[str, Any]] = Field(default_factory=list)
    failed_step: dict[str, Any] | None = None
    rollback_steps_executed: list[dict[str, Any]] = Field(default_factory=list)
    rollback_handle: str | None = None
    artifacts_changed: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Module-level state (MVP in-memory plan + active session)
# ---------------------------------------------------------------------------

# The in-memory plan cache is an optimisation, not the source of truth:
# the plan store is. An evicted plan is still reachable through the
# store, so the cache can be bounded — which it has to be, because a
# long-running server would otherwise hold every plan it ever made,
# each with its full YAML and step list.
PLAN_CACHE_MAX_ENTRIES = 256

_plans: OrderedDict[str, Plan] = OrderedDict()
_plan_owners: dict[str, str] = {}
_plan_store = PlanStore()


def _cache_plan(plan: Plan, owner: str) -> None:
    """Put a plan in the cache, evicting the least recently used one."""
    _plans[plan.id] = plan
    _plan_owners[plan.id] = owner
    _plans.move_to_end(plan.id)
    while len(_plans) > PLAN_CACHE_MAX_ENTRIES:
        evicted, _ = _plans.popitem(last=False)
        _plan_owners.pop(evicted, None)


def _owner_now() -> str:
    from powerbi_orchestrator_mcp.orchestrator.authorization import (
        LOCAL_IDENTITY,
        current_identity,
    )

    return current_identity() or LOCAL_IDENTITY


def _owned_plan(plan_id: str) -> Plan | None:
    """Fetch a plan only if the current principal owns it.

    Both the in-memory cache and the store are filtered, so a plan created
    by one principal cannot be executed by another that knows its id.
    """
    from powerbi_orchestrator_mcp.orchestrator.authorization import LOCAL_IDENTITY

    owner = _owner_now()
    cached = _plans.get(plan_id)
    if cached is not None and _plan_owners.get(plan_id, LOCAL_IDENTITY) == owner:
        _plans.move_to_end(plan_id)
        return cached
    # The cache is bounded and the store is the source of truth, so a
    # plan that was evicted is still reachable here.
    return _plan_store.get(plan_id, owner=owner)


_session_state: dict[str, str | None] = {"active_id": None}
_active_session_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "active_session_id", default=None
)


def get_active_session_id() -> str | None:
    session_id = _active_session_var.get()
    if session_id is not None:
        return session_id
    from powerbi_orchestrator_mcp.orchestrator.transport import current_caller_claims

    if current_caller_claims() is not None or os.environ.get("PBI_TRANSPORT") == "http":
        return None
    return _session_state["active_id"]


def set_active_session_id(session_id: str | None) -> None:
    _active_session_var.set(session_id)
    from powerbi_orchestrator_mcp.orchestrator.transport import current_caller_claims

    if current_caller_claims() is None and os.environ.get("PBI_TRANSPORT") != "http":
        _session_state["active_id"] = session_id


def _reset_server_state() -> None:
    from powerbi_orchestrator_mcp.cloud.fabric_client import reset_shared_fabric_resilience

    _plans.clear()
    _plan_owners.clear()
    _session_state["active_id"] = None
    _active_session_var.set(None)
    reset_shared_fabric_resilience()


# ---------------------------------------------------------------------------
# connect_target (spec §3.1 + §11 matrix)
# ---------------------------------------------------------------------------

_TARGET_TYPES = frozenset({"pbi_desktop", "fabric_workspace", "pbip_folder", "pbix_file"})
_AUTH_MODES = frozenset({"interactive", "service_principal"})
_FABRIC_ID_PATTERN = re.compile(r"^[A-Za-z0-9-]{6,64}$")


def _validate_target_ref(target_type: str, target_ref: str) -> str | None:
    """Return a warning string if the ref looks malformed for the type.

    Returns ``None`` if OK, or a human-readable warning to surface in
    ``ConnectResult.warnings``. The function does NOT raise: connect_target
    succeeds and the warning is surfaced to the agent.
    """
    if target_type in ("pbip_folder", "pbix_file"):
        from powerbi_orchestrator_mcp.validation.path_safety import (
            FORBIDDEN_SYSTEM_PATHS,
        )

        resolved = Path(target_ref).resolve()
        resolved_str = str(resolved)
        for forbidden in FORBIDDEN_SYSTEM_PATHS:
            if resolved_str == forbidden or resolved_str.startswith(forbidden + "/"):
                return f"{target_type} refers to forbidden system path: {target_ref}"
        if not resolved.exists():
            return f"{target_type} path does not exist: {target_ref}"
        return None
    if target_type == "fabric_workspace":
        if not _FABRIC_ID_PATTERN.match(target_ref):
            return f"fabric_workspace ref should be a workspace ID, got {target_ref!r}"
        return None
    if target_type == "pbi_desktop":
        # We can't probe Desktop from the server loopback here — defer
        # the connectivity check to the actual adapter call.
        return None
    return None


def _detect_engine_warnings(engines: dict[str, EngineStatus]) -> list[str]:
    """Compose user-facing warnings about missing engines."""
    missing = [name for name, s in engines.items() if not s.available]
    if not missing:
        return []
    return [
        f"engine {name!r} unavailable: {engines[name].reason_unavailable or 'unknown reason'}"
        for name in missing
    ]


@mcp.tool(annotations=tool_annotations("connect_target"))
@requires_scope("connect_target")
@audited("connect_target")
async def connect_target(
    target_type: str,
    target_ref: str,
    auth_mode: str | None = None,
    tenant_id: str | None = None,
) -> ConnectResult:
    """Connect to a Power BI target and initialize an orchestrator session.

    Use this tool when the user asks to:
    - Connect to a Power BI Desktop session, Fabric workspace, PBIP folder, or PBIX file.
    - Start an interactive session to inspect or modify Power BI assets.

    Args:
        target_type: One of "pbi_desktop", "fabric_workspace", "pbip_folder", "pbix_file".
        target_ref: Reference path (for PBIP/PBIX) or workspace UUID (for Fabric).
        auth_mode: "interactive" (browser login) or "service_principal". When
            omitted, ``PBI_AUTH_MODE`` is used, falling back to "interactive".
        tenant_id: Azure AD tenant ID (required when auth_mode is service_principal).

    Returns:
        ConnectResult with session_id, engines_available status, and any diagnostic warnings.
    """
    auth_mode = resolve_auth_mode(auth_mode)
    if target_type not in _TARGET_TYPES:
        raise ValueError(f"target_type must be one of {sorted(_TARGET_TYPES)}, got {target_type!r}")
    if auth_mode not in _AUTH_MODES:
        raise ValueError(f"auth_mode must be one of {sorted(_AUTH_MODES)}, got {auth_mode!r}")
    if auth_mode == "service_principal" and not tenant_id:
        raise ValueError("tenant_id is required for service_principal auth_mode")

    # Best-effort validation of target_ref (non-fatal).
    validation_warning = _validate_target_ref(target_type, target_ref)

    # Crash recovery: reconcile orphan executions on every connect. This is
    # idempotent — calling it once per server boot is enough, but calling
    # on connect makes the agent-facing semantics simpler.
    reconcile_orphan_executions_on_boot()

    engines = await detect_all_engines()
    warnings: list[str] = []
    if validation_warning:
        warnings.append(validation_warning)
    warnings.extend(_detect_engine_warnings(engines))

    session_id = new_session_id()
    target_id = make_target_id(target_type, target_ref)
    target = Target(
        target_type=target_type,
        target_ref=target_ref,
        auth_mode=auth_mode,
        tenant_id=tenant_id,
    )
    context = SessionContext(
        session_id=session_id,
        target=target,
        engines_available=engines,
        metadata_cache={"target_id": target_id},
    )
    SessionStore().create(context)
    set_active_session_id(session_id)

    return ConnectResult(
        session_id=session_id,
        engines_available=engines,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# plan_change (spec §3.2)
# ---------------------------------------------------------------------------


def _active_session_target() -> str | None:
    """The target of the active session, when it is a local PBIP folder.

    Only a PBIP folder is a usable default for the plan templates: a
    Fabric workspace id is not a path, and defaulting a `pbip_path` to
    one would produce a plan that could never be applied.
    """
    active_sid = get_active_session_id()
    if not active_sid:
        return None
    ctx = SessionStore().get(active_sid)
    if ctx is None or ctx.target is None:
        return None
    if ctx.target.target_type != "pbip_folder":
        return None
    return ctx.target.target_ref or None


def _build_plan_from_intent(
    intent: str,
    options: dict[str, Any] | None,
    opts: PlanOptions,
) -> Plan:
    """Dispatch to the appropriate PlanBuilder template method.

    Separates ``options`` into template args and PlanOptions kwargs:
    ``options`` dict carries the template args (e.g. old_path); ``opts``
    is the PlanOptions (auto_rollback, max_impact_threshold, dry_run_first).

    Wraps builder TypeErrors (missing required kwargs) and other builder
    errors as ``PlanValidationError`` so the agent gets a structured
    error, not a Python TypeError.
    """
    args = dict(options or {})
    session_target = _active_session_target()

    # The active session's target is a useful default, but only for the
    # templates that actually take one. `deploy` takes a pbip_path and
    # `dax_regression` a baseline_path; handing them an unexpected
    # `target` made both templates unusable.
    if intent in ("safe_rename", "audit"):
        if "target" not in args:
            if "pbip_path" in args:
                args["target"] = args["pbip_path"]
            elif session_target:
                args["target"] = session_target
    elif intent == "deploy" and "pbip_path" not in args and session_target:
        args["pbip_path"] = session_target

    builder = PlanBuilder()

    try:
        if intent == "safe_rename":
            return builder.build_safe_rename(options=opts, **args)
        if intent == "audit":
            return builder.build_audit(options=opts, **args)
        if intent == "deploy":
            return builder.build_deploy(options=opts, **args)
        if intent == "dax_regression":
            return builder.build_dax_regression(options=opts, **args)
    except PlanValidationError:
        raise
    except RiskThresholdExceededError as exc:
        # The plan was refused for exceeding the caller's impact
        # threshold. The message says which option to raise.
        raise PlanValidationError(str(exc)) from exc
    except (TypeError, KeyError) as exc:
        # Missing required kwargs land here before builder validation runs.
        raise PlanValidationError(
            f"missing or invalid args for template {intent!r}: {exc}"
        ) from exc

    raise UnknownTemplateError(f"unknown template {intent!r}")


@mcp.tool(annotations=tool_annotations("plan_change"))
@requires_scope("plan_change")
@audited("plan_change")
async def plan_change(
    intent: str,
    options: dict[str, Any] | None = None,
) -> PlanResult:
    """Create a versionable, multi-step execution plan from an intent template.

    Use this tool when the user asks to:
    - Plan a complex or risky operation requiring atomic execution or rollback capability.
    - Safely rename a table or column across both model and visual bindings (intent="safe_rename").
    - Plan an audit, deployment, or DAX regression run.

    Args:
        intent: One of the supported templates ("safe_rename", "audit", "deploy", "dax_regression").
        options: Template-specific arguments (e.g. for safe_rename: old_path, new_path, scope).
            May also contain PlanOptions fields (auto_rollback, max_impact_threshold, dry_run_first).

    Returns:
        PlanResult with plan_id, plan_yaml, steps, risk_score, estimated_changes.
    """
    # Extract PlanOptions kwargs (if present) from the options dict so we
    # can pass them as a PlanOptions instance separately.
    plan_options_keys = set(PlanOptions.model_fields.keys())
    plan_option_kwargs: dict[str, Any] = {}
    template_args: dict[str, Any] = {}
    for key, value in (options or {}).items():
        if key in plan_options_keys:
            plan_option_kwargs[key] = value
        else:
            template_args[key] = value

    try:
        opts = PlanOptions(**plan_option_kwargs)
    except Exception as exc:
        raise PlanValidationError(f"invalid PlanOptions in options: {exc}") from exc

    plan = _build_plan_from_intent(intent, template_args, opts)
    owner = _owner_now()
    _cache_plan(plan, owner)
    _plan_store.put(plan, owner=owner)
    return PlanResult(
        plan_id=plan.id,
        plan_yaml=plan.yaml,
        steps=[s.model_dump(mode="json") for s in plan.steps],
        risk_score=plan.risk_score,
        estimated_changes=plan.estimated_changes,
    )


# ---------------------------------------------------------------------------
# apply_plan (spec §3.3)
# ---------------------------------------------------------------------------


def _resolve_executor(step: PlanStep, *, dry_run: bool) -> StepExecutor:
    registry = get_default_registry()
    if not registry.has(step.engine):
        from powerbi_orchestrator_mcp.orchestrator.step_executor import (
            MissingEngineExecutor,
        )

        return MissingEngineExecutor(step.engine)
    if dry_run:
        return registry.get("dry_run")
    return registry.get(step.engine)


_CONFIRM_YES = {"y", "yes", "s", "si", "sí", "1", "true", "ok", "okay", "go", "run"}


async def _confirm_step(
    ctx: Context[Any, Any] | None,
    step: PlanStep,
    *,
    index: int,
    total: int,
    dry_run: bool,
) -> tuple[bool, str]:
    """Ask the user to approve one plan step. Returns ``(approved, reason)``.

    Fails closed: if there is no MCP context, the client cannot elicit, or
    the prompt errors, the step is NOT run. A confirmation flag that silently
    executes anyway would be worse than no flag at all.
    """
    if ctx is None:
        return False, (
            "confirm_each_step=True requires an interactive MCP client with "
            "elicitation support; no context available, so the step was not run"
        )
    mode = "DRY RUN" if dry_run else "REAL EXECUTION"
    question = (
        f"[{index + 1}/{total}] {mode} — run step '{step.id}'?\n"
        f"  engine={step.engine} action={step.action}"
    )
    try:
        response = await _elicit(
            ctx,
            ElicitationRequest(
                question=question,
                choices=[
                    ElicitationChoice(label="Yes, run this step"),
                    ElicitationChoice(label="No, stop here"),
                ],
            ),
            bypass_rate_limit=True,
        )
    except Exception as exc:  # noqa: BLE001
        return False, f"confirmation prompt failed ({exc}); step was not run"

    if not response.accepted:
        return False, f"declined by user at step {index + 1}/{total}; step was not run"
    answer = str(response.values.get("response", "")).strip().lower()
    if answer in _CONFIRM_YES:
        return True, ""
    return False, (
        f"answer {answer!r} is not an explicit yes; step was not run (expected y/yes/si/ok)"
    )


async def _run_plan_steps(
    plan: Plan,
    execution: PlanExecution,
    *,
    dry_run: bool,
    ctx: Context[Any, Any] | None = None,
    confirm_each_step: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Execute plan steps sequentially. Returns (executed, failed).

    On any step failure, returns the (executed, failed) tuple WITHOUT
    raising — the caller decides whether to rollback or continue.

    When ``confirm_each_step`` is set, each step is confirmed by the user
    before it runs. A decline (or an unavailable client) stops execution
    and reports the remaining steps as not run — it never silently
    continues, and it never silently skips the confirmation.
    """
    store = PlanExecutionStore()
    executed: list[dict[str, Any]] = []
    total = len(plan.steps)

    for idx, step in enumerate(plan.steps):
        if confirm_each_step:
            approved, reason = await _confirm_step(
                ctx, step, index=idx, total=total, dry_run=dry_run
            )
            if not approved:
                executed.append(
                    {
                        "id": step.id,
                        "engine": step.engine,
                        "action": step.action,
                        "success": False,
                        "error_message": reason,
                        "changed_files": [],
                        "skipped": True,
                    }
                )
                # Record the steps that will never run, so the caller sees
                # the full picture rather than a short executed_steps list.
                for remaining in plan.steps[idx + 1 :]:
                    executed.append(
                        {
                            "id": remaining.id,
                            "engine": remaining.engine,
                            "action": remaining.action,
                            "success": False,
                            "error_message": "not run: execution stopped by user",
                            "changed_files": [],
                            "skipped": True,
                        }
                    )
                return executed, {
                    "id": step.id,
                    "engine": step.engine,
                    "action": step.action,
                    "error_message": reason,
                    "stopped_by_user": True,
                }

        store.update_heartbeat(
            execution.execution_id,
            current_step_index=idx,
            state=PlanExecutionState.IN_PROGRESS,
        )

        executor = _resolve_executor(step, dry_run=dry_run)
        outcome = await executor.execute_step(step)

        executed.append(
            {
                "id": step.id,
                "engine": step.engine,
                "action": step.action,
                "success": outcome.success,
                "error_message": outcome.error_message,
                "changed_files": outcome.changed_files,
                "details": outcome.details,
            }
        )

        if not outcome.success:
            return executed, {
                "id": step.id,
                "engine": step.engine,
                "action": step.action,
                "error_message": outcome.error_message or "step failed without error message",
            }

    return executed, None


async def _rollback_plan(
    plan: Plan,
    executed_steps: list[dict[str, Any]],
    failed_step: dict[str, Any],
) -> RollbackResult:
    """Run rollback for the executed steps after a failure.

    Returns the full ``RollbackResult``: the caller needs the status,
    because "everything was reverted" and "some of it could not be
    reverted" call for different answers.
    Uses the in-memory plan to reconstruct PlanStep objects. Passes a
    dispatcher to RollbackEngine so cross-engine rollback (e.g. safe_rename's
    modeling + report) routes each step to its correct engine.
    """
    step_by_id = {s.id: s for s in plan.steps}
    executed_plan_steps: list[PlanStep] = []
    for entry in executed_steps:
        if not entry.get("success", True):
            continue
        ps = step_by_id.get(entry["id"])
        if ps is not None:
            executed_plan_steps.append(ps)

    failed_plan_step = step_by_id.get(failed_step["id"])
    if failed_plan_step is None:
        return RollbackResult(status="no_rollback", rolled_back_steps=[], failed_rollbacks=[])

    # Cross-engine dispatcher: routes each rollback step to its engine.
    registry = get_default_registry()

    def _dispatcher(step: PlanStep) -> StepExecutor:
        return registry.get(step.engine)

    rollback_engine = RollbackEngine(_dispatcher)
    return await rollback_engine.execute_plan(
        executed_steps=executed_plan_steps,
        failed_step=failed_plan_step,
    )


def _collect_artifacts_changed(
    executed_steps: list[dict[str, Any]],
    *,
    rolled_back_step_ids: set[str] | None = None,
) -> list[str]:
    reverted = rolled_back_step_ids or set()
    artifacts: list[str] = []
    seen: set[str] = set()
    for entry in executed_steps:
        if not entry.get("success"):
            continue
        if entry.get("id") in reverted:
            continue
        for f in entry.get("changed_files") or []:
            if isinstance(f, str) and f not in seen:
                seen.add(f)
                artifacts.append(f)
    return artifacts


async def _reconcile_orphans_before_apply(
    ctx: Context[Any, Any] | None,
    *,
    dry_run: bool,
) -> ApplyResult | None:
    exec_store = PlanExecutionStore()
    reconcile_orphan_executions_on_boot(store=exec_store)
    if dry_run:
        return None
    orphans = exec_store.list_by_state(PlanExecutionState.ORPHANED)
    if not orphans:
        return None
    orphan_ids = ", ".join(o.execution_id for o in orphans)
    if ctx is None:
        return ApplyResult(
            result="failed",
            executed_steps=[],
            failed_step={
                "id": orphans[0].execution_id,
                "error_message": (
                    f"detected {len(orphans)} orphaned execution(s) ({orphan_ids}); "
                    "interactive MCP context is required to reconcile before applying a plan"
                ),
            },
            rollback_steps_executed=[],
            artifacts_changed=[],
            rollback_handle=None,
        )
    try:
        response = await _elicit(
            ctx,
            ElicitationRequest(
                question=(
                    f"Se detectaron {len(orphans)} ejecuciones abandonadas ({orphan_ids}). "
                    "¿Qué hacer?"
                ),
                choices=[
                    ElicitationChoice(
                        label="Reintentar rollback automático",
                        description="rollback",
                    ),
                    ElicitationChoice(
                        label="Marcar como manuales (yo los reviso)",
                        description="manual",
                    ),
                    ElicitationChoice(
                        label="Abortar (no ejecutar este apply_plan)",
                        description="abort",
                    ),
                ],
            ),
            bypass_rate_limit=True,
        )
    except Exception as exc:  # noqa: BLE001
        return ApplyResult(
            result="failed",
            executed_steps=[],
            failed_step={
                "id": orphans[0].execution_id,
                "error_message": f"orphan reconciliation prompt failed ({exc})",
            },
            rollback_steps_executed=[],
            artifacts_changed=[],
            rollback_handle=None,
        )

    if not response.accepted:
        return ApplyResult(
            result="stopped_by_user",
            executed_steps=[],
            failed_step={
                "id": orphans[0].execution_id,
                "error_message": "orphan reconciliation declined by user",
                "stopped_by_user": True,
            },
            rollback_steps_executed=[],
            artifacts_changed=[],
            rollback_handle=None,
        )

    choice = str(response.values.get("response", "")).strip().lower()
    if "manual" in choice:
        import logging

        logging.getLogger(__name__).warning(
            "orphan_executions_marked_manual: %s",
            [o.execution_id for o in orphans],
        )
        return None

    if "rollback" in choice:
        for orphan in reversed(orphans):
            orphan_plan = _owned_plan(orphan.plan_id) or _plan_store.get(orphan.plan_id)
            if orphan_plan is None or not orphan_plan.steps:
                exec_store.complete(
                    orphan.execution_id,
                    result_status="rollback_incomplete",
                    state=PlanExecutionState.PARTIAL,
                )
                continue
            idx = (
                orphan.current_step_index
                if orphan.current_step_index is not None
                else len(orphan_plan.steps) - 1
            )
            idx = max(0, min(idx, len(orphan_plan.steps) - 1))
            executed_entries = [{"id": s.id, "success": True} for s in orphan_plan.steps[: idx + 1]]
            failed_entry = {"id": orphan_plan.steps[idx].id}
            try:
                rb_res = await _rollback_plan(orphan_plan, executed_entries, failed_entry)
                if rb_res.status == "rolled_back":
                    exec_store.complete(
                        orphan.execution_id,
                        result_status="rolled_back",
                        state=PlanExecutionState.ROLLED_BACK,
                    )
                else:
                    exec_store.complete(
                        orphan.execution_id,
                        result_status="rollback_incomplete",
                        state=PlanExecutionState.PARTIAL,
                    )
            except NoRollbackAvailableError:
                exec_store.complete(
                    orphan.execution_id,
                    result_status="rollback_incomplete",
                    state=PlanExecutionState.PARTIAL,
                )
        return None

    return ApplyResult(
        result="stopped_by_user",
        executed_steps=[],
        failed_step={
            "id": orphans[0].execution_id,
            "error_message": "aborted due to orphaned execution(s)",
            "stopped_by_user": True,
        },
        rollback_steps_executed=[],
        artifacts_changed=[],
        rollback_handle=None,
    )


@mcp.tool(annotations=tool_annotations("apply_plan"))
@requires_scope("apply_plan")
@audited("apply_plan")
async def apply_plan(
    plan_id: str,
    dry_run: bool = True,
    confirm_each_step: bool = False,
    ctx: Context[Any, Any] | None = None,
) -> ApplyResult:
    """Execute an approved plan with automatic rollback on step failure.

    Use this tool when the user asks to:
    - Execute or apply an approved plan created by plan_change.
    - Run plan steps in dry-run mode before modifying actual files.
    - Approve each step individually before it runs.

    Args:
        plan_id: ID of the plan previously created by plan_change.
        dry_run: If True (DEFAULT), simulate execution without modifying files
            or cloud resources. Pass dry_run=False explicitly to apply for real.
        confirm_each_step: If True, ask the user to approve every step before
            it runs. Declining (or having no interactive client) stops
            execution and reports the remaining steps as not run.

    Returns:
        ApplyResult with execution status, executed steps, and rollback details if needed.
    """
    plan = _owned_plan(plan_id)
    if plan is None:
        return ApplyResult(
            result="failed",
            executed_steps=[],
            failed_step={"id": plan_id, "error_message": "plan not found or not owned by caller"},
            rollback_steps_executed=[],
            artifacts_changed=[],
            rollback_handle=None,
        )

    orphan_outcome = await _reconcile_orphans_before_apply(ctx, dry_run=dry_run)
    if orphan_outcome is not None:
        return orphan_outcome

    execution = PlanExecution(
        execution_id=new_execution_id(),
        plan_id=plan.id,
        plan_yaml=plan.yaml,
        state=PlanExecutionState.IN_PROGRESS,
        current_step_index=0,
        started_at=datetime.now(UTC).isoformat(),
        last_heartbeat_at=datetime.now(UTC).isoformat(),
    )
    PlanExecutionStore().create(execution)

    executed, failed_step = await _run_plan_steps(
        plan,
        execution,
        dry_run=dry_run,
        ctx=ctx,
        confirm_each_step=confirm_each_step,
    )

    if failed_step is not None:
        # A user decline is not a failure: nothing needs unwinding, and
        # running the rollback path here would either report a bogus
        # "rolled_back" or trip NoRollbackAvailableError for steps that
        # were never executed.
        if failed_step.get("stopped_by_user"):
            PlanExecutionStore().complete(
                execution.execution_id,
                result_status="stopped_by_user",
                state=PlanExecutionState.PARTIAL,
            )
            return ApplyResult(
                result="stopped_by_user",
                executed_steps=executed,
                failed_step=failed_step,
                artifacts_changed=_collect_artifacts_changed(executed),
            )
        if not plan.auto_rollback:
            PlanExecutionStore().complete(
                execution.execution_id,
                result_status="failed",
                state=PlanExecutionState.PARTIAL,
            )
            return ApplyResult(
                result="failed",
                executed_steps=executed,
                failed_step=failed_step,
                rollback_steps_executed=[],
                artifacts_changed=_collect_artifacts_changed(executed),
                rollback_handle=None,
            )
        try:
            rollback_result = await _rollback_plan(plan, executed, failed_step)
            rollback_handle = new_rollback_handle()
            # Report the rollback status that actually happened. A partial
            # rollback leaves the workspace in a mixed state and has to be
            # distinguishable from a clean one.
            if rollback_result.status == "rolled_back":
                plan_status = "rolled_back"
                plan_state = PlanExecutionState.ROLLED_BACK
            elif rollback_result.status == "partial":
                plan_status = "rollback_partial"
                plan_state = PlanExecutionState.PARTIAL
            else:
                # The rollback steps themselves failed. The workspace may
                # not be in the state it was in before the plan ran.
                plan_status = "rollback_incomplete"
                plan_state = PlanExecutionState.PARTIAL
            PlanExecutionStore().complete(
                execution.execution_id,
                result_status=plan_status,
                state=plan_state,
            )
            rollback_entries = (
                [{"id": step_id, "status": "ok"} for step_id in rollback_result.rolled_back_steps]
                + [
                    {
                        "id": f.step_id,
                        "status": "failed",
                        "error_message": f.error_message,
                        "paths_affected": f.paths_affected,
                    }
                    for f in rollback_result.failed_rollbacks
                ]
                + [
                    {
                        "id": step_id,
                        "status": "not_revertible",
                        "error_message": "step has no rollback step; its changes are still in place",
                        "paths_affected": [],
                    }
                    for step_id in rollback_result.non_revertible_steps
                ]
            )
            return ApplyResult(
                result=plan_status,
                executed_steps=executed,
                failed_step=failed_step,
                rollback_steps_executed=rollback_entries,
                artifacts_changed=_collect_artifacts_changed(
                    executed,
                    rolled_back_step_ids=set(rollback_result.rolled_back_steps),
                ),
                rollback_handle=rollback_handle,
            )
        except NoRollbackAvailableError:
            # No rollback_step exists for any executed or failed step.
            # Mark as failed and surface the failed step clearly.
            PlanExecutionStore().complete(
                execution.execution_id,
                result_status="failed",
                state=PlanExecutionState.PARTIAL,
            )
            return ApplyResult(
                result="failed",
                executed_steps=executed,
                failed_step=failed_step,
                rollback_steps_executed=[],
                artifacts_changed=_collect_artifacts_changed(executed),
                rollback_handle=None,
            )

    PlanExecutionStore().complete(
        execution.execution_id,
        result_status="success",
        state=PlanExecutionState.COMPLETED,
    )

    # Audit log entry — fail closed when PBI_AUDIT_FAIL_CLOSED / PBI_STRICT_COMPLIANCE is set.
    try:
        AuditLog().insert(
            tool_name="apply_plan",
            tool_args={"plan_id": plan.id, "dry_run": dry_run},
            result_status="success",
            target_id=None,
            payload={
                "execution_id": execution.execution_id,
                "step_count": len(executed),
            },
        )
    except Exception as exc:
        if _fail_closed():
            raise AuditUnavailableError(f"apply_plan audit_log_write_failed: {exc}") from exc

    return ApplyResult(
        result="success",
        executed_steps=executed,
        failed_step=None,
        rollback_steps_executed=[],
        artifacts_changed=_collect_artifacts_changed(executed),
        rollback_handle=None,
    )


# ---------------------------------------------------------------------------
# Domain tool, prompt, and resource registrations (re-exported for backwards
# compatibility with existing imports and introspection tests)
# ---------------------------------------------------------------------------

from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    _DAX_DEFAULT_MAX_ROWS as _DAX_DEFAULT_MAX_ROWS,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    DAX_ROW_LIMIT_CEILING as DAX_ROW_LIMIT_CEILING,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    _cap_dax_rows as _cap_dax_rows,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    _fabric_dax_executor as _fabric_dax_executor,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    commit_workspace_to_git as commit_workspace_to_git,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    deploy_to_workspace as deploy_to_workspace,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    execute_dax_query as execute_dax_query,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    powerbi_health as powerbi_health,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    promote_in_pipeline as promote_in_pipeline,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    run_dax_regression as run_dax_regression,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    run_refresh as run_refresh,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    set_sensitivity_labels as set_sensitivity_labels,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.cloud import (  # noqa: E402
    sync_git_to_workspace as sync_git_to_workspace,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.kpi_delivery import (  # noqa: E402
    check_report_data_consistency as check_report_data_consistency,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.kpi_delivery import (  # noqa: E402
    compute_process_kpis as compute_process_kpis,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.kpi_delivery import (  # noqa: E402
    define_kpi_catalog as define_kpi_catalog,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.kpi_delivery import (  # noqa: E402
    draft_report_summary as draft_report_summary,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.kpi_delivery import (  # noqa: E402
    export_kpi_report_bundle as export_kpi_report_bundle,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.kpi_delivery import (  # noqa: E402
    ingest_source_table as ingest_source_table,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.kpi_delivery import (  # noqa: E402
    send_report_email as send_report_email,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    abbreviate_names as abbreviate_names,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    abstract_measures as abstract_measures,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    add_measure_with_validation as add_measure_with_validation,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    apply_theme_and_accessibility_rules as apply_theme_and_accessibility_rules,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    audit_model_and_report as audit_model_and_report,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    create_semantic_model_from_schema as create_semantic_model_from_schema,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    diff_models as diff_models,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    generate_data_dictionary as generate_data_dictionary,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    pre_deploy_check as pre_deploy_check,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    refactor_to_calculation_groups as refactor_to_calculation_groups,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    setup_rls_and_roles as setup_rls_and_roles,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.modeling import (  # noqa: E402
    simplify_dax_measure as simplify_dax_measure,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.prompts_resources import (  # noqa: E402
    audit_and_fix_workflow as audit_and_fix_workflow,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.prompts_resources import (  # noqa: E402
    deploy_with_gates_workflow as deploy_with_gates_workflow,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.prompts_resources import (  # noqa: E402
    deployment_readiness_resource as deployment_readiness_resource,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.prompts_resources import (  # noqa: E402
    safe_rename_workflow as safe_rename_workflow,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.reporting import (  # noqa: E402
    audit_report_ux_and_storytelling as audit_report_ux_and_storytelling,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.reporting import (  # noqa: E402
    create_report_from_dataset as create_report_from_dataset,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.reporting import (  # noqa: E402
    design_report_page_from_requirements as design_report_page_from_requirements,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.reporting import (  # noqa: E402
    edit_report_visual as edit_report_visual,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.reporting import (  # noqa: E402
    optimize_report_performance as optimize_report_performance,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.reporting import (  # noqa: E402
    screenshot_report_pages as screenshot_report_pages,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules.reporting import (  # noqa: E402
    select_visuals_for_kpis as select_visuals_for_kpis,
)

# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

_DEFAULT_ALLOWED_HOSTS: tuple[str, ...] = ("127.0.0.1:*", "localhost:*", "[::1]:*")
_DEFAULT_ALLOWED_ORIGINS: tuple[str, ...] = (
    "http://127.0.0.1:*",
    "http://localhost:*",
    "http://[::1]:*",
)

_transport_security: TransportSecuritySettings | None = None


def _apply_transport_security(http_cfg: HttpConfig) -> TransportSecuritySettings:
    """Build and cache DNS-rebinding ``TransportSecuritySettings`` for HTTP mode.

    In MCP Python SDK v2, transport security is passed explicitly to
    ``mcp.streamable_http_app(transport_security=...)`` rather than mutated on
    ``mcp.settings``. Loopback defaults stay enabled while explicit hostnames
    and non-loopback bind addresses are allowlisted for both ``http://`` and
    ``https://`` origins (supporting TLS-terminating reverse proxies / Ingress).
    """
    global _transport_security  # noqa: PLW0603

    allowed_hosts = list(_DEFAULT_ALLOWED_HOSTS)
    allowed_origins = list(_DEFAULT_ALLOWED_ORIGINS)

    extra = list(http_cfg.allowed_hosts)
    if http_cfg.host not in {"127.0.0.1", "localhost", "::1"}:
        extra.append(f"{http_cfg.host}:*")
    for host in extra:
        if host not in allowed_hosts:
            allowed_hosts.append(host)
        for scheme in ("http", "https"):
            origin = f"{scheme}://{host}"
            if origin not in allowed_origins:
                allowed_origins.append(origin)

    settings = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed_hosts,
        allowed_origins=allowed_origins,
    )
    _transport_security = settings
    return settings


def _log_startup_warnings(*, transport: str | None = None) -> None:
    """Report the configuration findings that matter, at boot.

    A misconfigured deployment should say so when it starts, not when
    the first thing goes wrong. The findings go to stderr so they show
    up next to the server's own logs without polluting its stdout,
    which is the MCP transport.
    """
    import sys

    from powerbi_orchestrator_mcp.orchestrator.readiness import (
        collect_readiness,
    )

    for finding in collect_readiness(transport_override=transport):
        if finding.ok:
            continue
        line = f"[{finding.severity}] {finding.name}: {finding.detail}"
        sys.stderr.write(line + "\n")


def build_http_app(
    starlette_app: Any,
    validate_fn: Callable[[str | None], dict[str, object]],
) -> Any:
    """Wrap the Starlette MCP ASGI app with Entra auth and Kubernetes health probes.

    ``GET /healthz`` returns lightweight liveness JSON without authentication.
    ``GET /readyz`` evaluates ``collect_readiness(transport_override="http")`` and
    returns HTTP 200 when ready or 503 with failed check names (no paths/secrets).
    All other paths require Bearer token validation via ``EntraAuthMiddleware``.
    """
    from powerbi_orchestrator_mcp.orchestrator.readiness import collect_readiness
    from powerbi_orchestrator_mcp.orchestrator.transport import EntraAuthMiddleware

    authed_app = EntraAuthMiddleware(starlette_app, validate_fn)

    async def _app(scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") == "http":
            path = str(scope.get("path", ""))
            method = str(scope.get("method", "GET")).upper()
            if method in {"GET", "HEAD"} and path in {"/healthz", "/readyz"}:
                if path == "/healthz":
                    status = 200
                    payload: dict[str, Any] = {
                        "status": "ok",
                        "version": __version__,
                        "transport": "http",
                    }
                else:
                    findings = await asyncio.to_thread(collect_readiness, transport_override="http")
                    failed = [f.name for f in findings if not f.ok]
                    status = 200 if not failed else 503
                    payload = {
                        "status": "ready" if not failed else "not_ready",
                        "version": __version__,
                        "failed_checks": failed,
                    }
                body = b"" if method == "HEAD" else json.dumps(payload).encode("utf-8")
                await send(
                    {
                        "type": "http.response.start",
                        "status": status,
                        "headers": [
                            [b"content-type", b"application/json"],
                            [b"content-length", str(len(body)).encode("ascii")],
                            [b"cache-control", b"no-store"],
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return
        await authed_app(scope, receive, send)

    return _app


def main() -> None:
    """Run the MCP server.

    Default transport is stdio (for Claude Desktop, VS Code, Cursor).
    Pass `--transport http` (or set `PBI_TRANSPORT=http`) to expose
    the server over Streamable HTTP with Entra ID authentication.
    Pass `--readonly` (or set `PBI_READONLY=1`) to refuse every
    state-changing tool, whatever the caller's scopes say.

    See `specs/architecture/07-http-transport.md` for the design.
    """
    import sys

    from powerbi_orchestrator_mcp.orchestrator.transport import (
        parse_transport_args,
    )

    # `--readonly` is a switch on the process, not on a caller, so it
    # is applied before anything can dispatch a tool. The environment
    # variable does the same thing for a container that has no
    # arguments to pass.
    if "--readonly" in sys.argv:
        os.environ["PBI_READONLY"] = "1"

    # Peek at argv; if --transport is absent, fast-path to stdio
    # without argparse overhead (preserves fast startup for stdio).
    #
    # PBI_TRANSPORT counts too: a container has no arguments to pass,
    # and the documentation promises the variable works. Without this,
    # the container started in stdio and published no port.
    _env_transport = os.environ.get("PBI_TRANSPORT", "").strip().lower()
    _transport_selected = (
        "--transport" in sys.argv
        or any(a.startswith("--transport=") for a in sys.argv)
        or _env_transport == "http"
    )
    if not _transport_selected:
        _log_startup_warnings()
        reconcile_orphan_executions_on_boot()
        mcp.run(transport="stdio")
        return

    transport, http_cfg = parse_transport_args()
    _log_startup_warnings(transport=transport)

    if transport == "stdio":
        reconcile_orphan_executions_on_boot()
        mcp.run(transport="stdio")
        return

    from powerbi_orchestrator_mcp.orchestrator.transport import (
        auth_middleware_factory,
    )

    if http_cfg is None:
        sys.stderr.write("error: missing HTTP configuration\n")
        raise SystemExit(2)

    os.environ["PBI_TRANSPORT"] = "http"

    _validate_request = auth_middleware_factory(http_cfg)
    # `PBI_LOG_LEVEL` is what the deployment docs tell an operator to
    # set; honour it instead of silently using the default.
    log_level = os.environ.get("PBI_LOG_LEVEL")
    if log_level:
        mcp.settings.log_level = log_level.upper()  # type: ignore[assignment]
    transport_security = _apply_transport_security(http_cfg)
    reconcile_orphan_executions_on_boot()

    import anyio
    import uvicorn

    starlette_app = mcp.streamable_http_app(
        streamable_http_path=http_cfg.mount_path,
        host=http_cfg.host,
        transport_security=transport_security,
    )
    authed_app = build_http_app(starlette_app, _validate_request)
    config = uvicorn.Config(
        authed_app,
        host=http_cfg.host,
        port=http_cfg.port,
        log_level=mcp.settings.log_level.lower(),
    )
    server = uvicorn.Server(config)
    anyio.run(server.serve)


if __name__ == "__main__":
    main()
