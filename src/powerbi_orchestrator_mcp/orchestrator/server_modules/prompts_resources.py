"""MCP Prompts and Resources for guided Power BI workflows and readiness."""

from __future__ import annotations

import json

from powerbi_orchestrator_mcp import __version__
from powerbi_orchestrator_mcp.orchestrator.readiness import collect_readiness
from powerbi_orchestrator_mcp.orchestrator.server_modules._app import mcp


@mcp.resource(
    "powerbi://health/readiness",
    name="deployment_readiness",
    description="Live deployment readiness snapshot (read boundary, transport, audit mode, workspace status).",
    mime_type="application/json",
)
def deployment_readiness_resource() -> str:
    """Return the current deployment readiness checks as JSON without exposing secrets."""
    findings = collect_readiness()
    payload = {
        "version": __version__,
        "ready": all(f.ok for f in findings),
        "checks": [
            {
                "name": f.name,
                "ok": f.ok,
                "severity": f.severity,
            }
            for f in findings
        ],
    }
    return json.dumps(payload, indent=2)


@mcp.prompt(
    name="safe_rename_workflow",
    description="Step-by-step workflow to safely rename a column or measure across model and report visuals with rollback.",
)
def safe_rename_workflow(
    pbip_path: str,
    old_path: str,
    new_path: str,
) -> str:
    """Guide the LLM through a safe cross-engine rename."""
    return (
        f"Perform a safe cross-engine rename on PBIP project `{pbip_path}` from "
        f"`{old_path}` to `{new_path}`:\n"
        f"1. Call `connect_target(target_type='pbip_folder', target_ref='{pbip_path}')`.\n"
        f"2. Call `plan_change(intent='safe_rename', options={{'old_path': '{old_path}', "
        f"'new_path': '{new_path}', 'scope': 'full'}})`.\n"
        f"3. Review the returned YAML plan and risk score with the user.\n"
        f"4. Run `apply_plan(plan_id=..., dry_run=True)` first, then apply with "
        f"`dry_run=False` once approved.\n"
        f"5. Verify the result with `audit_model_and_report(pbip_path='{pbip_path}')`."
    )


@mcp.prompt(
    name="audit_and_fix_workflow",
    description="Audit a PBIP project (BPA, DAX, WCAG, UX), apply accessibility fixes, and re-audit to verify improvement.",
)
def audit_and_fix_workflow(pbip_path: str, palette: str = "okabe_ito") -> str:
    """Guide the LLM through the audit -> remediate -> re-audit loop."""
    return (
        f"Run a full audit-and-remediate loop on `{pbip_path}`:\n"
        f"1. Call `audit_model_and_report(pbip_path='{pbip_path}')` and "
        f"`audit_report_ux_and_storytelling(pbip_path='{pbip_path}')`.\n"
        f"2. Summarize blocking errors, warnings, and skipped checks.\n"
        f"3. Apply `apply_theme_and_accessibility_rules(pbip_path='{pbip_path}', "
        f"palette='{palette}', auto_backfill_alt_text=True)` if WCAG findings exist.\n"
        f"4. Re-run `audit_model_and_report(pbip_path='{pbip_path}')` to confirm score improvement."
    )


@mcp.prompt(
    name="deploy_with_gates_workflow",
    description="Audit a PBIP project, evaluate the fail-closed pre-deploy gate, dry-run deployment, and publish safely.",
)
def deploy_with_gates_workflow(
    pbip_path: str,
    workspace_id: str,
    gate_profile: str = "strict",
) -> str:
    """Guide the LLM through a gated, dry-run-first Fabric deployment."""
    return (
        f"Deploy `{pbip_path}` to Fabric workspace `{workspace_id}` using the "
        f"`{gate_profile}` gate profile:\n"
        f"1. Run `audit_model_and_report(pbip_path='{pbip_path}')`.\n"
        f"2. Evaluate `pre_deploy_check(findings_json=..., profile='{gate_profile}')`.\n"
        f"3. Run `deploy_to_workspace(pbip_path='{pbip_path}', workspace_id='{workspace_id}', "
        f"findings_json=..., gate_profile='{gate_profile}', dry_run=True)`.\n"
        f"4. Only after explicit user confirmation, re-run with `dry_run=False`."
    )


__all__ = [
    "audit_and_fix_workflow",
    "deploy_with_gates_workflow",
    "deployment_readiness_resource",
    "safe_rename_workflow",
]
