# Feature Specs — powerbi-orchestrator-mcp

> Specs modulares por capa y por tool. Cada spec es un entregable implementable.
>
> **Última actualización:** 2026-11-28 (38 tools, MCP Python SDK v2)

> Las casillas de esta lista indican que existe la spec y su estado de
> implementación en el servidor `MCPServer` (SDK v2). Para estado detallado consultar
> [`docs/status-vs-specs.md`](../docs/status-vs-specs.md).

---

## Cómo leer este repo de specs

- **[`SPEC.md`](../SPEC.md)** — visión + arquitectura 6 capas + stack + catálogo base.
- **[`docs/architecture.md`](../docs/architecture.md)** — arquitectura detallada con diagramas.
- **Specs por capa (`0X-*.md`)** — cómo se implementa cada capa del servidor.
- **Specs por tool (`tools/*.md`)** — herramientas individuales de alto nivel (cobertura 1-a-1 para cada módulo en `src/powerbi_orchestrator_mcp/tools/`).
- **Specs por workflow (`workflows/*.md`)** — flujos end-to-end compuestos.
- **Specs de release / CI / QA (`release/`, `ci/`, `qa/`)** — proceso de publicación, política de PyPI, estrategia de tests E2E.
- **[`docs/MVP-STATUS.md`](../docs/MVP-STATUS.md)** — qué está implementado vs qué es spec.
- **[`docs/IMPLEMENTATION-PLAN-v1.0.md`](../docs/IMPLEMENTATION-PLAN-v1.0.md)** — roadmap histórico.

---

## Specs por capa

- [x] `01-orchestrator.md` — Capa 6: planner, connect_target, apply_plan, rollback engine, **identifiers (§2.7)**, **crash recovery (§2.8)**, **elicitation outcomes + flags globales (§2.9)**, **audit key rotation (§2.10)**, **plan YAML versioning (§5.1)**.
- [x] `02-cloud-fabric.md` — Capa 3: REST Fabric, auth, deploy, refresh, RLS, git integration, **cloud audit log (§5)**, **concurrency limits + rate limiting (§6)**.
- [x] `03-validation.md` — Capa 4: BPA, DAX linter, regression runner, accessibility, pre-deploy gate.
- [x] `04-viz-ux.md` — Capa 5: visual registry, suggester, layout, theme, storytelling.
- [x] `05-engines-adapters.md` — Cómo se delega a `powerbi-modeling-mcp`, `superbi-mcp`, `te`, **matriz `connect_target` (§11)**.
- [x] [`architecture/07-http-transport.md`](./architecture/07-http-transport.md) — **Capa 0 (transport)**: Streamable HTTP + Entra ID OAuth, scopes, audience validation, threat model, migration strategy (stdio default, HTTP opt-in vía `--transport http`).

## Specs cross-cutting

- [x] `06-engine-error-contracts.md` — Jerarquía de errores, timeouts y exit codes canónicos para todos los subprocess engines.
- [x] [`../tests/fixtures/README.md`](../tests/fixtures/README.md) — Especificación del fixture PBIP load-bearing usado por los tests e2e.
- [x] [`release/supersede-policy.md`](./release/supersede-policy.md) — Política de supersede / yank en PyPI.
- [x] [`ci/publish-workflow.md`](./ci/publish-workflow.md) — Diseño del workflow `publish.yml` de GitHub Actions (PyPI OIDC / fallback token + GHCR).
- [x] [`qa/e2e-testing-strategy.md`](./qa/e2e-testing-strategy.md) — Estrategia para tests con engines reales (`te` + Docker E2E).

## Specs por tool (MVP ambicioso)

- [x] `tools/safe-rename.md` — Tool estrella: rename cross-engine (model + DAX + M + report bindings) con rollback.
- [x] `tools/audit-model-and-report.md` — Auditoría integral: BPA + WCAG + lint + star-schema + naming.
- [x] `tools/deploy-to-workspace.md` — Publish PBIP a Fabric workspace con refresh + RLS + labels.
- [x] `tools/generate-data-dictionary.md` — Data dictionary Markdown/HTML con diagrama Mermaid + coverage score.
- [x] `tools/run-refresh.md` — Refresh de datasets/semantic models con polling y `RefreshDoctor`.
- [x] `tools/run-dax-regression.md` — Regresión DAX contra baseline golden con tolerancia numérica.
- [x] `tools/diff-models.md` — Comparación estructural y detección de cambios breaking entre PBIPs.
- [x] `tools/pre-deploy-check.md` — Quality gate fail-closed (`strict`, `standard`, `lenient`).
- [x] `tools/apply-theme-and-accessibility-rules.md` — Paletas colorblind-safe, backfill de alt text y re-auditoría WCAG.

### Tools de refactoring del modelo (v1.21)

- [x] `tools/simplify-dax-measure.md` — Reescribe una expresión DAX en su forma equivalente y corta.
- [x] `tools/abstract-measures.md` — Encuentra lógica duplicada entre medidas.
- [x] `tools/abbreviate-names.md` — Propone nombres más cortos para medidas y columnas largas.

### Tools MVP de orquestación en `01-orchestrator.md`

- [x] `connect_target` → [`01-orchestrator.md` §3.1](./01-orchestrator.md)
- [x] `plan_change` → [`01-orchestrator.md` §3.2](./01-orchestrator.md)
- [x] `apply_plan` → [`01-orchestrator.md` §3.3](./01-orchestrator.md)

## Specs por workflow

- [x] `workflows/01-from-csv-to-published-report.md` — De cero a reporte publicado con RLS en un prompt.
- [x] `workflows/02-refactor-to-calc-groups.md` — Refactor medidas → calc group con reconciliación de totales.

## Specs por tool (v1.1, v2, v3, extensiones y KPIs/entrega)

### v1.1
- [x] [`tools/add-measure-with-validation.md`](./tools/add-measure-with-validation.md)
- [x] [`tools/create-report-from-dataset.md`](./tools/create-report-from-dataset.md)
- [x] [`tools/edit-report-visual.md`](./tools/edit-report-visual.md)

### v2
- [x] [`tools/refactor-to-calculation-groups.md`](./tools/refactor-to-calculation-groups.md)
- [x] [`tools/promote-in-pipeline.md`](./tools/promote-in-pipeline.md)
- [x] [`tools/design-report-page-from-requirements.md`](./tools/design-report-page-from-requirements.md)
- [x] [`tools/select-visuals-for-kpis.md`](./tools/select-visuals-for-kpis.md)
- [x] [`tools/optimize-report-performance.md`](./tools/optimize-report-performance.md)
- [x] [`tools/audit-report-ux-and-storytelling.md`](./tools/audit-report-ux-and-storytelling.md)
- [x] [`tools/setup-rls-and-roles.md`](./tools/setup-rls-and-roles.md)
- [x] [`tools/create-semantic-model-from-schema.md`](./tools/create-semantic-model-from-schema.md)
- [x] [`tools/screenshot-report-pages.md`](./tools/screenshot-report-pages.md)

### v3
- [x] [`tools/commit-workspace-to-git.md`](./tools/commit-workspace-to-git.md)
- [x] [`tools/sync-git-to-workspace.md`](./tools/sync-git-to-workspace.md)
- [x] [`tools/set-sensitivity-labels.md`](./tools/set-sensitivity-labels.md)

### Extensiones de Diagnóstico y Runtime
- [x] [`tools/powerbi-health.md`](./tools/powerbi-health.md) — diagnóstico del servidor MCP, estado de engines, plan store SQLite y readiness.
- [x] `execute_dax_query` — ejecución directa de DAX contra modelos semánticos en Fabric/Service con soporte para impersonación RLS.

### KPIs operacionales y entrega verificada (v1.24+)
- [x] [`tools/define-kpi-catalog.md`](./tools/define-kpi-catalog.md)
- [x] [`tools/ingest-source-table.md`](./tools/ingest-source-table.md)
- [x] [`tools/compute-process-kpis.md`](./tools/compute-process-kpis.md)
- [x] [`tools/export-kpi-report-bundle.md`](./tools/export-kpi-report-bundle.md)
- [x] [`tools/draft-report-summary.md`](./tools/draft-report-summary.md)
- [x] [`tools/send-report-email.md`](./tools/send-report-email.md)
- [x] [`tools/check-report-data-consistency.md`](./tools/check-report-data-consistency.md)

## Cambios v0.3 (audit 2026-09-24)

- ✅ Nuevo directorio `specs/release/` con `supersede-policy.md` — política de yank vs patch vs leave.
- ✅ Nuevo directorio `specs/ci/` con `publish-workflow.md` — diseño del workflow `publish.yml` con TestPyPI gate y environments protegidos.
- ✅ Nuevo directorio `specs/qa/` con `e2e-testing-strategy.md` — estrategia para tests con engines reales (`te`, `dscmd`, `pbip-validator`), binaries pinned por SHA256.
- ✅ Nuevo directorio `specs/architecture/` con `07-http-transport.md` — **Capa 0** del orquestador: Streamable HTTP transport + Entra ID OAuth.

## Cambios v0.2 (audit 2026-08-26)

- ✅ Conteos corregidos: 26 tools catálogo (era 28), 12 MVP (sin cambios), 14 no-MVP (10 v2 + 4 v3).
- ✅ `tools/generate-data-dictionary.md` creado (1 página con schema completo).
- ✅ Workflow 01 §9: tabla de 3 columnas (MVP / MVP+v1.1 / v2) para distinguir alcances.
- ✅ Links rotos a specs inexistentes eliminados (`audit-model-and-report.md`, `04-viz-ux.md`).
- ✅ MVP-STATUS.md actualizado con issues abiertos, decisión de plan renegociado (5 semanas), y tabla de ubicación real de specs.
- ✅ Decisión arquitectónica adoptada: specs pueden vivir en `specs/tools/` (dedicado) o en spec por capa (inline).
- ✅ Plan renegociado a 5 semanas: Semana 5 v1.1 con `add_measure_with_validation`, `create_report_from_dataset`, `edit_report_visual`.
- ✅ `06-engine-error-contracts.md` creado (errores canónicos para subprocess engines).
- ✅ `01-orchestrator.md` §2.7 (Identifiers) y §2.8 (Crash recovery & plan state machine) añadidos.
- ✅ `05-engines-adapters.md` §10 (integración `pbip-validator`) y §11 (matriz `connect_target` por tipo de target) añadidos.
- ✅ SPEC.md §6.3: nota explícita que MVP done = MVP + v1.1 (opción C, decisión 2026-08-26).
- ✅ README.md: conteo de tools corregido (28 → 26).
- ✅ Tier B cerrado: `01-orchestrator.md` §2.9 (elicitation outcomes + `--readonly`/`--allow-prod`/`--allow-refresh` flags) y §2.10 (HMAC key rotation CLI manual).
- ✅ Tier B cerrado: `02-cloud-fabric.md` §5 (Cloud audit log con redacción obligatoria) y §6 (concurrency limits, token bucket, circuit breaker).
- ✅ Tier C cerrado: `01-orchestrator.md` §5.1 (Plan YAML schema versioning) y `tests/fixtures/README.md` (especificación del fixture PBIP con cobertura amplia: 10 anti-patterns DAX + RLS 3 roles + 4 visuales + WCAG baseline + 1 error DAX intencional).
- ✅ Fase 4 cerrada: 9 outlines v2/v3 (8 v2 + 1 v3) en `specs/tools/`. Formato uniforme de 1 página.

## Cambios v0.1 (sync 2026-08-21)

- ✅ Creada la estructura modular de specs (5 capas + 3 tools + 2 workflows = 10 specs).
- ✅ Decisión arquitectónica: **delegar** capas 1-2 a engines existentes, **implementar propio** capas 3-6.
- ✅ MVP ambicioso: 12 tools, 4 semanas de un dev senior.
- ✅ Stack: Python 3.11 + `mcp[cli]` + `azure-identity` + `httpx`.
