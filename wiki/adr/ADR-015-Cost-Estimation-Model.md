---
type: adr
status: Accepted
summary: "Cost estimation: flat unit rates from a reusable org rate library, snapshotted onto BOQ items; BOQ-level markup (overhead/profit/contingency) compounding in a fixed order."
updated: 2026-06-08
tags: [adr, cost-estimation, boq, pricing, milestone-2]
---

# ADR-015 — Cost Estimation Model (Rate Library, Snapshot Pricing, Markup)

## Decision
Milestone 2 turns the BOQ from quantities into cost:
- **Flat unit rates** — one rate per BOQ item; `amount = quantity × rate`. (A built-up
  labor/material/equipment breakdown was deferred here — since added in [[ADR-017-Built-Up-Rates]].)
- **Reusable rate library** — org-level, named/versioned **rate cards** (`rate_card` +
  `rate_card_item`), keyed by classification code (optionally per unit). Applying a card
  **snapshots** the matched rates onto the BOQ's items (sets `rate` + `amount`); it does *not*
  live-link, preserving the [[ADR-013-BOQ-Document-Model]] snapshot/finalize/audit guarantees.
- **Match precedence** — an exact `(code, unit)` rate beats a unit-agnostic `(code, *)` rate.
- **BOQ-level markup** — `overhead_pct`, `profit_pct`, `contingency_pct` on the BOQ, compounding
  in a fixed order: **direct → +contingency → +overhead → +profit**, each on the running
  subtotal. The breakdown is exposed by a pure `compute_totals` domain function.
- **Single currency** per project/BOQ; applying a rate card of a different currency is rejected
  (422). Multi-currency / FX conversion is deferred.

## Context
The primary user (commercial lead) needs the BOQ to produce a cost, not just quantities.
Estimators reuse rate libraries across projects and add overhead/profit/contingency. Snapshotting
(not live-linking) rates keeps a finalized BOQ immutable and auditable per [[ADR-013-BOQ-Document-Model]].

## Alternatives
- **Built-up rates (L/M/E components)** — richer analysis, more schema/UI; deferred then, since implemented in [[ADR-017-Built-Up-Rates]].
- **Live-linked rates** — a finalized BOQ would silently change when a rate card is edited; rejected.
- **Multi-currency with FX** — unnecessary for single-instance M1/M2; deferred.

## Consequences
- (+) `apply-rate-card` + `markup` + roll-up totals make the BOQ a cost estimate; rate cards reusable.
- (+) All pricing mutations are audited and blocked on a finalized BOQ; optimistic-lock preserved.
- (−) Applying one unit-agnostic rate across different units is possible (mitigated by unit-specific rates).
- (−) Markup order is fixed; a configurable order is a future option.

## Status
Accepted (2026-06-08). Backend implemented + verified (ruff/mypy; 46 tests incl.
apply/markup/precedence/currency/finalize; migration `0004` up/down on SQLite + PostgreSQL) and
deployed; a live flow priced a real BOQ (direct 6768 → grand **8442.40 USD**). The frontend
(rate library + BOQ pricing UI) follows.

## Related Pages
- [[ADR-013-BOQ-Document-Model]] · [[ADR-017-Built-Up-Rates]] · [[BOQ]] · [[Cost Estimation]] · [[Quantity Takeoff]] · [[Deployment Architecture]]
