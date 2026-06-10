---
type: entity
entity_kind: other
aliases: [PO, Purchase Order, Commitment, ใบสั่งซื้อ, สัญญาจ้างเหมาช่วง]
summary: "A purchase order / subcontract that commits cost to a vendor. In this platform the PO is the Cost Control Commitment (single source of committed cost); only an issued PO counts as committed."
keywords: [purchase order, PO, commitment, committed cost, subcontract, vendor, issued, procurement]
domain: construction-ai
importance: high
source_count: 4
updated: 2026-06-10
tags: [entity, procurement, cost-control, purchase-order, commitment]
---

# Purchase Order

A purchase order (ใบสั่งซื้อ) — or, for labor/subcontract, a สัญญาจ้างเหมาช่วง — **commits cost to a
vendor**. In this platform the PO *is* the [[Cost Control]] **Commitment** (there is no separate PO
table), so "committed cost" stays single-sourced (per [[ADR-019-Procurement-Model]] reusing the
Commitment of [[ADR-018-Cost-Control-Model]]).

## Data model & lifecycle
- **Header:** `code`, `vendor` (+ optional `supplier_id` → the [[Procurement]] Supplier master),
  `status (draft → issued → closed)`, `date`, total.
- **Lines:** `cost_control_line_id`, `category (labor|material|equipment|other)`, `description`,
  `quantity`, `rate`, `amount`.
- Only an **issued** PO counts as **committed cost** in the cost report (`committed = Σ issued PO
  lines`). An awarded RFQ quote can **seed** a PO (award and issue stay distinct steps).

## How it links
- Sits in the middle of [[Purchase To Pay]]: a [[Goods Receipt]] is recorded against it, and a
  [[Supplier Invoice]] bills against it — the three reconciled by the **3-way match**.
- Embodies [[Segregation of Duties]]: raised by ฝ่ายจัดซื้อ, authorized by ผู้มีอำนาจอนุมัติ,
  separate from receiving and paying.
- Contrast: a PO is *committed* cost; an approved [[Supplier Invoice]] is *actual* cost; a
  [[Variation Order]] revises the *budget*.

## Sources
- [[ADR-019-Procurement-Model]] · [[ADR-018-Cost-Control-Model]] · [[Purchase To Pay]] · [[boq3D Platform Overview (TH)]]
