---
type: concept
aliases: [Cost Estimate, Pricing, Estimating]
summary: "Turning a BOQ's quantities into a costed estimate via unit rates plus project markups."
keywords: [cost estimation, rate card, unit rate, markup, overhead, profit, contingency, BOQ]
domain: construction-ai
importance: high
source_count: 1
updated: 2026-06-08
tags: [concept, cost, estimating, milestone-2]
---

# Cost Estimation

## Definition
Cost estimation converts the measured quantities of a [[BOQ]] into a **monetary estimate**: each
line gets a **unit rate** (`amount = quantity × rate`), then project-level **markups** are applied
to reach a total. In this platform (Milestone 2), rates come from reusable **rate cards** (a unit-rate
library) and markups are **overhead / profit / contingency** percentages applied on top of the direct
cost. See [[ADR-015-Cost-Estimation-Model]].

## Why It Matters
A quantity takeoff answers *"how much material?"*; cost estimation answers *"how much money?"* — the
deliverable the commercial lead actually needs to bid or budget. It is the bridge from [[Quantity Takeoff]]
to **Cost Control** (the next milestone, which tracks actual spend against this estimate).

Design choices that matter:
- **Snapshot, not live-link** — applying a rate card copies the rate onto the BOQ item, so a finalized
  estimate is immutable and auditable (per [[ADR-013-BOQ-Document-Model]]).
- **Markup order is fixed and transparent** — direct → +contingency → +overhead → +profit, each on the
  running subtotal, with every component exposed.
- **Single currency per project** — a rate card must match the BOQ's currency to apply (no implicit FX).
- **Built-up *or* flat rates** — a rate line is either a single flat `rate`, or a **labor + material +
  equipment** breakdown whose components sum to the rate (per [[ADR-017-Built-Up-Rates]]). Applying a
  built-up card snapshots the split onto the BOQ, which then reports `labor`/`material`/`equipment`
  subtotals (+ `unallocated` for flat-priced lines) — the analytical seam for cost-control variance.

## Related Concepts
- [[BOQ]] — the document being priced
- [[Quantity Takeoff]] — supplies the quantities
- [[Uniformat]] — rate cards key rates by classification code

## Related Entities
- (rate library lives in the `pricing` bounded context of the platform — see [[boq3D Platform Overview (TH)]])

## Sources
- [[boq3D Platform Overview (TH)]] · [[ADR-015-Cost-Estimation-Model]] · [[ADR-017-Built-Up-Rates]]
