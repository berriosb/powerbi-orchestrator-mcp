# Tool: `optimize_report_performance`

> Analyze PBIR report pages for visual performance bottlenecks (high visual density, custom visuals, pie/donut overuse, conditional formatting overhead).

**Status:** Implemented (v1.2 / Sprint 10)
**Layer:** 5 (Viz/UX) + 4 (Validation)
**Scope / Audit:** `Tools.Read`
**Annotations:** `read_only_hint=True`, `destructive_hint=False`, `idempotent_hint=True`, `open_world_hint=False`

---

## 1. Inputs

| Name | Type | Required | Default | Notes |
|------|------|----------|---------|-------|
| `pbip_path` | string | ✅ | — | Path to `.pbip` directory (bounded by `PBI_WORKSPACE_ROOT`) |
| `target_load_ms` | int | ❌ | `5000` | Target maximum page load budget in milliseconds |

---

## 2. Outputs

Returns JSON dict with `performance_score` (0–100), estimated load milliseconds, per-page hotspot breakdown, and prioritized optimization recommendations.

---

## 3. Cross-references

- [`../04-viz-ux.md`](../04-viz-ux.md) — Report UX and performance heuristics
- [`./audit-report-ux-and-storytelling.md`](./audit-report-ux-and-storytelling.md) — Complementary qualitative UX audit
