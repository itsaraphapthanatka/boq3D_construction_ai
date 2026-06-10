---
type: adr
status: Accepted
summary: "Issuing material from stock to a project consumes inventory at its moving-average cost and books a `material` Cost Control actual for that value — closing the loop purchase → stock → consume → cost (the reverse of the goods-receipt auto stock-in). Reuses the stock-move ledger + cost-entry; no new table. Over-issue is blocked."
updated: 2026-06-10
tags: [adr, erp, inventory, cost-control, milestone-5, material-issue]
---

# ADR-026 — Material Issue → Cost

## Decision
Add a **material-issue** flow: issuing stock to a [[Cost Control]] budget line **draws inventory down
and books an actual cost** for the consumed value. The value is the item's **moving-average unit
cost** at issue time (per [[ADR-020-Inventory-Model]]); it posts a `material` `cost_entry` against the
chosen budget line. This is the reverse of the goods-receipt auto stock-in ([[ADR-019-Procurement-Model]]),
closing the loop **purchase → stock → consume → cost**.

- **Endpoint:** `POST /cost-controls/{id}/material-issues` (`commercial_lead`/`admin`), body
  `{ cost_control_line_id, item_id, warehouse_id, quantity, occurred_on?, note? }` → records a
  `StockMoveKind.issue` move + a `cost_entry` (category `material`, amount = `quantity × avg_cost`),
  atomically in one transaction.
- **Control:** over-issue is refused (`InsufficientStock`) — on-hand at the warehouse must cover the
  quantity (no driving stock negative).
- **No new table:** the flow is just an `issue` stock move + a `cost_entry`, both existing aggregates;
  the cost is derived from the replayed ledger (consistent with the derive-from-ledger design).
- **UI:** an "issue from stock" sub-form on the Cost Control **Actuals** card (the actual lands here).
- **Cost basis:** the booked cost is the **gross consumed value** (`qty × moving-avg`); issues do not
  change the moving average (only inbound moves re-weight it).

## Context
M5.3 brought material *into* stock (goods receipt → `receipt` move). The reverse — consuming material
*out* of stock onto a project, which is a real cost — was missing: stock `issue` moves existed but
posted nothing to Cost Control, so the **inventory ↔ cost loop was open**. Material consumption is one
of the most basic construction-ERP cost flows, so wiring issue → cost is the natural next M5 step and
directly connects two existing contexts ([[Inventory]] ↔ [[Cost Control]]).

## Alternatives
- **A separate `material_issue` table/aggregate** — rejected; an issue is fully represented by a stock
  move + a cost entry, so a third record would just duplicate state and need reconciliation.
- **Last-purchase / FIFO valuation** — rejected; reuse the established **moving weighted average**
  ([[ADR-020-Inventory-Model]]) for a single consistent cost basis.
- **Don't block over-issue** — rejected; refusing to drive on-hand negative is a basic ERP control.
- **Put the action in the Inventory module** — the cost lands in Cost Control and the user picks a
  budget line, so the Cost Control Actuals card is the coherent home (Inventory stays master-data +
  ledger).

## Consequences
- (+) Closes purchase → stock → consume → cost; cost actuals can now be fed by **consumption**, not
  just invoices/manual entry.
- (+) Reuses valuation + ledger — no schema change, no migration, no new denormalized state.
- (+) Symmetric with the GRN auto stock-in; both are thin cross-context orchestrations.
- (−) Each issue computes levels by **replaying** the org's moves (fine at current scale; a cached
  balance is a later optimization).
- (−) Valuation is the **per-item org-level** moving average (not per-warehouse) — matches ADR-020.

## Status
Accepted (2026-06-10) — implemented + verified + deployed. Backend `MaterialIssueService` (orchestrates
`StockService` + the Cost Control repo), `POST /cost-controls/{id}/material-issues`, and the Cost
Control Actuals "issue from stock" form. Verified: ruff + mypy + **144 pytest** (3 new — moving-average
costing, over-issue blocked, unknown-line), frontend `typecheck`/test/build + 0 missing keys; deployed
(OpenAPI exposes the endpoint), browser render. No migration (reuses `stock_move` + `cost_entry`).

## Related Pages
- [[ADR-020-Inventory-Model]] · [[ADR-019-Procurement-Model]] · [[ADR-018-Cost-Control-Model]]
- [[Inventory]] · [[Cost Control]] · [[Purchase To Pay]]
- [[System Architecture]] · [[Overview]]

## Sources
- [[ADR-020-Inventory-Model]] (moving-average valuation, stock-move ledger) · [[ADR-018-Cost-Control-Model]] (cost entries) · [[ADR-019-Procurement-Model]] (the GRN counterpart)
- Code: `backend/src/boq/application/material_issue.py`, `backend/src/boq/presentation/api/v1/cost_control.py`, `frontend/src/pages/CostControlPage.tsx`
