# Tool: `pre_deploy_check`

> Evaluate audit findings against a fail-closed quality gate profile (`strict`, `standard`, or `lenient`).

**Status:** Implemented (MVP, hardened to fail-closed)
**Layer:** 4 (Validation)
**Scope / Audit:** `Tools.Read`
**Annotations:** `read_only_hint=True`, `destructive_hint=False`, `idempotent_hint=True`, `open_world_hint=False`

---

## 1. Inputs

| Name | Type | Required | Default | Notes |
|------|------|----------|---------|-------|
| `findings_json` | list \| string | ❌ | `"[]"` | Audit findings payload (accepts native JSON list or serialized string) |
| `profile` | string | ❌ | `"standard"` | Gate profile: `"strict"`, `"standard"`, or `"lenient"` |

---

## 2. Outputs

Returns JSON dict with `passed`, `profile_name`, `error_count`, `warning_count`, `info_count`, `failed_checks`, `evaluated`, and `unknown_severities`. Unknown severities and malformed/empty-unverified inputs fail closed.

---

## 3. Cross-references

- [`../03-validation.md`](../03-validation.md) §4 — Pre-deploy gate specification and profiles
- [`./deploy-to-workspace.md`](./deploy-to-workspace.md) — Downstream consumer of gate decisions
