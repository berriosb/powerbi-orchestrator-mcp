# Tool: `run_dax_regression`

> Execute golden DAX queries against a live Fabric / Power BI Service dataset and verify numerical results stay within tolerance.

**Status:** Implemented (MVP)
**Layer:** 4 (Validation) + 3 (Cloud)
**Scope / Audit:** `Tools.Write` · `@audited("run_dax_regression")`
**Annotations:** `read_only_hint=False`, `destructive_hint=False`, `idempotent_hint=True`, `open_world_hint=True`

---

## 1. Inputs

| Name | Type | Required | Default | Notes |
|------|------|----------|---------|-------|
| `baseline_path` | string | ✅ | — | Path to golden baseline JSON inside `PBI_WORKSPACE_ROOT` |
| `queries_json` | list \| string | ❌ | `"[]"` | Optional list or JSON string of DAX queries |
| `tolerance_pct` | float | ❌ | `0.1` | Maximum allowed relative numeric deviation (%) |
| `workspace_id` | string \| None | ❌ | `None` | Fabric workspace UUID |
| `dataset_id` | string \| None | ❌ | `None` | Dataset / semantic model UUID |
| `auth_mode` | string \| None | ❌ | `None` | `"interactive"` or `"service_principal"` |
| `tenant_id` | string \| None | ❌ | `None` | Azure AD tenant ID |
| `client_id` | string \| None | ❌ | `None` | Azure AD client ID |

---

## 2. Outputs

Returns JSON dict with `executed`, `passed`, per-query diffs, and variance details. Fails loudly when the baseline file is missing, and returns `executed=False` when no target dataset is supplied.

---

## 3. Cross-references

- [`../03-validation.md`](../03-validation.md) §5 — DAX regression runner schema
