# Tool: `diff_models`

> Compare two semantic models (PBIP directories) and classify structural changes as breaking or non-breaking.

**Status:** Implemented (MVP)
**Layer:** 4 (Validation)
**Scope / Audit:** `Tools.Read`
**Annotations:** `read_only_hint=True`, `destructive_hint=False`, `idempotent_hint=True`, `open_world_hint=False`

---

## 1. Inputs

| Name | Type | Required | Default | Notes |
|------|------|----------|---------|-------|
| `before` | string | ✅ | — | Baseline PBIP directory (bounded by `PBI_WORKSPACE_ROOT`) |
| `after` | string | ✅ | — | Target PBIP directory (bounded by `PBI_WORKSPACE_ROOT`) |

---

## 2. Outputs

Returns JSON dict with added, removed, and modified tables, columns, measures, and relationships, plus breaking-change classification.

---

## 3. Cross-references

- [`../03-validation.md`](../03-validation.md) §2.4 — `ModelDiffer` Pydantic models and breaking-change rules
