# Tool: `run_refresh`

> Trigger, monitor, and optionally wait for a Power BI / Fabric semantic model refresh with automatic failure diagnostics (`RefreshDoctor`).

**Status:** Implemented (MVP)
**Layer:** 3 (Cloud / Fabric)
**Scope / Audit:** `Tools.Write` · `@audited("run_refresh", target_arg="dataset_id")`
**Annotations:** `read_only_hint=False`, `destructive_hint=False`, `idempotent_hint=False`, `open_world_hint=True`

---

## 1. Inputs

| Name | Type | Required | Default | Notes |
|------|------|----------|---------|-------|
| `workspace_id` | string | ✅ | — | Fabric / Power BI workspace UUID |
| `dataset_id` | string | ✅ | — | Dataset / semantic model UUID |
| `refresh_type` | string | ❌ | `"full"` | `"full"`, `"automatic"`, `"data_only"`, `"calculate"`, or `"clearValues"` |
| `wait` | bool | ❌ | `true` | Poll until completion or timeout |
| `timeout_s` | int | ❌ | `1800` | Maximum wait timeout in seconds |
| `auth_mode` | string \| None | ❌ | `None` | `"interactive"` or `"service_principal"` (defaults to `PBI_AUTH_MODE`) |
| `tenant_id` | string \| None | ❌ | `None` | Azure AD tenant ID |
| `client_id` | string \| None | ❌ | `None` | Azure AD client ID |
| `dry_run` | bool | ❌ | `true` | Safe-by-default: returns `status="DryRun"` without triggering refresh |

---

## 2. Outputs

Returns JSON dict with `status`, `refresh_id`, duration, error classification, and remediation hints.

---

## 3. Cross-references

- [`../02-cloud-fabric.md`](../02-cloud-fabric.md) §3 — Refresh orchestration and polling
