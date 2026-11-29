"""Microsoft Fabric / Power BI Service cloud, governance, and health MCP tools."""

from __future__ import annotations

from typing import Any

from powerbi_orchestrator_mcp.cloud.auth import AuthConfig, FabricCredential
from powerbi_orchestrator_mcp.cloud.fabric_client import FabricClient
from powerbi_orchestrator_mcp.cloud.tool_adapters import AsyncFabricBridge
from powerbi_orchestrator_mcp.orchestrator.audit_guard import audited
from powerbi_orchestrator_mcp.orchestrator.authorization import (
    requires_scope,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules._app import _parse_json_arg, mcp
from powerbi_orchestrator_mcp.orchestrator.server_modules.annotations import tool_annotations
from powerbi_orchestrator_mcp.tools.commit_workspace_to_git import (
    commit_workspace_to_git_async as _commit_ws_async,
)
from powerbi_orchestrator_mcp.tools.deploy_to_workspace import deploy_to_workspace as _deploy
from powerbi_orchestrator_mcp.tools.powerbi_health import powerbi_health as _powerbi_health
from powerbi_orchestrator_mcp.tools.promote_in_pipeline import (
    QualityGate as _PipelineQualityGate,
)
from powerbi_orchestrator_mcp.tools.promote_in_pipeline import (
    promote_in_pipeline_async as _promote_async,
)
from powerbi_orchestrator_mcp.tools.run_dax_regression import (
    run_dax_regression as _dax_regress,
)
from powerbi_orchestrator_mcp.tools.run_refresh import run_refresh as _refresh
from powerbi_orchestrator_mcp.tools.set_sensitivity_labels import (
    set_sensitivity_labels_async as _set_labels_async,
)
from powerbi_orchestrator_mcp.tools.sync_git_to_workspace import (
    sync_git_to_workspace_async as _sync_git_async,
)


@mcp.tool(annotations=tool_annotations("deploy_to_workspace"))
@requires_scope("deploy_to_workspace")
@audited("deploy_to_workspace", target_arg="workspace_id")
async def deploy_to_workspace(
    pbip_path: str,
    workspace_id: str,
    refresh_daily_hour: int = 6,
    findings_json: Any = "[]",
    gate_profile: str = "standard",
    auth_mode: str | None = None,
    tenant_id: str | None = None,
    client_id: str | None = None,
    dry_run: bool = True,
    mock: bool = False,
) -> dict[str, Any]:
    """Deploy a PBIP project to a Fabric/Power BI workspace with pre-deploy gates.

    Use this tool when the user asks to:
    - Deploy, publish, or release a Power BI project (.pbip) to Microsoft Fabric or Power BI Service.
    - Run pre-deployment quality gates before publishing.
    - Schedule automatic daily dataset refreshes upon publication.

    Args:
        pbip_path: Local filesystem path to the root .pbip directory.
        workspace_id: Target Fabric / Power BI workspace ID (UUID).
        refresh_daily_hour: Daily UTC hour (0-23) for scheduled refresh (default: 6 AM UTC).
        findings_json: Optional list or JSON string of pre-existing audit findings to evaluate.
        gate_profile: Quality gate profile ("strict", "standard", "lenient").
        auth_mode: "interactive" (browser login) or "service_principal". When omitted,
            ``PBI_AUTH_MODE`` is used, falling back to "interactive".
        tenant_id: Azure AD tenant ID.
        client_id: Azure AD client ID.
        dry_run: When True (default) evaluates the gate and reports the planned
            operations WITHOUT calling any Fabric API. Pass dry_run=False to
            actually publish.
        mock: If True, simulate deployment without calling external APIs.

    Returns:
        Dict with deployment status, gate evaluation results, published item IDs, and refresh configuration.
    """
    findings = _parse_json_arg(findings_json, default=[])
    if not isinstance(findings, list):
        findings = []
    result = await _deploy(
        pbip_path=pbip_path,
        workspace_id=workspace_id,
        refresh_daily_hour=refresh_daily_hour,
        findings=findings,
        gate_profile=gate_profile,
        auth_mode=auth_mode,
        tenant_id=tenant_id,
        client_id=client_id,
        dry_run=dry_run,
        mock=mock,
    )
    out = result.model_dump(mode="json")
    if result.gate_result is not None:
        out["gate_result"] = result.gate_result.model_dump(mode="json")
    return out


@mcp.tool(annotations=tool_annotations("run_refresh"))
@requires_scope("run_refresh")
@audited("run_refresh", target_arg="dataset_id")
async def run_refresh(
    workspace_id: str,
    dataset_id: str,
    refresh_type: str = "full",
    wait: bool = True,
    timeout_s: int = 1800,
    auth_mode: str | None = None,
    tenant_id: str | None = None,
    client_id: str | None = None,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Trigger, monitor, and optionally wait for a Power BI dataset refresh.

    Use this tool when the user asks to:
    - Refresh data in a published Power BI semantic model.
    - Check the completion status of a refresh operation.
    - Perform full, automatic, or data-only refreshes.

    Args:
        workspace_id: Fabric / Power BI workspace ID (UUID).
        dataset_id: Dataset / semantic model ID (UUID).
        refresh_type: "full", "automatic", "data_only", "calculate", or "clearValues".
        wait: Whether to poll and wait for the refresh to complete before returning.
        timeout_s: Maximum wait time in seconds (default: 1800).
        auth_mode: "interactive" or "service_principal". When omitted,
            ``PBI_AUTH_MODE`` is used, falling back to "interactive".
        tenant_id: Azure AD tenant ID.
        client_id: Azure AD client ID.
        dry_run: When True (default) no refresh is triggered and status is
            "DryRun". Pass dry_run=False to actually refresh.

    Returns:
        Dict with refresh status, duration, error details, and rollback status if applicable.
    """
    result = await _refresh(
        workspace_id=workspace_id,
        dataset_id=dataset_id,
        refresh_type=refresh_type,
        wait=wait,
        timeout_s=timeout_s,
        auth_mode=auth_mode,
        tenant_id=tenant_id,
        client_id=client_id,
        dry_run=dry_run,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("run_dax_regression"))
@requires_scope("run_dax_regression")
@audited("run_dax_regression")
async def run_dax_regression(
    baseline_path: str,
    queries_json: Any = "[]",
    tolerance_pct: float = 0.1,
    workspace_id: str | None = None,
    dataset_id: str | None = None,
    auth_mode: str | None = None,
    tenant_id: str | None = None,
    client_id: str | None = None,
    fabric_client: Any = None,
) -> dict[str, Any]:
    """Run DAX queries against a baseline and assert regression tolerance.

    Use this tool when the user asks to:
    - Verify that measures or models return consistent results across changes.
    - Compare live DAX calculation outputs against a golden baseline file.
    - Check numerical tolerances on calculation outputs during CI/CD.

    Args:
        baseline_path: Path to the JSON baseline file containing expected results.
        queries_json: Optional list or JSON string of DAX queries to execute.
        tolerance_pct: Maximum allowed percentage difference between actual and expected numeric values (default: 0.1%).
        workspace_id: Fabric / Power BI workspace ID holding the dataset.
        dataset_id: Published semantic model / dataset ID to query.
        auth_mode: "interactive" or "service_principal".
        tenant_id: Azure AD tenant ID.
        client_id: Azure AD client ID.
        fabric_client: Optional injected FabricClient instance (for testing).

    Returns:
        Dict containing diff summary, passed/failed queries, and variance details.
        ``executed=False`` means no query ran and no verdict is available.
    """
    queries = _parse_json_arg(queries_json, default=None)

    executor: Any = None
    close_client = False
    if workspace_id and dataset_id:
        if fabric_client is not None:
            client = fabric_client
        else:
            config = AuthConfig.from_env_or_args(
                mode=auth_mode,
                tenant_id=tenant_id,
                client_id=client_id,
            )
            client = FabricClient(FabricCredential(config))
            close_client = True
        executor = _fabric_dax_executor(client, workspace_id, dataset_id)

    try:
        result = await _dax_regress(
            baseline_path=baseline_path,
            queries=queries,
            tolerance_pct=tolerance_pct,
            query_executor=executor,
        )
    finally:
        if close_client and hasattr(client, "aclose"):
            await client.aclose()
    return result.model_dump(mode="json")


def _fabric_dax_executor(client: Any, workspace_id: str, dataset_id: str) -> Any:
    """Build a query executor backed by the Fabric executeQueries endpoint."""

    async def _run(query: str) -> list[dict[str, Any]]:
        payload = await client.execute_queries(
            workspace_id=workspace_id,
            dataset_id=dataset_id,
            queries=[{"query": query}],
        )
        rows: list[dict[str, Any]] = []
        for result in payload.get("results", []) if isinstance(payload, dict) else []:
            if not isinstance(result, dict):
                continue
            for table in result.get("tables", []) or []:
                if not isinstance(table, dict):
                    continue
                columns = [c.get("name") for c in table.get("columns", []) or []]
                for row in table.get("rows", []) or []:
                    if isinstance(row, list):
                        rows.append(dict(zip(columns, row, strict=False)))
                    else:
                        rows.append({"value": row})
        return rows

    return _run


DAX_ROW_LIMIT_CEILING = 10_000
_DAX_DEFAULT_MAX_ROWS = 1_000


def _cap_dax_rows(payload: Any, max_rows: int) -> tuple[dict[str, Any], bool]:
    """Truncate tabular rows in a Power BI query response to ``max_rows``.

    Returns ``(payload, truncated)``. Row data is the channel through which
    business records reach the model context, so an unbounded result can
    exfiltrate a full customer table in one tool call.
    """
    if not isinstance(payload, dict):
        return {}, False
    limit = max(1, min(int(max_rows), DAX_ROW_LIMIT_CEILING))
    results = payload.get("results")
    if not isinstance(results, list):
        return dict(payload), False
    budget = limit
    truncated = False
    new_results: list[Any] = []
    for result in results:
        if not isinstance(result, dict):
            new_results.append(result)
            continue
        tables = result.get("tables")
        if not isinstance(tables, list):
            new_results.append(result)
            continue
        new_tables: list[Any] = []
        for table in tables:
            if not isinstance(table, dict) or not isinstance(table.get("rows"), list):
                new_tables.append(table)
                continue
            rows = table["rows"]
            kept = rows[:budget] if budget > 0 else []
            if len(kept) < len(rows):
                truncated = True
            budget -= len(kept)
            new_table = dict(table)
            new_table["rows"] = kept
            new_tables.append(new_table)
        new_result = dict(result)
        new_result["tables"] = new_tables
        new_results.append(new_result)
    out = dict(payload)
    out["results"] = new_results
    if truncated:
        out["rows_truncated"] = True
        out["rows_limit"] = limit
    return out, truncated


@mcp.tool(annotations=tool_annotations("execute_dax_query"))
@requires_scope("execute_dax_query")
@audited("execute_dax_query", target_arg="dataset_id")
async def execute_dax_query(
    workspace_id: str,
    dataset_id: str,
    dax_query: str,
    impersonated_user_name: str | None = None,
    auth_mode: str | None = None,
    tenant_id: str | None = None,
    client_id: str | None = None,
    max_rows: int = _DAX_DEFAULT_MAX_ROWS,
    fabric_client: Any = None,
) -> dict[str, Any]:
    """Execute a DAX query against a published Power BI semantic model / Fabric dataset.

    Use this tool when the user asks to:
    - Run, evaluate, or test a DAX query against a live dataset in Power BI or Fabric.
    - Inspect actual business data, measure outputs, KPI calculations, or table rows.
    - Verify Row-Level Security (RLS) filters by simulating a specific user principal name.

    Args:
        workspace_id: Fabric / Power BI workspace ID (UUID).
        dataset_id: Published semantic model / dataset ID (UUID).
        dax_query: The DAX query expression (e.g. "EVALUATE TOPN(10, 'Sales')" or "EVALUATE ROW(\"Total\", [Total Sales])").
        impersonated_user_name: Optional User Principal Name (UPN) to test RLS rules as that user.
        auth_mode: "interactive" (default, browser login) or "service_principal".
        tenant_id: Azure AD tenant ID (required for service_principal).
        client_id: Azure AD client ID (for service_principal).
        max_rows: Maximum number of rows returned to the caller (default 1000,
            hard ceiling 10000). Prevents bulk extraction of business records
            into the model context.
        fabric_client: Optional injected FabricClient instance (for testing).

    Returns:
        Dict containing query execution results with tabular rows, columns, and execution metadata.
    """
    if fabric_client is not None:
        client = fabric_client
        close_client = False
    else:
        config = AuthConfig.from_env_or_args(
            mode=auth_mode,
            tenant_id=tenant_id,
            client_id=client_id,
        )
        cred = FabricCredential(config)
        client = FabricClient(cred)
        close_client = True

    try:
        trimmed = dax_query.strip()
        formatted_query = (
            trimmed
            if (trimmed.upper().startswith("EVALUATE") or trimmed.upper().startswith("DEFINE"))
            else f"EVALUATE {trimmed}"
        )
        if impersonated_user_name:
            # Running the query as another user reads the data that
            # user's row-level security is there to hide. The query
            # travels with the orchestrator's own credential, so the
            # caller would be reading rows the caller cannot see.
            # That is not a read.
            from powerbi_orchestrator_mcp.orchestrator.authorization import (
                SCOPE_WRITE,
                require_capability_scope,
            )

            require_capability_scope(
                SCOPE_WRITE,
                reason=(
                    "impersonating another user to read a dataset "
                    "(execute_dax_query with impersonated_user_name)"
                ),
            )
        result = await client.execute_queries(
            workspace_id=workspace_id,
            dataset_id=dataset_id,
            queries=[{"query": formatted_query}],
            impersonated_user_name=impersonated_user_name,
        )
        capped, _truncated = _cap_dax_rows(result, max_rows)
        return capped
    finally:
        if close_client and hasattr(client, "aclose"):
            await client.aclose()


@mcp.tool(annotations=tool_annotations("promote_in_pipeline"))
@requires_scope("promote_in_pipeline")
@audited("promote_in_pipeline")
async def promote_in_pipeline(
    pipeline_id: str,
    source_stage: str = "dev",
    target_stage: str = "test",
    items: list[str] | None = None,
    quality_gates_json: Any = "[]",
    pbip_path: str | None = None,
    baseline_path: str | None = None,
    auth_mode: str | None = None,
    tenant_id: str | None = None,
    client_id: str | None = None,
    dry_run: bool = True,
    fabric_client: Any = None,
) -> dict[str, Any]:
    """Promote artifacts across Microsoft Fabric Deployment Pipeline stages.

    Use this tool when the user asks to:
    - Promote or move items between Fabric deployment stages (e.g. dev to test, test to prod).
    - Run pre-promotion quality gates before moving items.

    Args:
        pipeline_id: Fabric deployment pipeline ID (UUID).
        source_stage: Source stage ("dev", "test", "prod").
        target_stage: Target stage ("test", "prod").
        items: Optional list of specific item IDs to promote. Promotes all if omitted.
        quality_gates_json: Optional list/JSON of quality gates to run before promotion.
        pbip_path: Optional PBIP directory for audit quality gate.
        baseline_path: Optional DAX regression baseline JSON for regression quality gate.
        auth_mode: Optional auth mode ("interactive", "service_principal", "managed_identity").
        tenant_id: Optional Azure AD tenant ID.
        client_id: Optional Azure AD client ID.
        dry_run: If True (DEFAULT), validate stages and gate checks without
            triggering actual promotion. Pass dry_run=False explicitly to
            promote for real — this moves live artifacts between stages.
        fabric_client: Optional injected bridge/client (for testing).

    Returns:
        Dict with promotion status, gate outcomes, and affected items.
    """
    raw_gates = _parse_json_arg(quality_gates_json, default=[])
    parsed_gates = (
        [_PipelineQualityGate.model_validate(g) for g in raw_gates]
        if isinstance(raw_gates, list)
        else []
    )
    client: Any = None
    close_client = False
    bridge: Any = fabric_client
    if not dry_run and bridge is None:
        config = AuthConfig.from_env_or_args(
            mode=auth_mode,
            tenant_id=tenant_id,
            client_id=client_id,
        )
        client = FabricClient(FabricCredential(config))
        close_client = True
        bridge = AsyncFabricBridge(client)

    try:
        result = await _promote_async(
            pipeline_id=pipeline_id,
            source_stage=source_stage,
            target_stage=target_stage,
            items=items,
            quality_gates=parsed_gates,
            pbip_path=pbip_path,
            baseline_path=baseline_path,
            dry_run=dry_run,
            fabric_client=bridge,
        )
    finally:
        if close_client and client is not None and hasattr(client, "aclose"):
            await client.aclose()
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("commit_workspace_to_git"))
@requires_scope("commit_workspace_to_git")
@audited("commit_workspace_to_git")
async def commit_workspace_to_git(
    workspace_id: str,
    output_repo_path: str,
    branch: str | None = None,
    commit_message: str | None = None,
    exclude_items: list[str] | None = None,
    auth_mode: str | None = None,
    tenant_id: str | None = None,
    client_id: str | None = None,
    dry_run: bool = True,
    fabric_client: Any = None,
) -> dict[str, Any]:
    """Export and commit a Fabric workspace into a local Git repository.

    Use this tool when the user asks to:
    - Back up or version-control a Fabric workspace into Git.
    - Snapshot reports and semantic models into local PBIP files with Git commits.

    Args:
        workspace_id: Source Fabric workspace ID (UUID).
        output_repo_path: Local path to destination Git repository.
        branch: Git branch to commit into.
        commit_message: Commit message describing the snapshot.
        exclude_items: Optional list of item IDs to exclude.
        auth_mode: Optional auth mode ("interactive", "service_principal", "managed_identity").
        tenant_id: Optional Azure AD tenant ID.
        client_id: Optional Azure AD client ID.
        dry_run: If True, inspect items without creating git commits.
        fabric_client: Optional injected bridge/client (for testing).

    Returns:
        Dict with committed items, commit SHA, and repository status.
    """
    client: Any = None
    close_client = False
    bridge: Any = fabric_client
    if not dry_run and bridge is None:
        config = AuthConfig.from_env_or_args(
            mode=auth_mode,
            tenant_id=tenant_id,
            client_id=client_id,
        )
        client = FabricClient(FabricCredential(config))
        close_client = True
        bridge = AsyncFabricBridge(client)

    try:
        result = await _commit_ws_async(
            workspace_id=workspace_id,
            output_repo_path=output_repo_path,
            branch=branch,
            commit_message=commit_message,
            exclude_items=exclude_items,
            dry_run=dry_run,
            fabric_client=bridge,
        )
    finally:
        if close_client and client is not None and hasattr(client, "aclose"):
            await client.aclose()
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("sync_git_to_workspace"))
@requires_scope("sync_git_to_workspace")
@audited("sync_git_to_workspace")
async def sync_git_to_workspace(
    repo_path: str,
    workspace_id: str,
    branch_or_commit: str = "HEAD",
    conflict_resolution: str = "manual",
    auth_mode: str | None = None,
    tenant_id: str | None = None,
    client_id: str | None = None,
    dry_run: bool = True,
    fabric_client: Any = None,
) -> dict[str, Any]:
    """Deploy a local Git repository with PBIP projects to a Fabric workspace.

    Use this tool when the user asks to:
    - Synchronize or publish a local Git repository or branch to a Fabric workspace.
    - Update workspace items based on version-controlled PBIP files.

    Args:
        repo_path: Path to the local Git repository.
        workspace_id: Target Fabric workspace ID (UUID).
        branch_or_commit: Git ref to sync (default: "HEAD").
        conflict_resolution: Conflict handling strategy ("manual", etc.).
        auth_mode: Optional auth mode ("interactive", "service_principal", "managed_identity").
        tenant_id: Optional Azure AD tenant ID.
        client_id: Optional Azure AD client ID.
        dry_run: If True, calculate changes without publishing.
        fabric_client: Optional injected bridge/client (for testing).

    Returns:
        Dict with synchronized items, skipped items, and deployment results.
    """
    client: Any = None
    close_client = False
    bridge: Any = fabric_client
    if not dry_run and bridge is None:
        config = AuthConfig.from_env_or_args(
            mode=auth_mode,
            tenant_id=tenant_id,
            client_id=client_id,
        )
        client = FabricClient(FabricCredential(config))
        close_client = True
        bridge = AsyncFabricBridge(client)

    try:
        result = await _sync_git_async(
            repo_path=repo_path,
            workspace_id=workspace_id,
            branch_or_commit=branch_or_commit,
            conflict_resolution=conflict_resolution,
            dry_run=dry_run,
            fabric_client=bridge,
        )
    finally:
        if close_client and client is not None and hasattr(client, "aclose"):
            await client.aclose()
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("set_sensitivity_labels"))
@requires_scope("set_sensitivity_labels")
@audited("set_sensitivity_labels")
async def set_sensitivity_labels(
    items: list[dict[str, str]],
    label_id: str,
    label_name: str,
    admin_scopes: list[str] | None = None,
    redact_names: bool = True,
    auth_mode: str | None = None,
    tenant_id: str | None = None,
    client_id: str | None = None,
    dry_run: bool = True,
    fabric_admin_client: Any = None,
) -> dict[str, Any]:
    """Apply Microsoft Purview information protection sensitivity labels to items.

    Use this tool when the user asks to:
    - Classify or protect Power BI items (reports, semantic models, dashboards).
    - Set Purview sensitivity labels (Confidential, General, Highly Confidential).

    Args:
        items: List of dicts specifying item IDs and types (e.g. [{"id": "...", "type": "Report"}]).
        label_id: Microsoft Purview label GUID.
        label_name: Display name of the sensitivity label.
        admin_scopes: Optional list of administrative authorization scopes.
        redact_names: Whether to redact item names in returned logs for security.
        auth_mode: Optional auth mode ("interactive", "service_principal", "managed_identity").
        tenant_id: Optional Azure AD tenant ID.
        client_id: Optional Azure AD client ID.
        dry_run: If True, validate permissions without applying labels.
        fabric_admin_client: Optional injected admin bridge/client (for testing).

    Returns:
        Dict with updated items, failed items, and compliance status.
    """
    client: Any = None
    close_client = False
    bridge: Any = fabric_admin_client
    if not dry_run and bridge is None:
        config = AuthConfig.from_env_or_args(
            mode=auth_mode,
            tenant_id=tenant_id,
            client_id=client_id,
        )
        client = FabricClient(FabricCredential(config))
        close_client = True
        bridge = AsyncFabricBridge(client)

    class _LabelAdminWrapper:
        def __init__(
            self, target_bridge: AsyncFabricBridge, target_items: list[dict[str, str]]
        ) -> None:
            self._bridge = target_bridge
            self._items = target_items

        async def admin_bulk_set_labels(
            self,
            *,
            tenant_id: str | None,  # noqa: ARG002
            token: str | None,  # noqa: ARG002
            label_id: str,
            item_ids: list[str],
        ) -> dict[str, Any]:
            id_set = set(item_ids)
            filtered = [it for it in self._items if (it.get("item_id") or it.get("id")) in id_set]
            return await self._bridge.admin_bulk_set_labels(
                items=filtered,
                label_id=label_id,
            )

    admin_proxy: Any = (
        _LabelAdminWrapper(bridge, items) if isinstance(bridge, AsyncFabricBridge) else bridge
    )

    try:
        result = await _set_labels_async(
            items=list(items),
            label_id=label_id,
            label_name=label_name,
            tenant_id=tenant_id,
            admin_scopes=admin_scopes,
            redact_names=redact_names,
            dry_run=dry_run,
            fabric_admin_client=admin_proxy,
        )
    finally:
        if close_client and client is not None and hasattr(client, "aclose"):
            await client.aclose()
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("powerbi_health"))
@requires_scope("powerbi_health")
async def powerbi_health(
    include_engine_details: bool = True,
) -> dict[str, Any]:
    """Diagnose orchestrator health, detected modeling engines, and storage readiness.

    Use this tool when the user asks to:
    - Check if the Power BI MCP orchestrator is running properly.
    - See which external tools/engines are installed (Tabular Editor, DAX optimizer, etc.).
    - Get installation or setup instructions for missing components.

    Args:
        include_engine_details: Whether to return full diagnostic info and remediation tips for each engine.

    Returns:
        Dict with system status, engine availability matrix, active store counts, and remediation advice.
    """
    return await _powerbi_health(
        include_engine_details=include_engine_details,
    )


__all__ = [
    "deploy_to_workspace",
    "run_refresh",
    "run_dax_regression",
    "_fabric_dax_executor",
    "_cap_dax_rows",
    "execute_dax_query",
    "promote_in_pipeline",
    "commit_workspace_to_git",
    "sync_git_to_workspace",
    "set_sensitivity_labels",
    "powerbi_health",
]
