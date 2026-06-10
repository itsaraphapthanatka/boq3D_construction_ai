---
type: concept
aliases: [Cost Control, CC, Project Cost Control, Cost Management, การควบคุมต้นทุน, ควบคุมต้นทุน]
summary: "Tracking a project's money over time: a budget baselined from a priced BOQ, then committed cost (POs), actual spend, and approved variations measured against it to produce a budget → committed → actual → forecast (EAC) → variance report, all split by labor/material/equipment."
keywords: [cost control, budget, committed cost, actual cost, variance, forecast, EAC, variation order, baseline, cost report, labor material equipment]
domain: construction-ai
importance: high
source_count: 4
updated: 2026-06-10
tags: [concept, cost-control, cost, procurement, milestone-3]
---

# Cost Control

## Definition
Cost control is the discipline of tracking a project's **money over time** — turning a cost *estimate*
into a live *cost report* that answers "are we on budget, and where are we heading?" It is a bounded
context in this platform (Milestone 3, per [[ADR-018-Cost-Control-Model]]): a **budget is baselined**
(snapshot) from a priced [[BOQ]], then four things are tracked against it, every amount split by
**labor / material / equipment** (+ `unallocated`):

- **Budget** — the baselined estimate (from the BOQ via [[Cost Estimation]]).
- **Committed** — cost locked in by issued purchase orders / subcontracts (the [[Purchase Order]] /
  Commitment).
- **Actual** — money actually incurred (cost entries; an approved [[Supplier Invoice]] posts one
  automatically).
- **Variations** — approved change orders ([[Variation Order]]) that revise the budget baseline.

The **cost report** rolls these up: `revised budget = budget + approved variations`,
`committed = Σ issued POs`, `actual = Σ cost entries`, `remaining = revised − actual`,
`forecast (EAC) = max(revised, committed, actual)`, `variance = revised − forecast` (negative ⇒
projected overrun).

## Why It Matters
[[Cost Estimation]] answers "how much should it cost?"; cost control answers "how much *is* it
costing, and how much *will* it cost?" — the loop a commercial team lives in during delivery. Key
design points:
- **Baseline by snapshot** — the budget is copied from the BOQ, not live-linked, so it is a stable,
  auditable reference even as the BOQ changes (per [[ADR-013-BOQ-Document-Model]]).
- **Actuals flow in from [[Purchase To Pay]]** — approving a supplier invoice posts the actual, so the
  report stays current without re-keying (manual entry remains a fallback).
- **Variations are commercial, not procurement** — they revise the contract/budget and are owned by
  QS/PM, which is why [[ADR-025-Procurement-IA-Segregation-of-Duties]] keeps VO here while moving the
  P2P documents into [[Procurement]].
- **L/M/E split everywhere** — the labor/material/equipment breakdown (from [[ADR-017-Built-Up-Rates|built-up rates]])
  makes variance analyzable by cost type, not just a single number.

## Related Concepts
- [[Cost Estimation]] — produces the priced BOQ that is baselined here
- [[BOQ]] · [[Quantity Takeoff]] — upstream of the budget
- [[Purchase To Pay]] — supplies committed cost (PO) and actuals (invoices)
- [[Variation Order]] — the change-order that revises the budget
- [[Segregation of Duties]] — VO/cost report (QS/PM) vs P2P (procurement/AP)

## Related Entities
- The `cost_control` bounded context: CostControl, CostControlLine, Commitment, CostEntry, Variation —
  see [[ADR-018-Cost-Control-Model]] and [[boq3D Platform Overview (TH)]].

## Sources
- [[ADR-018-Cost-Control-Model]] · [[ADR-017-Built-Up-Rates]] · [[ADR-025-Procurement-IA-Segregation-of-Duties]] · [[boq3D Platform Overview (TH)]]
