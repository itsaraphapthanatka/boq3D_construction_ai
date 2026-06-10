---
type: concept
aliases: [Procurement, Purchasing, Sourcing, Source-to-Pay, จัดซื้อจัดจ้าง, จัดซื้อ]
summary: "The source-to-pay bounded context: an org-level Supplier master, RFQ → supplier Quote → award sourcing, the purchase order (reusing the Cost Control Commitment), goods receipts, and 3-way-matched supplier invoices whose approval posts actual costs back to Cost Control."
keywords: [procurement, purchasing, sourcing, supplier, RFQ, quote, award, purchase order, goods receipt, supplier invoice, 3-way match, source to pay]
domain: construction-ai
importance: high
source_count: 4
updated: 2026-06-10
tags: [concept, procurement, supplier, rfq, purchase-order, milestone-4]
---

# Procurement

## Definition
Procurement is the **source-to-pay** discipline — choosing a supplier, ordering, receiving, and paying
— and a bounded context in this platform (Milestone 4, per [[ADR-019-Procurement-Model]]). It
implements the [[Purchase To Pay]] chain on top of a few aggregates:

- **Supplier** — an org-level vendor master (ผู้ขาย / ผู้รับเหมาช่วง).
- **RFQ → Quote → Award** — sourcing: a Request for Quotation (สอบราคา) collects supplier quotes;
  comparing and **awarding** one is the sourcing decision.
- **Purchase Order** — the awarded scope becomes a [[Purchase Order]], which **is** the Cost Control
  Commitment (no separate PO table — "committed cost" stays single-sourced).
- **[[Goods Receipt]]** — deliveries against a PO (ใบตรวจรับ); can auto-stock-in to [[Inventory]].
- **[[Supplier Invoice]]** — a vendor invoice **3-way matched** (PO ↔ goods receipt ↔ invoice); on
  approval it **posts a [[Cost Control]] actual**, closing the loop M4 → M3.

## Why It Matters
Procurement is how a budget becomes *committed* and then *spent* — the operational engine behind
[[Cost Control]]. Key design points:
- **Reuse the Commitment as the PO** — avoids a second source of "committed cost" and the
  reconciliation it would force (per [[ADR-019-Procurement-Model]]).
- **Actuals as a by-product** — routing approved invoices into cost entries means the cost report is
  fed by procurement, not hand-typed.
- **It is cross-cutting and role-segregated** — sourcing, receiving, and AP are different jobs done by
  different departments across all projects; [[ADR-025-Procurement-IA-Segregation-of-Duties]] makes
  the Procurement module the home for these worklists (portfolio-level, project-filtered), enforcing
  [[Segregation of Duties]].
- **Feeds [[Inventory]]** — a goods receipt is also the stock-in event (per [[ADR-020-Inventory-Model]]),
  linking what was purchased to what is on hand and its moving-average value.

## Related Concepts
- [[Purchase To Pay]] — the document chain procurement runs
- [[Segregation of Duties]] — why sourcing / receiving / AP are separated
- [[Cost Control]] — receives committed cost and actuals from procurement
- [[Inventory]] — goods receipts become stock-in
- [[Cost Estimation]] · [[BOQ]] — the budget procurement spends against

## Related Entities
- The `procurement` bounded context: Supplier, Rfq/RfqLine, Quote/QuoteLine, GoodsReceipt,
  SupplierInvoice (PO = the Commitment from `cost_control`) — see [[ADR-019-Procurement-Model]] and
  [[boq3D Platform Overview (TH)]].

## Sources
- [[ADR-019-Procurement-Model]] · [[ADR-018-Cost-Control-Model]] · [[ADR-025-Procurement-IA-Segregation-of-Duties]] · [[boq3D Platform Overview (TH)]]
