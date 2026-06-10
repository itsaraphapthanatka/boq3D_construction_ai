---
type: adr
status: Accepted
summary: "Rate-card lines may carry a built-up labor/material/equipment breakdown (rate = L + M + E) alongside the existing flat rate; v1 is rate-card-only, the BOQ still snapshots the total."
updated: 2026-06-08
tags: [adr, cost-estimation, pricing, rate-card, built-up-rates, milestone-2]
---

# ADR-017 — Built-Up Rates (Labor / Material / Equipment)

## Decision
Extend the rate library so a `rate_card_item` is **either**:
- a **flat** rate — a single total, exactly as before; **or**
- a **built-up** rate — a **labor / material / equipment** breakdown, where the stored
  `rate = labor + material + equipment`.

Scope of **v1 (rate-card only)**:
- Three new columns on `rate_card_item`: `labor`, `material`, `equipment` (`numeric(18,4)`, not-null,
  `server_default 0`) — migration `0005`.
- The application layer's `RateLineDraft.total` returns `labor+material+equipment` when any component
  is > 0, otherwise the flat `rate`; `upsert`/`update` persist both the total and the components.
- API: `RateCardItems` / item `PATCH` accept optional `labor`/`material`/`equipment`; responses expose
  them. Supplying components recomputes the total server-side.
- Frontend: the Rate Library add-line form offers **Rate (flat)** *or* **Labor / Material / Equipment**
  inputs and shows the **L · M · E** split per line.

**Done in Milestone 3.1** (migration `0006`): the L/M/E split is snapshotted onto `boq_item` on apply
and rolled up to BOQ-level `labor_total`/`material_total`/`equipment_total` (+ `unallocated_total` for
flat-priced lines). [[ADR-015-Cost-Estimation-Model]] markup math is unchanged — the split simply
partitions the existing direct cost. This is the data the Cost Control budget baseline copies.

## Context
Estimators build a unit rate from its cost components (crew labor, materials, plant/equipment) rather
than guessing a single number; the breakdown is also the basis for **cost-control variance** (actual
labor vs estimated labor, etc.) in the next milestone. [[ADR-015-Cost-Estimation-Model]] deferred this
to keep M2 small; with M2 shipped and a real BOQ priced, adding the breakdown is the natural next step
and a prerequisite for [[Cost Estimation]] → Cost Control.

## Alternatives
- **Keep flat-only** — simplest, but forces estimators to pre-compute totals off-platform and blocks
  component-level variance analysis; rejected.
- **Separate `rate_component` child table** — fully normalized (N components per line), but YAGNI for a
  fixed L/M/E triple; three columns are simpler to query, snapshot, and roll up. Revisit only if
  arbitrary cost categories are ever needed.
- **Snapshot L/M/E onto the BOQ now** — larger `boq_item` change + totals rework; folded into
  Milestone 3 where the rollup is actually consumed.

## Consequences
- (+) Backward compatible — existing flat rates keep working; components default `0` and render as "—".
- (+) Components sum to the total in one place (`RateLineDraft.total`), so the BOQ pricing path is
  unchanged and the L/M/E seam is ready for Cost Control.
- (+) Additive, reversible migration (`0005` up/down verified on SQLite + PostgreSQL).
- (−) The breakdown is captured but not yet *used* downstream until M3 — a deliberate staging.
- (−) Two ways to enter a rate (flat vs built-up); mitigated by a single "total = sum" rule and UI hint.

## Status
Accepted (2026-06-08). Implemented + verified end-to-end: backend ruff/mypy clean, **51 tests** (incl.
`test_built_up_rate_sums_components`), migration `0005` up/down on SQLite + PostgreSQL; frontend
`tsc`/Vitest/`vite build` clean; deployed via Docker (migration auto-applied on api start) and
browser-verified — a built-up line `L40 / M65 / E15` produced `rate = 120` with the `40 · 65 · 15`
split shown.

**M3.1 follow-through (2026-06-08):** the deferred BOQ snapshot + rollup is now implemented — migration
`0006` (`boq_item.labor_rate`/`material_rate`/`equipment_rate`, nullable) and `BoqTotals` L/M/E +
`unallocated`. Verified: ruff/mypy clean, **52 tests** (incl. `test_apply_built_up_rate_rolls_up_lme`),
`0006` up/down on SQLite + PostgreSQL; deployed; a deployed-API smoke test on a 20-line BOQ partitioned
`direct 657,526.92` into L 104,777.93 / M 209,555.86 / E 314,333.79 / unallocated 28,859.34, and the
BOQ pricing panel rendered the split.

## Related Pages
- [[ADR-015-Cost-Estimation-Model]] · [[ADR-013-BOQ-Document-Model]] · [[Cost Estimation]] · [[BOQ]] · [[Database Schema]] · [[API Specification]]
