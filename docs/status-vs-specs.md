# Status vs Specs — Release v1.25.1+

> Snapshot of what the codebase delivers vs what the specs require.
> Supersedes the post-Sprint 12 / post-Sprint 14 / v1.23.0 gap analyses.

**TL;DR:** v1.25.1+ delivers **38 MCP tools DONE** (11 MVP `@mcp.tool()` + `safe_rename` template + 3 v1.1 + 9 v2 + 3 v3 + 5 extensions + 7 operational KPI & verified delivery tools), **3 MCP workflow prompts**, **1 live readiness resource**, **MCP Python SDK v2 (`MCPServer`)** with explicit `ToolAnnotations`, **9/9 acceptance criteria PASS**, and enterprise hardening ready for production.

---

## 1. SPEC §6.1 — 12 MVP tools

| # | Tool | Status |
|---|------|--------|
| 1 | `connect_target` | ✅ DONE |
| 2 | `plan_change` | ✅ DONE |
| 3 | `apply_plan` | ✅ DONE |
| 4 | `safe_rename` (via plan_change template) | ✅ DONE |
| 5 | `audit_model_and_report` | ✅ DONE |
| 6 | `deploy_to_workspace` | ✅ DONE |
| 7 | `run_refresh` | ✅ DONE |
| 8 | `run_dax_regression` | ✅ DONE |
| 9 | `diff_models` | ✅ DONE |
| 10 | `pre_deploy_check` | ✅ DONE |
| 11 | `generate_data_dictionary` | ✅ DONE |
| 12 | `apply_theme_and_accessibility_rules` | ✅ DONE |

**12/12 DONE.**

## 2. SPEC §6.3 — 3 v1.1 tools

| # | Tool | Status |
|---|------|--------|
| 1 | `add_measure_with_validation` | ✅ DONE |
| 2 | `create_report_from_dataset` | ✅ DONE |
| 3 | `edit_report_visual` | ✅ DONE |

**3/3 DONE. Total: 15/15 tools.**

## 3. SPEC §6.2 — 9 v2 tools

| # | Tool | Status |
|---|------|--------|
| 1 | `refactor_to_calculation_groups` | ✅ DONE (Sprint 9) |
| 2 | `select_visuals_for_kpis` | ✅ DONE (Sprint 9) |
| 3 | `design_report_page_from_requirements` | ✅ DONE (Sprint 9) |
| 4 | `optimize_report_performance` | ✅ DONE (Sprint 10 slice 1) |
| 5 | `audit_report_ux_and_storytelling` | ✅ DONE (Sprint 10 slice 2) |
| 6 | `screenshot_report_pages` | ✅ DONE (Sprint 10 slice 2 — SVG/PNG mode) |
| 7 | `create_semantic_model_from_schema` | ✅ DONE (Sprint 11 + M partitions in v1.25.0) |
| 8 | `setup_rls_and_roles` | ✅ DONE (Sprint 11) |
| 9 | `promote_in_pipeline` | ✅ DONE (Sprint 11) |

**9/9 v2 DONE (Sprints 9 + 10 + 11). Milestone v2 complete.**

## 4. SPEC §6.2 — 3 v3 tools + 7 Operational KPI & Delivery tools (v1.24+)

| # | Tool | Status |
|---|------|--------|
| 1 | `commit_workspace_to_git` | ✅ DONE (Sprint 12) |
| 2 | `sync_git_to_workspace` | ✅ DONE (Sprint 12 — manual conflict mode) |
| 3 | `set_sensitivity_labels` | ✅ DONE (Sprint 12 — ADMIN scope gated) |
| 4 | `define_kpi_catalog` | ✅ DONE (v1.24.0) |
| 5 | `ingest_source_table` | ✅ DONE (v1.24.0) |
| 6 | `compute_process_kpis` | ✅ DONE (v1.24.0) |
| 7 | `export_kpi_report_bundle` | ✅ DONE (v1.24.0) |
| 8 | `draft_report_summary` | ✅ DONE (v1.24.0) |
| 9 | `send_report_email` | ✅ DONE (v1.24.0, hardened TLS/Graph in v1.25.1) |
| 10 | `check_report_data_consistency` | ✅ DONE (v1.24.0) |

## 5. Coverage by layer (Release v1.25.1+)

```
                    Total   Done    Status
─────────────────────────────────────────────────────
MVP tools (§6.1):    11      11      ✅ 100% (+ safe_rename template)
v1.1 tools (§6.3):   3       3       ✅ 100%
v2 tools (§6.2):     9       9       ✅ 100% (Sprints 9-11)
v3 tools (§6.2):     3       3       ✅ 100% (Sprint 12)
Extensions:          5       5       ✅ 100% (powerbi_health, execute_dax_query, simplify_dax_measure, abbreviate_names, abstract_measures)
KPI & Delivery:      7       7       ✅ 100% (v1.24.0 + v1.25.0 headless CLI)
─────────────────────────────────────────────────────
Tool coverage:       38      38      (100% exposed in MCPServer v2 with ToolAnnotations)
```

```
Capa 0 (Transport):  100%   (MCP SDK v2 Streamable HTTP + Entra ID OAuth + /healthz & /readyz)
Capa 1 (Modeling):   100%   (powerbi-modeling-mcp 1.0.1, TE adapter, TMDL + M partitions)
Capa 2 (Report):     100%   (report_python PBIR parser/writer)
Capa 3 (Cloud):      100%   (REST Fabric + LRO polling, Git sync, Purview labels, DAX queries, shared resilience)
Capa 4 (Validación): 100%   (BPA, DAX linter, regression runner, WCAG, numeric summary verifier)
Capa 5 (Viz/UX):     100%   (visual registry, suggester, layout, storytelling, Excel/PDF bundles)
Capa 6 (Orquestación): 100% (modular server_modules/, planner, rollback engine, HMAC audit log, ISO 7.5 handoff)
```

## 6. Acceptance criteria SPEC §6.5 (9/9 ✅)

| # | Criterion | Status |
|---|-----------|--------|
| 1 | `pip install` cross-platform | ✅ |
| 2 | Config JSON en 3 clientes MCP | ✅ |
| 3 | Sub-flujo MVP workflow 01 end-to-end | ✅ |
| 4 | `safe_rename` propagation + rollback | ✅ |
| 5 | `audit_model_and_report` reproducible score | ✅ |
| 6 | `deploy_to_workspace` mock + real paths | ✅ |
| 7 | Audit log SQLite + HMAC chain | ✅ |
| 8 | Test coverage >80% in layers 4 + 6 | ✅ |
| 9 | `mypy --strict` + `ruff check` clean | ✅ |

## 7. Quality metrics (Release v1.25.1+)

| Metric | Value |
|--------|-------|
| Test count | 1713+ passed |
| Coverage | ~89% |
| mypy --strict | clean |
| ruff | clean |
| MCP tools registered | 38 tools + 3 prompts + 1 resource expuestos en `MCPServer` (SDK v2) |
| Specs cross-cutting | 4 (transport, publish, e2e, supersede) + 100% tool specs sincronizados |
| Hardening backlog | 0 items pendientes ✅ |

## 8. Estado de ítems diferidos y notas de diseño

1. **`te` adapter** (modeling fallback) — ✅ IMPLEMENTADO en Sprint 14 (`te_adapter.py`, con version probing real).
2. **`pbip-validator` adapter** — Reemplazado por validador PBIR nativo (`validate_pbir` en `report_python.py`) debido a que Microsoft no ha publicado paquete oficial.
3. **Tests de integración con binarios reales** — `tests/e2e/` y `.github/workflows/e2e-nightly.yml` activos diariamente (con Tabular Editor 2.29.0 verificado por SHA256 y Docker image E2E).
4. **Transporte remoto / HTTP** — ✅ IMPLEMENTADO en v1.10.0, actualizado a MCP SDK v2 (`2026-07-28` + legacy 2025), `/healthz` & `/readyz`, JWKS no bloqueante y orígenes HTTP/HTTPS.
5. **Renderizado de imágenes** — ✅ `screenshot_report_pages` implementa SVG placeholder y PNG nativo (stdlib con compresión `zlib`). Desktop Bridge con captura interactiva reservado para roadmap futuro.
6. **Dataflows Gen2** — ✅ Soportado en sincronización Git.
7. **`execute_dax_query`** — ✅ IMPLEMENTADO en v1.11.0 vía REST API de Power BI Service / Fabric con soporte para impersonación RLS.

## 9. Resumen de releases

| Release | Hitos principales |
|---------|-------------------|
| v1.0.0  | MVP (12 tools) |
| v1.1.0  | Tools v1.1 (add_measure, create_report, edit_visual) |
| v1.2.0 - v1.4.0 | Tools v2 (calc groups, layout, UX audit, RLS, pipeline promote) |
| v1.5.0  | Tools v3 (git sync, commit, sensitivity labels) |
| v1.6.0  | Hardening: 3-way merge, Dataflows Gen2, pure-stdlib PNG |
| v1.7.0  | TE adapter + Story variance regression analysis |
| v1.8.0  | Fabric REST endpoints extendidos |
| v1.9.0  | Health tool, Plan store SQLite persistente, Dockerfile, onboarding |
| v1.10.0 | HTTP transport opt-in, Entra ID JWT auth, CI publish workflow, E2E scaffold |
| v1.11.0 | Enterprise hardening (TMDL multipart), `execute_dax_query`, contextvars isolation |
| v1.12.0 - v1.14.2 | DAX optimizer tools (`simplify_dax_measure`, `abbreviate_names`, `abstract_measures`), MCP server instructions |
| v1.15.0 - v1.23.1 | Security & boundary hardening: per-tool scopes, workspace read/write containment, HMAC chain anchor, fail-closed audit, readiness checks, read-only mode, orphan reconciliation |
| v1.24.0 | 7 tools de KPIs operacionales y entrega verificada (Excel/PDF/Graph/SMTP), compliance preset, AsyncFabricBridge |
| v1.25.0 - v1.25.1 | Headless `run-report` CLI, ISO 7.5 handoff, M partitions, atomic WAL backup, `/healthz` & `/readyz`, shared Fabric resilience, MCP SDK v2 + modular `server_modules/` + `ToolAnnotations` |

---

## 10. Cómo verificar la instalación

```bash
pip install -e .
python scripts/verify_mcp_server.py
```

Expected: 38 tools/list expuestas, JSON-RPC stdio handshake correcto, exit code 0.
