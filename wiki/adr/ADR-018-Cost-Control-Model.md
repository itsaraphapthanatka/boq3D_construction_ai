---
type: adr
status: Accepted
summary: "Cost Control as a new bounded context: a budget baselined (snapshot) from any BOQ, then commitments (PO), actual cost entries, and approved variations tracked against it — all split by labor/material/equipment — producing a budget→committed→actual→forecast→variance cost report."
updated: 2026-06-08
tags: [adr, cost-control, pricing, boq, milestone-3]
---

# ADR-018 — Cost Control Model (Budget, Commitments, Actuals, Variations)

## Decision
Milestone 3 adds a **`cost_control` bounded context** that turns a cost *estimate* (a priced [[BOQ]])
into a live *cost report* tracking what was budgeted vs committed vs actually spent. All amounts carry
the **labor / material / equipment** split (+ `unallocated`) established in [[ADR-017-Built-Up-Rates]].

**Aggregates / entities:**
- **CostControl** — one cost-control register per budget. Baselined from **any BOQ** (draft *or* final —
  user's choice) by **snapshot** (copy, not live-link, per [[ADR-013-BOQ-Document-Model]]); holds
  `project_id`, `boq_id` (source), `name`, `status (open|closed)`, `currency`, audit, `row_version`.
- **CostControlLine** — one per source BOQ item: `classification_code`, `description`, `unit`,
  `quantity`, and the **original budget** split `budget_labor/material/equipment/unallocated` (+ total),
  copied from the BOQ item's amount and L/M/E split at baseline time.
- **Commitment** + **CommitmentLine** — a purchase order / subcontract (committed cost). Header:
  `code`, `vendor`, `status (draft|issued|closed)`, `date`, total. Line: `cost_control_line_id`,
  `category (labor|material|equipment|other)`, `description`, `quantity`, `rate`, `amount`.
- **CostEntry** — an actual cost incurred (invoice / progress claim): `cost_control_line_id`,
  optional `commitment_id`, `category`, `description`, `date`, `amount`.
- **Variation** + **VariationLine** — an approved change order that revises the budget. Header:
  `code`, `description`, `status (draft|approved|rejected)`, `approved_at`. Line: `cost_control_line_id`
  (nullable — may add a new scope line), `category`, `quantity`, `rate`, `amount` (may be negative).

**Cost report** (computed per line, per L/M/E category, and rolled up):
- **Revised budget** = original budget + Σ *approved* variations
- **Committed** = Σ *issued* commitment lines
- **Actual** = Σ cost entries
- **Remaining** = revised budget − actual
- **Forecast / EAC** = `max(revised_budget, committed, actual)` — at least the revised budget; higher
  if we have already committed or spent more. (A single clear rule; configurable forecasting deferred.)
- **Variance** = revised budget − forecast (negative ⇒ projected overrun)

**API** (RBAC: `commercial_lead`/`admin` write, `viewer` read; every mutation audited):
`POST /projects/{id}/cost-controls` (baseline from a `boq_id`), `GET …/cost-controls`,
`GET /cost-controls/{id}` (+ report), and `…/commitments`, `…/cost-entries`, `…/variations`.

## Context
The roadmap (§32) puts Cost Control after Cost Estimation. The commercial lead needs to see, as a job
runs, whether it will finish on budget — which means tracking commitments and actuals against the
estimate and re-forecasting. Snapshotting the budget (not live-linking the BOQ) means later BOQ edits
never silently move a baseline, mirroring the finalize/audit guarantees of [[ADR-013-BOQ-Document-Model]].
The L/M/E split makes variance analyzable by cost type, which is why [[ADR-017-Built-Up-Rates]] +
Milestone 3.1 (BOQ L/M/E roll-up) came first.

## Alternatives
- **Finalized-BOQ-only baseline** — cleaner immutability, but the user chose **any BOQ** so a budget can
  be struck from a working estimate; the snapshot still freezes it, so immutability holds regardless.
- **Total-only (no L/M/E) MVP** — smaller, but the user chose L/M/E from the start; deferring it would
  force a migration of live cost-control data later. Rejected.
- **Live-linked budget** — a BOQ edit would silently change the baseline; rejected (same reasoning as ADR-015).
- **Earned-value (CPI/SPI) forecasting** — richer, needs % -complete + schedule; deferred. The
  `max(revised, committed, actual)` rule is the v1 forecast.
- **Generic N-category cost breakdown** — over-general; the fixed L/M/E + `other` enum is enough and
  matches the rate model.

## Consequences
- (+) A priced BOQ becomes a living cost report; commitments/actuals/variations are all audited.
- (+) Snapshot baseline keeps cost control stable under BOQ churn; L/M/E variance is first-class.
- (+) New bounded context — no change to the BOQ/pricing contexts beyond reading a BOQ to baseline.
- (−) Larger surface (4 new aggregates); delivered in increments (M3.2 budget+report → M3.3 actuals →
  M3.4 commitments → M3.5 variations + forecast + frontend) so each ships runnable (§27).
- (−) The forecast rule is simplistic; revisit with earned-value once schedule data exists.

## Status
Accepted (2026-06-08) — model approved with the user (full scope: budget + commitments + actuals +
variations; baseline from **any BOQ**; **L/M/E from the start**). Prerequisite [[ADR-017-Built-Up-Rates]]
+ Milestone 3.1 (BOQ snapshots & rolls up the L/M/E split) is implemented + deployed. Implementation is
staged across M3.2–M3.5. **M3.2 (budget baseline + read-only cost report)** is delivered + verified: the
`cost_control` bounded context (migration `0007`), `create_from_boq` snapshot + `compute_report`, the
`/cost-controls` API, and a Cost Control page (report + per-line L/M/E). ruff/mypy clean, **56 tests**,
`0007` up/down on SQLite + PostgreSQL; deployed; a deployed-API smoke test baselined a 20-line budget
(`657,526.92` split into L/M/E + unallocated) and the report rendered in the UI. **M3.3 (actual cost
entries + variance)** is also delivered: a `cost_entry` aggregate (migration `0008`),
`record_cost_entry` + `actuals_split` folded into the report, the `/cost-controls/{id}/cost-entries`
API, and a Record-cost form + entries table on the Cost Control page — so `actual` / `remaining` /
`forecast` / `variance` are now live (verified: 59 tests incl. overrun → negative variance, `0008`
up/down on SQLite + PostgreSQL, deployed-API smoke test booking actuals). **M3.4 (commitments / PO)** is
also delivered: a `Commitment` + `CommitmentLine` aggregate (migration `0009`), `record_commitment` /
`list_commitments`, the report's `committed` split (only *issued*/*closed* counted — drafts excluded),
the `/cost-controls/{id}/commitments` API, and a Commitments card on the Cost Control page — so
`committed` and forecast reflect POs (verified: 63 tests incl. draft-excluded + committed-overrun,
`0009` up/down on SQLite + PostgreSQL, deployed-API smoke test). **M3.5 (variations → revised budget)**
is delivered: a `Variation` + `VariationLine` aggregate (migration `0010`; only *approved* variations
adjust the revised budget, lines may be negative or new-scope), `record_variation` / `list_variations`,
the report's `variations` split, the `/cost-controls/{id}/variations` API, and a Variations card on the
Cost Control page.

**Milestone 3 (Cost Control) is complete** — the full loop **budget → variations → revised budget →
committed → actual → forecast (EAC) → variance** is live end-to-end, every figure split by L/M/E:
66 tests, migrations `0007`–`0010` up/down on SQLite + PostgreSQL, deployed, and browser-verified. Next
milestone: **M4 Procurement** (§32).

## Related Pages
- [[ADR-017-Built-Up-Rates]] · [[ADR-015-Cost-Estimation-Model]] · [[ADR-013-BOQ-Document-Model]] · [[ADR-025-Procurement-IA-Segregation-of-Duties]] · [[Cost Estimation]] · [[BOQ]] · [[Database Schema]] · [[API Specification]] · [[Overview]]
