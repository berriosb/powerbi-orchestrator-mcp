"""MCP ToolAnnotations registry for all 38 orchestrator tools.

Provides explicit ``read_only_hint``, ``destructive_hint``, ``idempotent_hint``,
and ``open_world_hint`` metadata so MCP clients (Claude Desktop, VS Code
Copilot, Cursor, etc.) can differentiate safe read-only analysis tools from
state-changing local and cloud operations.
"""

from __future__ import annotations

from mcp.types import ToolAnnotations


def _ro(
    *,
    title: str,
    idempotent: bool = True,
    open_world: bool = False,
) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=idempotent,
        open_world_hint=open_world,
    )


def _rw(
    *,
    title: str,
    destructive: bool = False,
    idempotent: bool = False,
    open_world: bool = False,
) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        read_only_hint=False,
        destructive_hint=destructive,
        idempotent_hint=idempotent,
        open_world_hint=open_world,
    )


TOOL_ANNOTATIONS: dict[str, ToolAnnotations] = {
    # Session & planning
    "connect_target": _ro(title="Connect Target", idempotent=False, open_world=True),
    "plan_change": _rw(title="Plan Change", destructive=False, idempotent=False, open_world=False),
    "apply_plan": _rw(title="Apply Plan", destructive=True, idempotent=False, open_world=True),
    # Semantic modeling, auditing & refactoring
    "audit_model_and_report": _ro(title="Audit Model and Report"),
    "diff_models": _ro(title="Diff Models"),
    "pre_deploy_check": _ro(title="Pre-Deploy Quality Gate"),
    "generate_data_dictionary": _rw(
        title="Generate Data Dictionary", destructive=False, idempotent=True
    ),
    "apply_theme_and_accessibility_rules": _rw(
        title="Apply Theme & Accessibility Rules", destructive=False, idempotent=True
    ),
    "add_measure_with_validation": _rw(
        title="Add Measure with Validation", destructive=False, idempotent=False
    ),
    "simplify_dax_measure": _ro(title="Simplify DAX Measure"),
    "abstract_measures": _ro(title="Abstract Duplicate Measures"),
    "abbreviate_names": _ro(title="Abbreviate Long Names"),
    "refactor_to_calculation_groups": _rw(
        title="Refactor to Calculation Groups", destructive=True, idempotent=False
    ),
    "create_semantic_model_from_schema": _rw(
        title="Create Semantic Model from Schema", destructive=False, idempotent=True
    ),
    "setup_rls_and_roles": _rw(
        title="Setup RLS and Roles", destructive=True, idempotent=True, open_world=True
    ),
    # Report authoring & UX
    "create_report_from_dataset": _rw(
        title="Create Report from Dataset", destructive=False, idempotent=True
    ),
    "edit_report_visual": _rw(title="Edit Report Visual", destructive=False, idempotent=True),
    "select_visuals_for_kpis": _ro(title="Select Visuals for KPIs"),
    "design_report_page_from_requirements": _rw(
        title="Design Report Page from Requirements", destructive=False, idempotent=True
    ),
    "optimize_report_performance": _ro(title="Optimize Report Performance"),
    "audit_report_ux_and_storytelling": _ro(title="Audit Report UX & Storytelling"),
    "screenshot_report_pages": _rw(
        title="Screenshot Report Pages", destructive=False, idempotent=True
    ),
    # Fabric / Power BI Service cloud & diagnostics
    "deploy_to_workspace": _rw(
        title="Deploy to Fabric Workspace", destructive=True, idempotent=False, open_world=True
    ),
    "run_refresh": _rw(
        title="Run Dataset Refresh", destructive=False, idempotent=False, open_world=True
    ),
    "run_dax_regression": _rw(
        title="Run DAX Regression Suite", destructive=False, idempotent=True, open_world=True
    ),
    "execute_dax_query": _ro(title="Execute DAX Query", idempotent=True, open_world=True),
    "promote_in_pipeline": _rw(
        title="Promote in Deployment Pipeline", destructive=True, idempotent=False, open_world=True
    ),
    "commit_workspace_to_git": _rw(
        title="Commit Workspace to Git", destructive=False, idempotent=False, open_world=True
    ),
    "sync_git_to_workspace": _rw(
        title="Sync Git to Workspace", destructive=True, idempotent=False, open_world=True
    ),
    "set_sensitivity_labels": _rw(
        title="Set Sensitivity Labels", destructive=True, idempotent=True, open_world=True
    ),
    "powerbi_health": _ro(title="Power BI Orchestrator Health", idempotent=True, open_world=False),
    # Operational KPIs & verified reporting delivery
    "define_kpi_catalog": _rw(title="Define KPI Catalog", destructive=False, idempotent=True),
    "ingest_source_table": _rw(title="Ingest Source Table", destructive=False, idempotent=True),
    "compute_process_kpis": _ro(title="Compute Process KPIs", idempotent=True, open_world=True),
    "export_kpi_report_bundle": _rw(
        title="Export KPI Report Bundle", destructive=False, idempotent=True
    ),
    "draft_report_summary": _ro(title="Draft & Verify Report Summary"),
    "send_report_email": _rw(
        title="Send Report Email", destructive=True, idempotent=False, open_world=True
    ),
    "check_report_data_consistency": _ro(
        title="Check Report Data Consistency", idempotent=True, open_world=True
    ),
}


def tool_annotations(tool_name: str) -> ToolAnnotations:
    """Return the MCP ``ToolAnnotations`` registered for ``tool_name``."""
    return TOOL_ANNOTATIONS[tool_name]


__all__ = ["TOOL_ANNOTATIONS", "tool_annotations"]
