"""Report authoring, layout, performance, and UX/storytelling MCP tools."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from powerbi_orchestrator_mcp.orchestrator.audit_guard import audited
from powerbi_orchestrator_mcp.orchestrator.authorization import (
    SCOPE_WRITE,
    ReadOnlyModeError,
    readonly_mode,
    require_capability_scope,
    requires_scope,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules._app import _parse_json_arg, mcp
from powerbi_orchestrator_mcp.orchestrator.server_modules.annotations import tool_annotations
from powerbi_orchestrator_mcp.tools.audit_report_ux_and_storytelling import (
    audit_report_ux_and_storytelling as _audit_ux,
)
from powerbi_orchestrator_mcp.tools.create_report_from_dataset import (
    create_report_from_dataset as _create_report,
)
from powerbi_orchestrator_mcp.tools.design_report_page_from_requirements import (
    design_report_page_from_requirements as _design_page,
)
from powerbi_orchestrator_mcp.tools.edit_report_visual import edit_report_visual as _edit_visual
from powerbi_orchestrator_mcp.tools.optimize_report_performance import (
    optimize_report_performance as _optimize_perf,
)
from powerbi_orchestrator_mcp.tools.screenshot_report_pages import (
    screenshot_report_pages as _screenshot,
)
from powerbi_orchestrator_mcp.tools.select_visuals_for_kpis import (
    select_visuals_for_kpis as _select_visuals,
)


@mcp.tool(annotations=tool_annotations("create_report_from_dataset"))
@requires_scope("create_report_from_dataset")
@audited("create_report_from_dataset")
async def create_report_from_dataset(
    pbip_path: str,
    page_name: str = "Overview",
    visual_count: int = 2,
    theme: str = "okabe_ito",
    include_card: bool = True,
    inspector: Any = None,
) -> dict[str, Any]:
    """Scaffold a PBIR report folder and layout from an existing semantic model.

    Use this tool when the user asks to:
    - Create a new report (.Report folder) for an existing dataset.
    - Generate starter report pages with cards, charts, and an accessible theme.

    Args:
        pbip_path: Path to the .pbip directory containing the dataset.
        page_name: Name of the initial report page (default: "Overview").
        visual_count: Number of starter visuals to generate.
        theme: Theme name to apply (default: "okabe_ito").
        include_card: Whether to generate a top-line KPI card visual.
        inspector: Optional model inspector.

    Returns:
        Dict with created page path, visual IDs, and scaffolded report files.
    """
    result = _create_report(
        pbip_path=pbip_path,
        page_name=page_name,
        visual_count=visual_count,
        theme=theme,
        include_card=include_card,
        inspector=inspector,
    )
    return result


@mcp.tool(annotations=tool_annotations("edit_report_visual"))
@requires_scope("edit_report_visual")
@audited("edit_report_visual")
async def edit_report_visual(
    pbip_path: str,
    page_name: str,
    visual_id: str,
    type: str | None = None,
    fields_json: Any = None,
    format_json: Any = None,
    position_json: Any = None,
    alt_text: str | None = None,
    is_hidden: bool | None = None,
) -> dict[str, Any]:
    """Modify a visualContainer in a PBIR report page (type, fields, formatting, layout).

    Use this tool when the user asks to:
    - Edit, reformat, or resize a specific chart/visual on a report page.
    - Change visual fields, bindings, alt text, or visibility.

    Args:
        pbip_path: Path to the root .pbip directory.
        page_name: Name of the page containing the visual.
        visual_id: Unique ID of the visualContainer to edit.
        type: New visual type if changing (e.g. "barChart", "lineChart", "card").
        fields_json: Optional dict or JSON string specifying field bindings to update.
        format_json: Optional dict or JSON string specifying formatting options.
        position_json: Optional dict or JSON string with x, y, width, height layout.
        alt_text: New alt text for accessibility.
        is_hidden: Whether to hide the visualContainer.

    Returns:
        Dict with success status, changes applied, and page path.
    """
    fields_str = json.dumps(fields_json) if isinstance(fields_json, (dict, list)) else fields_json
    format_str = json.dumps(format_json) if isinstance(format_json, (dict, list)) else format_json
    position_str = (
        json.dumps(position_json) if isinstance(position_json, (dict, list)) else position_json
    )
    result = _edit_visual(
        pbip_path=pbip_path,
        page_name=page_name,
        visual_id=visual_id,
        type=type,
        fields_json=fields_str,
        format_json=format_str,
        position_json=position_str,
        alt_text=alt_text,
        is_hidden=is_hidden,
    )
    return result


@mcp.tool(annotations=tool_annotations("select_visuals_for_kpis"))
@requires_scope("select_visuals_for_kpis")
async def select_visuals_for_kpis(
    kpis_json: Any,
    audience: str = "executive",
    max_results: int = 3,
    *,
    inspector: Any = None,
) -> dict[str, Any]:
    """Recommend optimal visual types and chart configurations for given KPIs.

    Use this tool when the user asks to:
    - Choose the best charts or visual types for a specific set of KPIs or metrics.
    - Tailor visual recommendations to an audience ('executive', 'analytical', 'operational').
    - Get primary and alternative chart suggestions with rationale based on data types.

    Args:
        kpis_json: List of KPIs or JSON string (each with name, semantic_type, fields, etc.).
        audience: Target persona ("executive", "analytical", "operational").
        max_results: Maximum number of alternative visual recommendations per KPI.
        inspector: Optional model inspector providing column cardinality and schema info.

    Returns:
        Dict with recommended primary visual, alternatives, and rationale for each KPI.
    """
    raw_kpis = _parse_json_arg(kpis_json, default=[])
    payload = json.dumps(raw_kpis) if not isinstance(kpis_json, str) else kpis_json
    result = _select_visuals(
        kpis_json=payload,
        audience=audience,
        max_results=max_results,
        inspector=inspector,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("design_report_page_from_requirements"))
@requires_scope("design_report_page_from_requirements")
@audited("design_report_page_from_requirements")
async def design_report_page_from_requirements(
    pbip_path: str,
    brief: str,
    page_name: str = "Overview",
    audience: str = "executive",
    palette: str = "okabe_ito",
    *,
    inspector: Any = None,
) -> dict[str, Any]:
    """Synthesize a complete PBIR report page layout from a natural language brief.

    Use this tool when the user asks to:
    - Design or generate a new Power BI report page based on business requirements.
    - Automatically select, size, position, and format visuals matching an analytical goal.
    - Apply professional color schemes and visual hierarchy to a page.

    Args:
        pbip_path: Path to the target .pbip directory.
        brief: Natural language description of what the report page should convey.
        page_name: Display name for the newly created report page (default: "Overview").
        audience: Target audience ("executive", "analytical", "operational").
        palette: Color palette name (default: "okabe_ito").
        inspector: Optional model inspector for schema context.

    Returns:
        Dict containing synthesized visual containers, positions, and page metadata.
    """
    result = _design_page(
        pbip_path=pbip_path,
        brief=brief,
        page_name=page_name,
        audience=audience,
        palette=palette,
        inspector=inspector,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("optimize_report_performance"))
@requires_scope("optimize_report_performance")
async def optimize_report_performance(
    pbip_path: str,
    target_load_ms: int = 5000,
) -> dict[str, Any]:
    """Analyze PBIR report pages for visual performance bottlenecks and anti-patterns.

    Use this tool when the user asks to:
    - Diagnose slow-loading report pages or improve visual performance.
    - Identify excessive visual density, expensive custom visuals, or unoptimized filters.

    Args:
        pbip_path: Path to the .pbip directory.
        target_load_ms: Desired maximum page load latency in milliseconds (default: 5000 ms).

    Returns:
        Dict with performance score (0-100), estimated load time, and actionable recommendations.
    """
    result = _optimize_perf(
        pbip_path=pbip_path,
        target_load_ms=target_load_ms,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("audit_report_ux_and_storytelling"))
@requires_scope("audit_report_ux_and_storytelling")
async def audit_report_ux_and_storytelling(
    pbip_path: str,
    page_name: str | None = None,
    audience_assumed: str | None = None,
    strictness: str = "standard",
) -> dict[str, Any]:
    """Evaluate report storytelling, visual hierarchy, cognitive load, and UX design.

    Use this tool when the user asks to:
    - Audit report design quality, narrative flow, or visual hierarchy.
    - Check if a report follows dashboard best practices for a specific audience.

    Args:
        pbip_path: Path to the .pbip directory.
        page_name: Optional specific page name to audit; audits all pages if omitted.
        audience_assumed: Target audience ("executive", "analytical", "operational").
        strictness: Scoring strictness ("lenient", "standard", "strict").

    Returns:
        Dict with UX score (0-100), category breakdowns (hierarchy, density, narrative), and suggestions.
    """
    result = _audit_ux(
        pbip_path=pbip_path,
        page_name=page_name,
        audience_assumed=audience_assumed,
        strictness=strictness,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("screenshot_report_pages"))
@requires_scope("screenshot_report_pages")
@audited("screenshot_report_pages")
async def screenshot_report_pages(
    pbip_path: str,
    pages: list[str] | None = None,
    format: str = "png",
    resolution: str = "desktop",
    output_dir: str = "./screenshots",
    wait_ms: int = 2000,
) -> dict[str, Any]:
    """Capture screenshots or structural wireframes of Power BI report pages.

    Use this tool when the user asks to:
    - Visually inspect or capture report pages for reviews or regression diffs.
    - Generate SVG wireframes or image snapshots of PBIR layouts.

    Args:
        pbip_path: Path to the .pbip directory.
        pages: Optional list of specific page names to capture.
        format: Output format ("png", "svg", "pdf").
        resolution: Target resolution ("desktop", "mobile", "tablet").
        output_dir: Directory where captured images are written.
        wait_ms: Time in ms to wait for visual rendering.

    Returns:
        Dict with output image paths, warnings, and rendering metadata.
    """
    if readonly_mode():
        raise ReadOnlyModeError(
            "screenshot_report_pages writes rendered artifacts and is disabled while PBI_READONLY is set."
        )
    require_capability_scope(SCOPE_WRITE, reason="screenshot_report_pages")
    result = await asyncio.to_thread(
        _screenshot,
        pbip_path=pbip_path,
        pages=pages,
        format=format,
        resolution=resolution,
        output_dir=output_dir,
        wait_ms=wait_ms,
    )
    return result.model_dump(mode="json")


__all__ = [
    "create_report_from_dataset",
    "edit_report_visual",
    "select_visuals_for_kpis",
    "design_report_page_from_requirements",
    "optimize_report_performance",
    "audit_report_ux_and_storytelling",
    "screenshot_report_pages",
]
