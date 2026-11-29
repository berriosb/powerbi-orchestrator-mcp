"""Semantic modeling, auditing, and DAX refactoring MCP tools."""

from __future__ import annotations

import json
from typing import Any

from powerbi_orchestrator_mcp.cloud.auth import AuthConfig, FabricCredential
from powerbi_orchestrator_mcp.cloud.fabric_client import FabricClient
from powerbi_orchestrator_mcp.cloud.tool_adapters import AsyncFabricBridge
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
from powerbi_orchestrator_mcp.tools.abbreviate_names import abbreviate_names as _abbreviate
from powerbi_orchestrator_mcp.tools.abstract_measures import abstract_measures as _abstract
from powerbi_orchestrator_mcp.tools.add_measure_with_validation import (
    add_measure_with_validation as _add_measure,
)
from powerbi_orchestrator_mcp.tools.apply_theme_and_accessibility_rules import (
    apply_theme_and_accessibility_rules as _apply_theme,
)
from powerbi_orchestrator_mcp.tools.audit_model_and_report import audit_model_and_report as _audit
from powerbi_orchestrator_mcp.tools.create_semantic_model_from_schema import (
    create_semantic_model_from_schema_async as _create_model_async,
)
from powerbi_orchestrator_mcp.tools.diff_models import diff_models as _diff
from powerbi_orchestrator_mcp.tools.generate_data_dictionary import (
    generate_data_dictionary as _data_dict,
)
from powerbi_orchestrator_mcp.tools.pre_deploy_check import pre_deploy_check as _pre_deploy
from powerbi_orchestrator_mcp.tools.refactor_to_calculation_groups import (
    RefactorResult,
)
from powerbi_orchestrator_mcp.tools.refactor_to_calculation_groups import (
    refactor_to_calculation_groups as _refactor,
)
from powerbi_orchestrator_mcp.tools.setup_rls_and_roles import (
    setup_rls_and_roles_async as _setup_rls_async,
)
from powerbi_orchestrator_mcp.tools.simplify_dax_measure import (
    simplify_dax_measure as _simplify_dax,
)


@mcp.tool(annotations=tool_annotations("audit_model_and_report"))
@requires_scope("audit_model_and_report")
async def audit_model_and_report(
    pbip_path: str,
    bpa_ruleset: str = "default",
    dax_measures_json: Any = "{}",
    bpa: bool = True,
    dax_lint: bool = True,
    accessibility: bool = True,
    naming: bool = True,
) -> dict[str, Any]:
    """Composite quality and compliance audit on a Power BI project (PBIP).

    Use this tool when the user asks to:
    - Audit, inspect, or validate a Power BI project (.pbip) or semantic model.
    - Check Best Practice Analyzer (BPA) rules, DAX code quality, or naming conventions.
    - Validate WCAG 2.1 accessibility (contrast, missing alt text, chart readability).

    Args:
        pbip_path: Path to the root .pbip directory or folder.
        bpa_ruleset: Best practice ruleset to run ("default", "strict", "lenient").
        dax_measures_json: Optional JSON string or dictionary mapping measure names to DAX expressions.
        bpa: Whether to execute Tabular BPA checks.
        dax_lint: Whether to execute static DAX linting checks.
        accessibility: Whether to audit WCAG 2.1 accessibility on report pages.
        naming: Whether to validate column, measure, and table naming conventions.

    Returns:
        Dict with overall score (0-100), pass/fail status, and categorized findings.
    """
    dax_measures = _parse_json_arg(dax_measures_json, default={})
    if not isinstance(dax_measures, dict):
        dax_measures = {}
    from powerbi_orchestrator_mcp.tools.audit_model_and_report import (
        AuditCheck as _AC,
    )

    result = await _audit(
        pbip_path=pbip_path,
        bpa_ruleset=bpa_ruleset,
        dax_measures=dax_measures,
        checks=_AC(bpa=bpa, dax_lint=dax_lint, accessibility=accessibility, naming=naming),
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("diff_models"))
@requires_scope("diff_models")
async def diff_models(
    before: str,
    after: str,
) -> dict[str, Any]:
    """Compare two semantic models and report structural differences.

    Use this tool when the user asks to:
    - Compare two versions of a Power BI model or PBIP directory.
    - See what tables, columns, measures, or relationships changed between branches or releases.

    Args:
        before: Path to the baseline PBIP directory.
        after: Path to the target PBIP directory.

    Returns:
        Dict detailing added, removed, and modified tables, columns, measures, and relationships.
    """
    result = _diff(before=before, after=after)
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("pre_deploy_check"))
@requires_scope("pre_deploy_check")
async def pre_deploy_check(
    findings_json: Any = "[]",
    profile: str = "standard",
) -> dict[str, Any]:
    """Evaluate audit findings against a pre-deployment quality gate profile.

    Use this tool when the user asks to:
    - Check whether audit findings block deployment or meet quality criteria.
    - Validate findings against 'strict', 'standard', or 'lenient' governance gates.

    Args:
        findings_json: List or JSON string of audit findings to evaluate.
        profile: Gate profile to evaluate against ("strict", "standard", "lenient").

    Returns:
        Dict with gate decision (passed=True/False), blocking findings, and warnings.
    """
    findings = _parse_json_arg(findings_json, default=[])
    if not isinstance(findings, list):
        findings = []
    result = _pre_deploy(findings, profile=profile)
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("generate_data_dictionary"))
@requires_scope("generate_data_dictionary")
@audited("generate_data_dictionary")
async def generate_data_dictionary(
    pbip_path: str,
    output_path: str | None = None,
    inspector: Any = None,
) -> dict[str, Any]:
    """Generate Markdown documentation and Mermaid ER diagram for a semantic model.

    Use this tool when the user asks to:
    - Document a Power BI dataset or semantic model.
    - Generate a data dictionary listing all tables, columns, types, and descriptions.
    - Create a Mermaid entity-relationship (ER) diagram of the model.

    Args:
        pbip_path: Path to the .pbip directory.
        output_path: Optional file path to save the generated Markdown.
        inspector: Optional model inspector.

    Returns:
        Dict with data dictionary markdown content, table count, measure count, and output path.
    """
    if output_path:
        if readonly_mode():
            raise ReadOnlyModeError(
                "Refusing 'generate_data_dictionary' with output_path: server is in read-only mode."
            )
        require_capability_scope(SCOPE_WRITE, reason="generate_data_dictionary(output_path=...)")
    result = _data_dict(
        pbip_path=pbip_path,
        output_path=output_path,
        inspector=inspector,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("apply_theme_and_accessibility_rules"))
@requires_scope("apply_theme_and_accessibility_rules")
@audited("apply_theme_and_accessibility_rules")
async def apply_theme_and_accessibility_rules(
    pbip_path: str,
    palette: str = "okabe_ito",
    auto_backfill_alt_text: bool = True,
    alt_text_template: str = "{visual_type} visualizing measure {first_measure}",
) -> dict[str, Any]:
    """Apply a colorblind-safe theme, backfill visual alt text, and re-audit WCAG.

    Use this tool when the user asks to:
    - Make a report accessible and WCAG 2.1 compliant.
    - Apply a colorblind-safe palette (e.g. Okabe-Ito, ColorBrewer).
    - Automatically generate informative alt text for visuals lacking descriptions.

    Args:
        pbip_path: Path to the .pbip directory.
        palette: Colorblind-safe palette name ("okabe_ito", "colorbrewer").
        auto_backfill_alt_text: Whether to generate missing alt text on visuals.
        alt_text_template: Format template for generated alt text.

    Returns:
        Dict with updated WCAG score, modified visual count, and theme update details.
    """
    result = _apply_theme(
        pbip_path=pbip_path,
        palette=palette,
        auto_backfill_alt_text=auto_backfill_alt_text,
        alt_text_template=alt_text_template,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("add_measure_with_validation"))
@requires_scope("add_measure_with_validation")
@audited("add_measure_with_validation")
async def add_measure_with_validation(
    target: str,
    measure_name: str,
    table: str,
    expression: str,
    format_string: str | None = None,
    description: str | None = None,
    is_hidden: bool = False,
    fail_on_severity: str = "warning",
    dry_run: bool = True,
    runtime_check: bool = False,
    measure_writer: Any = None,
) -> dict[str, Any]:
    """Add a DAX measure to a semantic model with automated linting and validation.

    Use this tool when the user asks to:
    - Create or add a new DAX measure to a Power BI model.
    - Validate DAX syntax and best practices (preventing division by zero, unformatted measures, etc.).
    - Dry-run a measure to check for lint issues before committing to TMDL.

    Args:
        target: Target PBIP directory or TMDL path.
        measure_name: Name of the measure to create.
        table: Target table where the measure will reside.
        expression: DAX formula for the measure (e.g. "DIVIDE([Total Sales], [Units], 0)").
        format_string: Format string (e.g. "$#,##0.00", "0.0%").
        description: Measure documentation or business description.
        is_hidden: Whether the measure should be hidden in report view.
        fail_on_severity: Minimum lint severity that blocks creation ("error", "warning", "info").
        dry_run: If True (DEFAULT), validate lint rules without writing to disk.
            Pass dry_run=False explicitly to persist the measure.
        runtime_check: Whether to execute the measure against an active engine if connected.
        measure_writer: Optional custom measure writer callable. Not reachable
            from an MCP client — the server wires the modeling engine instead.

    Returns:
        Dict with success status, lint findings, and modified file paths.
    """
    if measure_writer is None:
        # An MCP client cannot inject a Python callable, so over the
        # protocol this was always None and the tool could not write
        # anything — it answered "no measure_writer available". Build the
        # writer from the modeling engine the orchestrator has.
        from powerbi_orchestrator_mcp.orchestrator.engine_wiring import (
            build_measure_writer,
        )

        measure_writer = build_measure_writer()

    result = _add_measure(
        target=target,
        measure_name=measure_name,
        table=table,
        expression=expression,
        format_string=format_string,
        description=description,
        is_hidden=is_hidden,
        fail_on_severity=fail_on_severity,
        dry_run=dry_run,
        runtime_check=runtime_check,
        measure_writer=measure_writer,
    )
    return result


@mcp.tool(annotations=tool_annotations("simplify_dax_measure"))
@requires_scope("simplify_dax_measure")
async def simplify_dax_measure(
    expression: str | None = None,
    pbip_path: str | None = None,
    measure: str | None = None,
    all_measures: bool = False,
    apply_lint: bool = True,
) -> dict[str, Any]:
    """Rewrite a DAX expression in its shorter, equivalent form.

    Use this tool when the user asks to:
    - Simplify, tidy or shorten a DAX measure.
    - Find the measures in a model that are written the long way.
    - Replace a hand-rolled blank check, error check or IF chain with
      the function that already does it.

    Args:
        expression: The DAX expression to simplify. Mutually exclusive
            with pbip_path.
        pbip_path: A PBIP project to read the measures from.
        measure: The measure to simplify. Requires pbip_path.
        all_measures: Simplify every measure in the project and report
            which ones could be written shorter. Requires pbip_path.
        apply_lint: Include the linter verdict before and after, so a
            rewrite that silences a finding — or creates one — is visible.

    Returns:
        Dict with the simplified expression and the rewrites that
        produced it. The equivalence is *structural*: the expression is
        never evaluated against data, so the rewrite changes the shape
        and not the meaning, and a reader can check it. An expression
        that could not be parsed comes back unchanged, with the reason.

        This tool writes nothing. To apply the result, pass the
        simplified expression to add_measure_with_validation.
    """
    return _simplify_dax(
        expression=expression,
        pbip_path=pbip_path,
        measure=measure,
        all_measures=all_measures,
        apply_lint=apply_lint,
    )


@mcp.tool(annotations=tool_annotations("abstract_measures"))
@requires_scope("abstract_measures")
async def abstract_measures(
    pbip_path: str,
    table: str | None = None,
    min_group_size: int = 2,
) -> dict[str, Any]:
    """Find the logic that is written more than once in a semantic model.

    Use this tool when the user asks to:
    - Find duplicated or copy-pasted logic across measures.
    - Know which measures compute the same thing and could share one.
    - Find the measures that differ only in a number or a column, which
      is what a calculation group is for.

    Args:
        pbip_path: Path to the root .pbip directory.
        table: Only look at the measures of this table.
        min_group_size: How many measures have to share a shape before
            it is reported. Two is the minimum.

    Returns:
        Dict with the groups found and, for each, what the duplication
        looks like: which measures share it and where exactly they
        differ.

        It does not write anything and does not apply the abstraction. A
        Tabular measure cannot take a parameter, so the answer is a
        calculation group, a helper table or a rewrite in place — and
        which one is right depends on the model.
    """
    return _abstract(
        pbip_path=pbip_path,
        table=table,
        min_group_size=min_group_size,
    )


@mcp.tool(annotations=tool_annotations("abbreviate_names"))
@requires_scope("abbreviate_names")
async def abbreviate_names(
    pbip_path: str,
    kind: str = "both",
    max_length: int = 40,
    abbreviate_words: bool = True,
    drop_filler_words: bool = True,
) -> dict[str, Any]:
    """Propose shorter names for the measures and columns that need them.

    Use this tool when the user asks to:
    - Shorten, abbreviate or tidy up measure and column names.
    - Find the names that have grown too long to read.
    - Prepare a batch of renames before applying them.

    Args:
        pbip_path: Path to the root .pbip directory.
        kind: "measures", "columns" or "both".
        max_length: Above this length, a name is a candidate.
        abbreviate_words: Shorten the words that have a standard
            abbreviation ("Amount" to "Amt", "Quantity" to "Qty").
        drop_filler_words: Drop the words that carry no meaning ("of",
            "the", "in").

    Returns:
        Dict with the proposals and a rename map ready for
        plan_change(intent="safe_rename").

        It does not rename anything. A name that cannot be shortened
        without changing what it says is reported as needing a name by
        hand, and a proposal that would collide with an existing name
        is adjusted.
    """
    return _abbreviate(
        pbip_path=pbip_path,
        kind=kind,
        max_length=max_length,
        abbreviate_words=abbreviate_words,
        drop_filler_words=drop_filler_words,
    )


@mcp.tool(annotations=tool_annotations("refactor_to_calculation_groups"))
@requires_scope("refactor_to_calculation_groups")
@audited("refactor_to_calculation_groups")
async def refactor_to_calculation_groups(
    target: str,
    min_candidates: int = 3,
    reconcile_strategy: str = "strict",
    preserve_originals: bool = False,
    auto_apply: bool = False,
    *,
    inspector: Any = None,
    measure_writer: Any = None,
) -> dict[str, Any]:
    """Consolidate repetitive measures (e.g. YTD, QTD, PY) into calculation groups.

    Use this tool when the user asks to:
    - Refactor or clean up redundant DAX measures using calculation groups.
    - Reduce model complexity and standardize time intelligence calculations.

    Args:
        target: Target PBIP directory or TMDL path.
        min_candidates: Minimum measure patterns needed to trigger consolidation.
        reconcile_strategy: "strict" or "lenient".
        preserve_originals: Whether to keep original measures alongside the calculation group.
        auto_apply: If True, write calculation items immediately; if False, return proposed refactoring plan.
        inspector: Optional model inspector.
        measure_writer: Optional measure writer callable.

    Returns:
        Dict with proposed or applied calculation items, candidate measures, and impact assessment.
    """
    if inspector is None or measure_writer is None:
        # An MCP client cannot inject a Python callable, so over the
        # protocol these were always None and the tool could neither read
        # the model nor write to it — it answered "no inspector provided"
        # and did nothing. Build both from the engine the orchestrator has.
        from powerbi_orchestrator_mcp.orchestrator.engine_wiring import (
            build_calc_group_writer,
            build_measure_inspector,
        )

        if inspector is None:
            try:
                inspector = build_measure_inspector(target)
            except Exception as exc:  # noqa: BLE001
                return RefactorResult(
                    dry_run=True,
                    warnings=[f"no inspector available: {exc}"],
                ).model_dump(mode="json")
        if measure_writer is None:
            measure_writer = build_calc_group_writer()

    result = _refactor(
        target=target,
        min_candidates=min_candidates,
        reconcile_strategy=reconcile_strategy,
        preserve_originals=preserve_originals,
        auto_apply=auto_apply,
        inspector=inspector,
        measure_writer=measure_writer,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("create_semantic_model_from_schema"))
@requires_scope("create_semantic_model_from_schema")
@audited("create_semantic_model_from_schema")
async def create_semantic_model_from_schema(
    spec_yaml: str | None = None,
    spec_json: Any = None,
    output_pbip_path: str = "",
    dry_run: bool = True,
) -> dict[str, Any]:
    """Generate a TMDL semantic model and PBIP project from a declarative schema spec.

    Use this tool when the user asks to:
    - Create, scaffold, or generate a new Power BI semantic model from scratch.
    - Define tables, columns, data types, relationships, and hierarchies declaratively.

    Args:
        spec_yaml: YAML specification of tables, columns, types, and relationships.
        spec_json: JSON specification (either as a string or a structured object/dict).
        output_pbip_path: Target directory to write the generated .pbip project.
        dry_run: If True, validate specification without writing files to disk.

    Returns:
        Dict with tables created, relationships created, hierarchies created, and validation status.
    """
    spec_json_payload = (
        json.dumps(spec_json)
        if spec_json is not None and isinstance(spec_json, (dict, list))
        else spec_json
    )
    result = await _create_model_async(
        spec_yaml=spec_yaml,
        spec_json=spec_json_payload,
        output_pbip_path=output_pbip_path,
        dry_run=dry_run,
    )
    return result.model_dump(mode="json")


@mcp.tool(annotations=tool_annotations("setup_rls_and_roles"))
@requires_scope("setup_rls_and_roles")
@audited("setup_rls_and_roles")
async def setup_rls_and_roles(
    target: str,
    spec_yaml: str | None = None,
    spec_json: Any = None,
    dry_run: bool = True,
    rollback_on_test_failure: bool = True,
    workspace_id: str | None = None,
    dataset_id: str | None = None,
    auth_mode: str | None = None,
    tenant_id: str | None = None,
    client_id: str | None = None,
    fabric_client: Any = None,
) -> dict[str, Any]:
    """Configure Row-Level Security (RLS) roles and validation rules in a TMDL model.

    Use this tool when the user asks to:
    - Set up, add, or configure RLS roles and DAX table filter expressions.
    - Test and validate security rules against sample queries (optional live dataset).

    Args:
        target: Target PBIP directory or TMDL path.
        spec_yaml: YAML specification of security roles, members, and DAX filters.
        spec_json: JSON specification (either as a string or a structured object/dict).
        dry_run: If True, validate role specification without writing to disk.
        rollback_on_test_failure: Whether to revert modifications if test queries fail.
        workspace_id: Optional Power BI workspace ID for live RLS EffectiveIdentity checks.
        dataset_id: Optional Power BI dataset ID for live RLS checks.
        auth_mode: Optional auth mode ("interactive", "service_principal", "managed_identity").
        tenant_id: Optional Azure AD tenant ID.
        client_id: Optional Azure AD client ID.
        fabric_client: Optional injected FabricClient (for testing).

    Returns:
        Dict with roles created, test query outcomes, and rollback status if applicable.
    """
    spec_json_payload = (
        json.dumps(spec_json)
        if spec_json is not None and isinstance(spec_json, (dict, list))
        else spec_json
    )
    client: Any = None
    close_client = False
    test_engine: Any = None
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
        bridge = AsyncFabricBridge(client)

        async def _live_rls_test(*, role_name: str, dax: str) -> Any:
            return await bridge.execute_rls_test_query(
                workspace_id=workspace_id,
                dataset_id=dataset_id,
                role_user=role_name,
                dax=dax,
            )

        test_engine = _live_rls_test

    try:
        result = await _setup_rls_async(
            target=target,
            spec_yaml=spec_yaml,
            spec_json=spec_json_payload,
            dry_run=dry_run,
            rollback_on_test_failure=rollback_on_test_failure,
            test_engine=test_engine,
        )
    finally:
        if close_client and client is not None and hasattr(client, "aclose"):
            await client.aclose()
    return result.model_dump(mode="json")


__all__ = [
    "audit_model_and_report",
    "diff_models",
    "pre_deploy_check",
    "generate_data_dictionary",
    "apply_theme_and_accessibility_rules",
    "add_measure_with_validation",
    "simplify_dax_measure",
    "abstract_measures",
    "abbreviate_names",
    "refactor_to_calculation_groups",
    "create_semantic_model_from_schema",
    "setup_rls_and_roles",
]
