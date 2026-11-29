# Tool: `apply_theme_and_accessibility_rules`

> Apply a colorblind-safe theme palette, backfill missing visual alt text, and re-audit WCAG 2.1 compliance on a PBIP report.

**Status:** Implemented (MVP)
**Layer:** 5 (Viz/UX) + 4 (Validation)
**Scope / Audit:** `Tools.Write` · `@audited("apply_theme_and_accessibility_rules")`
**Annotations:** `read_only_hint=False`, `destructive_hint=False`, `idempotent_hint=True`

---

## 1. Inputs

| Name | Type | Required | Default | Notes |
|------|------|----------|---------|-------|
| `pbip_path` | string | ✅ | — | Path to `.pbip` directory (validated within `PBI_WORKSPACE_ROOT`) |
| `palette` | string | ❌ | `"okabe_ito"` | Colorblind-safe palette (`"okabe_ito"`, `"colorbrewer"`) |
| `auto_backfill_alt_text` | bool | ❌ | `true` | Backfill descriptive alt text on visuals missing it |
| `alt_text_template` | string | ❌ | `"{visual_type} visualizing measure {first_measure}"` | Format template for generated alt text |

---

## 2. Outputs

Returns JSON dict with `theme_written`, `alt_texts_added`, `wcag_score_before`, `wcag_score_after`, `files_changed`, and `warnings`.

---

## 3. Cross-references

- [`../04-viz-ux.md`](../04-viz-ux.md) §3 — Theme generation and WCAG rules
- [`../03-validation.md`](../03-validation.md) — WCAG auditor
