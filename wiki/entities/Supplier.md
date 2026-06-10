---
type: entity
entity_kind: org
aliases: [Supplier, Suppliers, Vendor, Subcontractor, ผู้ขาย, ผู้รับเหมาช่วง, ซัพพลายเออร์]
summary: "An org-level vendor master record — the first-class party that purchase orders, RFQ quotes, and supplier invoices reference. The starting point of P2P sourcing and a global, cross-project master."
keywords: [supplier, vendor, subcontractor, master data, RFQ, quote, purchase order, procurement, ผู้ขาย]
domain: construction-ai
importance: high
source_count: 4
updated: 2026-06-10
tags: [entity, procurement, supplier, master-data, milestone-4]
---

# Supplier

A supplier (ผู้ขาย / ผู้รับเหมาช่วง) is an **org-level vendor master record** — the first-class party
that purchase orders, RFQ quotes, and invoices reference (per [[ADR-019-Procurement-Model]]). It is
the only standing *party* in [[Purchase To Pay]]; the other artifacts (PO, goods receipt, invoice) are
documents about a transaction *with* a supplier.

## Data model
- **Fields:** `code`, `name`, contact email/phone, `status (active | archived)`. Unique `(org_id,
  code)`.
- **Referenced by:** [[Purchase Order]] / Commitment via an optional `supplier_id` (a free-text
  `vendor` is kept for back-compat / ad-hoc POs); a [[Supplier Invoice]] bills from this vendor; and
  RFQ **Quotes** carry the `supplier_id` of the responding vendor.

## Role in P2P
- The **party** at the start of sourcing: RFQ (สอบราคา) → the supplier submits a **Quote** → award →
  a [[Purchase Order]] is issued to that supplier → [[Goods Receipt]] → [[Supplier Invoice]] → pay.
- A **global / portfolio-level master** shared across all projects — which is why
  [[ADR-025-Procurement-IA-Segregation-of-Duties]] treats the Suppliers menu as global (not
  project-scoped).

## Related
- [[Procurement]] — the bounded context this master belongs to
- [[Purchase To Pay]] · [[Purchase Order]] · [[Supplier Invoice]] — what references a supplier
- [[Segregation of Duties]] — vendor master upkeep is itself a controlled function (fake-vendor risk)

## Sources
- [[ADR-019-Procurement-Model]] · [[Purchase To Pay]] · [[Procurement]] · [[boq3D Platform Overview (TH)]]
