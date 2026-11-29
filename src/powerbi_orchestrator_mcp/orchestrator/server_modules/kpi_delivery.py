"""Operational KPI catalog, ingestion, verified reporting, and email delivery MCP tools."""

from __future__ import annotations

from typing import Any, Literal, cast

from powerbi_orchestrator_mcp.orchestrator.audit_guard import audited
from powerbi_orchestrator_mcp.orchestrator.authorization import (
    SCOPE_WRITE,
    require_capability_scope,
    requires_scope,
)
from powerbi_orchestrator_mcp.orchestrator.server_modules._app import _parse_json_arg, mcp
from powerbi_orchestrator_mcp.orchestrator.server_modules.annotations import tool_annotations
from powerbi_orchestrator_mcp.tools.check_report_data_consistency import (
    check_report_data_consistency as _check_report_data_consistency,
)
from powerbi_orchestrator_mcp.tools.compute_process_kpis import (
    compute_process_kpis as _compute_process_kpis,
)
from powerbi_orchestrator_mcp.tools.define_kpi_catalog import (
    define_kpi_catalog as _define_kpi_catalog,
)
from powerbi_orchestrator_mcp.tools.draft_report_summary import (
    draft_report_summary as _draft_report_summary,
)
from powerbi_orchestrator_mcp.tools.export_kpi_report_bundle import (
    export_kpi_report_bundle as _export_kpi_report_bundle,
)
from powerbi_orchestrator_mcp.tools.ingest_source_table import (
    ingest_source_table as _ingest_source_table,
)
from powerbi_orchestrator_mcp.tools.send_report_email import (
    send_report_email as _send_report_email,
)


@mcp.tool(annotations=tool_annotations("define_kpi_catalog"))
@requires_scope("define_kpi_catalog")
@audited("define_kpi_catalog")
async def define_kpi_catalog(
    catalog_path: str,
    kpis: Any = None,
    version: str = "1.0.0",
    approver: str | None = None,
    merge: bool = True,
    include_process_preset: bool = False,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Create, merge, and validate a versioned YAML KPI catalog.

    Args:
        catalog_path: Target YAML path inside PBI_WORKSPACE_ROOT.
        kpis: Optional list (or JSON string) of KPI definition objects.
        version: Catalog semantic version string.
        approver: Optional human approver / owner tag.
        merge: Merge incoming KPIs into existing catalog when True.
        include_process_preset: Seed the 7 built-in operational/process KPIs.
        dry_run: Preview diff/validation without writing to disk (default True).

    Returns:
        Dict with validation result, catalog SHA-256, and unified YAML diff.
    """
    parsed_kpis = _parse_json_arg(kpis, default=None) if kpis is not None else None
    result = await _define_kpi_catalog(
        catalog_path=catalog_path,
        kpis=parsed_kpis,
        version=version,
        approver=approver,
        merge=merge,
        include_process_preset=include_process_preset,
        dry_run=dry_run,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("ingest_source_table"))
@requires_scope("ingest_source_table")
@audited("ingest_source_table")
async def ingest_source_table(
    source_path: str,
    target_pbip_dir: str,
    table_name: str,
    expected_schema: Any,
    sheet_name: str | None = None,
    key_columns: list[str] | None = None,
    allow_extra_columns: bool = True,
    max_rows: int = 100_000,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Validate and stage an Excel/CSV source table into a PBIP semantic model.

    Args:
        source_path: Path to source .xlsx/.xlsm/.csv file inside PBI_WORKSPACE_ROOT.
        target_pbip_dir: Path to target PBIP workspace directory.
        table_name: Validated target Power BI table identifier.
        expected_schema: Dict (or JSON string) mapping column names to expected types.
        sheet_name: Optional Excel worksheet name.
        key_columns: Optional key columns checked for nulls and duplicates.
        allow_extra_columns: Permit unmapped source columns when True.
        max_rows: Safety row cap per file (capped at 100,000).
        dry_run: Validate only without writing TMDL/staged CSV files (default True).

    Returns:
        Dict with schema/key validation findings, row counts, and staged artifacts.
    """
    parsed_schema = _parse_json_arg(expected_schema, default={})
    schema_dict = cast(dict[str, Any], parsed_schema if isinstance(parsed_schema, dict) else {})
    result = await _ingest_source_table(
        source_path=source_path,
        target_pbip_dir=target_pbip_dir,
        table_name=table_name,
        expected_schema=schema_dict,
        sheet_name=sheet_name,
        key_columns=key_columns,
        allow_extra_columns=allow_extra_columns,
        max_rows=max_rows,
        dry_run=dry_run,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("compute_process_kpis"))
@requires_scope("compute_process_kpis")
async def compute_process_kpis(
    source_path: str | None = None,
    sheet_name: str | None = None,
    workspace_id: str | None = None,
    dataset_id: str | None = None,
    catalog_path: str | None = None,
    kpi_ids: list[str] | None = None,
    as_of_date: str | None = None,
    area_filter: str | None = None,
    dax_table_name: str = "Control",
    impersonated_user_name: str | None = None,
    fabric_client: Any = None,
    auth_mode: str | None = None,
    tenant_id: str | None = None,
    client_id: str | None = None,
) -> dict[str, Any]:
    """Deterministically compute process KPIs from Excel/CSV or Power BI dataset.

    Args:
        source_path: Optional Excel/CSV file path inside PBI_WORKSPACE_ROOT.
        sheet_name: Optional Excel sheet name.
        workspace_id: Optional Power BI / Fabric workspace GUID for DAX queries.
        dataset_id: Optional Power BI / Fabric dataset GUID.
        catalog_path: Optional YAML KPI catalog path (defaults to built-in preset).
        kpi_ids: Optional subset of KPI IDs to compute.
        as_of_date: Optional ISO date YYYY-MM-DD for overdue/cycle calculations.
        area_filter: Optional area filter (operaciones, proyectos, compras, hsec, etc.).
        dax_table_name: Fallback table name when executing DAX expressions.
        impersonated_user_name: Optional RLS effective username (requires write scope).
        fabric_client: Optional injected FabricClient for testing.
        auth_mode: Optional auth mode override.
        tenant_id: Optional Entra ID tenant.
        client_id: Optional Entra ID client ID.

    Returns:
        Dict with deterministic KPI values, Decimal precision metadata, and warnings.
    """
    if impersonated_user_name:
        require_capability_scope(
            SCOPE_WRITE,
            reason=f"compute_process_kpis(impersonated_user_name={impersonated_user_name!r})",
        )
    result = await _compute_process_kpis(
        source_path=source_path,
        sheet_name=sheet_name,
        workspace_id=workspace_id,
        dataset_id=dataset_id,
        catalog_path=catalog_path,
        kpi_ids=kpi_ids,
        as_of_date=as_of_date,
        area_filter=area_filter,
        dax_table_name=dax_table_name,
        impersonated_user_name=impersonated_user_name,
        fabric_client=fabric_client,
        auth_mode=auth_mode,
        tenant_id=tenant_id,
        client_id=client_id,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("export_kpi_report_bundle"))
@requires_scope("export_kpi_report_bundle")
@audited("export_kpi_report_bundle")
async def export_kpi_report_bundle(
    computed_kpis: Any,
    output_dir: str,
    report_title: str = "Reporte de Control y KPIs",
    summary_text: str | None = None,
    detail_rows_path: str | None = None,
    detail_sheet_name: str | None = None,
    formats: list[Literal["xlsx", "pdf"]] | None = None,
    include_pii_columns: bool = False,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Render deterministic KPIs into printable PDF and styled Excel files.

    Args:
        computed_kpis: ComputeProcessKpisResult dict (or JSON string).
        output_dir: Destination folder inside PBI_WORKSPACE_ROOT.
        report_title: Printable report header/title.
        summary_text: Optional verified executive summary text to embed in PDF/XLSX.
        detail_rows_path: Optional source Excel/CSV to include as bounded detail tab.
        detail_sheet_name: Optional worksheet name for detail_rows_path.
        formats: Output formats subset of ["xlsx", "pdf"].
        include_pii_columns: Preserve PII-named columns in detail tab when True (default False).
        dry_run: Plan artifact paths without writing files when True (default True).

    Returns:
        Dict with generated file paths, SHA-256 checksums, stripped PII columns, and status.
    """
    parsed_kpis = _parse_json_arg(computed_kpis, default={})
    kpis_dict = cast(dict[str, Any], parsed_kpis if isinstance(parsed_kpis, dict) else {})
    result = await _export_kpi_report_bundle(
        computed_kpis=kpis_dict,
        output_dir=output_dir,
        report_title=report_title,
        summary_text=summary_text,
        detail_rows_path=detail_rows_path,
        detail_sheet_name=detail_sheet_name,
        formats=formats,
        include_pii_columns=include_pii_columns,
        dry_run=dry_run,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("draft_report_summary"))
@requires_scope("draft_report_summary")
async def draft_report_summary(
    computed_kpis: Any,
    audience: Literal["operations", "contract_admin", "external_client"] = "operations",
    cadence: Literal["daily", "weekly", "monthly"] = "daily",
    candidate_narrative: str | None = None,
    language: Literal["es", "en"] = "es",
    allowed_extra_numbers: list[float] | None = None,
) -> dict[str, Any]:
    """Build bounded executive summary prompt and verify cited KPI figures.

    Args:
        computed_kpis: ComputeProcessKpisResult dict (or JSON string).
        audience: Target reader profile ("operations", "contract_admin", "external_client").
        cadence: Reporting cadence ("daily", "weekly", "monthly").
        candidate_narrative: Optional LLM-drafted prose to verify against KPI numbers.
        language: Prompt language ("es" or "en").
        allowed_extra_numbers: Explicit whitelist for non-KPI reference figures (e.g. years).

    Returns:
        Dict with bounded prompt bundle, verification flag, and any unverified numeric tokens.
    """
    parsed_kpis = _parse_json_arg(computed_kpis, default={})
    kpis_dict = cast(dict[str, Any], parsed_kpis if isinstance(parsed_kpis, dict) else {})
    result = await _draft_report_summary(
        computed_kpis=kpis_dict,
        audience=audience,
        cadence=cadence,
        candidate_narrative=candidate_narrative,
        language=language,
        allowed_extra_numbers=allowed_extra_numbers,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("send_report_email"))
@requires_scope("send_report_email")
@audited("send_report_email")
async def send_report_email(
    recipients_to: list[str],
    subject: str,
    body_markdown: str,
    recipients_cc: list[str] | None = None,
    attachment_paths: list[str] | None = None,
    audience_profile: Literal["internal_ops", "internal_admin", "external_client"] = "internal_ops",
    report_cadence: Literal["daily", "weekly", "monthly"] = "daily",
    confirm_external_send: bool = False,
    transport: Literal["auto", "graph", "smtp"] = "auto",
    sender_address: str | None = None,
    dry_run: bool = True,
    max_attachment_bytes: int = 10 * 1024 * 1024,
    graph_client: Any = None,
    smtp_sender: Any = None,
) -> dict[str, Any]:
    """Validate recipients/attachments and send a report bundle via Graph or SMTP.

    Args:
        recipients_to: Primary recipient email addresses (logged redacted as SHA-256 hashes).
        subject: Email subject line.
        body_markdown: Email body content (markdown/plain text).
        recipients_cc: Optional CC recipient email addresses.
        attachment_paths: Optional attachment paths inside PBI_WORKSPACE_ROOT.
        audience_profile: Target audience profile ("internal_ops", "internal_admin", "external_client").
        report_cadence: Report cadence ("daily", "weekly", "monthly").
        confirm_external_send: Explicit confirmation required before external client sends.
        transport: Delivery transport ("auto", "graph", "smtp").
        sender_address: Sender address / UPN override.
        dry_run: Validate domains, external gate, and attachment sizes without sending (default True).
        max_attachment_bytes: Maximum allowed total attachment size in bytes.
        graph_client: Optional injected Graph client for testing.
        smtp_sender: Optional injected SMTP callable for testing.

    Returns:
        Dict with delivery status, transport used, redacted recipient hashes, and block reasons.
    """
    result = await _send_report_email(
        recipients_to=recipients_to,
        subject=subject,
        body_markdown=body_markdown,
        recipients_cc=recipients_cc,
        attachment_paths=attachment_paths,
        audience_profile=audience_profile,
        report_cadence=report_cadence,
        confirm_external_send=confirm_external_send,
        transport=transport,
        sender_address=sender_address,
        dry_run=dry_run,
        max_attachment_bytes=max_attachment_bytes,
        graph_client=graph_client,
        smtp_sender=smtp_sender,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("check_report_data_consistency"))
@requires_scope("check_report_data_consistency")
async def check_report_data_consistency(
    workspace_id: str,
    dataset_id: str,
    source_path: str | None = None,
    sheet_name: str | None = None,
    catalog_path: str | None = None,
    expected_kpis: Any = None,
    tolerance_pct: float = 0.001,
    as_of_date: str | None = None,
    query_executor: Any = None,
    fabric_client: Any = None,
    auth_mode: str | None = None,
    tenant_id: str | None = None,
    client_id: str | None = None,
) -> dict[str, Any]:
    """Reconcile expected or source-file KPIs against a live Power BI dataset.

    Args:
        workspace_id: Power BI / Fabric workspace GUID.
        dataset_id: Power BI / Fabric dataset GUID.
        source_path: Optional Excel/CSV source file for independent baseline calculation.
        sheet_name: Optional Excel worksheet name.
        catalog_path: Optional YAML KPI catalog path.
        expected_kpis: Optional dict (or JSON string) of explicit expected KPI numbers.
        tolerance_pct: Allowed relative discrepancy ratio before flagging mismatch (default 0.001).
        as_of_date: Optional ISO date YYYY-MM-DD for source baseline calculation.
        query_executor: Optional injected DAX query executor callable for testing.
        fabric_client: Optional injected FabricClient for testing.
        auth_mode: Optional auth mode override.
        tenant_id: Optional Entra ID tenant.
        client_id: Optional Entra ID client ID.

    Returns:
        Dict with overall consistency flag and per-KPI source vs dataset discrepancy details.
    """
    parsed_expected = (
        _parse_json_arg(expected_kpis, default=None) if expected_kpis is not None else None
    )
    expected_dict = (
        cast(dict[str, float], parsed_expected) if isinstance(parsed_expected, dict) else None
    )
    result = await _check_report_data_consistency(
        workspace_id=workspace_id,
        dataset_id=dataset_id,
        source_path=source_path,
        sheet_name=sheet_name,
        catalog_path=catalog_path,
        expected_kpis=expected_dict,
        tolerance_pct=tolerance_pct,
        as_of_date=as_of_date,
        query_executor=query_executor,
        fabric_client=fabric_client,
        auth_mode=auth_mode,
        tenant_id=tenant_id,
        client_id=client_id,
    )
    return result.model_dump(mode="json")


__all__ = [
    "define_kpi_catalog",
    "ingest_source_table",
    "compute_process_kpis",
    "export_kpi_report_bundle",
    "draft_report_summary",
    "send_report_email",
    "check_report_data_consistency",
]
