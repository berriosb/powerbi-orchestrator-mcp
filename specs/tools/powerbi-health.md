# Tool: `powerbi_health`

> Report orchestrator version, uptime, external engine availability, SQLite store health, and deployment security readiness.

**Status:** Implemented (v1.9 / Sprint 16, expanded in v1.23+)
**Layer:** 6 (Orchestration / Diagnostics)
**Scope / Audit:** `Tools.Read`
**Annotations:** `read_only_hint=True`, `destructive_hint=False`, `idempotent_hint=True`, `open_world_hint=False`

---

## 1. Inputs

| Name | Type | Required | Default | Notes |
|------|------|----------|---------|-------|
| `include_engine_details` | bool | ❌ | `true` | Include full engine probe results and installation guidance |

---

## 2. Outputs

Returns JSON dict with `status`, `server_version`, `uptime_seconds`, `checks` (readiness findings including read boundary, workspace root, transport mode, fail-closed audit, audit secret, readonly mode, orchestrator home writability, BPA rules), engine availability matrix, and store counts.

---

## 3. Cross-references

- [`../01-orchestrator.md`](../01-orchestrator.md) — Orchestrator lifecycle and stores
- [`../../SECURITY.md`](../../SECURITY.md) — Deployment self-reporting guarantees
