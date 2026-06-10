---
type: entity
entity_kind: other
aliases: [Supplier Invoice, Vendor Invoice, AP Invoice, ใบแจ้งหนี้, ใบวางบิล]
summary: "A vendor's bill against a purchase order, 3-way matched (PO ↔ goods receipt ↔ invoice). On approval it posts a Cost Control actual, closing the procurement→cost loop."
keywords: [supplier invoice, vendor invoice, accounts payable, AP, 3-way match, approval, actual cost, วางบิล]
domain: construction-ai
importance: high
source_count: 4
updated: 2026-06-10
tags: [entity, procurement, cost-control, accounts-payable, supplier-invoice]
---

# Supplier Invoice

A supplier invoice (ใบแจ้งหนี้ / ใบวางบิล) is a vendor's **bill against a [[Purchase Order]]**,
**3-way matched** (PO ↔ [[Goods Receipt]] ↔ invoice). On approval it **posts a [[Cost Control]]
actual** (a `cost_entry` for the invoiced amount) — closing the procurement → cost loop so the cost
report stays current (per [[ADR-019-Procurement-Model]]).

## Data model & lifecycle
- Recorded against a `commitment` (the PO); lines match the commitment lines.
- **Status:** `received → approved | rejected`. Approving posts the actual; rejecting does not.
- **Maker-checker (ADR-025 Phase 3b):** the user who recorded the invoice may **not** approve it — a
  different user must authorize payment (`admin` exempt). Tracked via `created_by`; see [[Segregation of Duties]].
- It is the **recording/pay** leg of the match — the document on which payment is authorized.

## Thai accounts-payable
At payment, a Thai contractor applies withholding tax (~3% for งานรับเหมา), VAT 7%, and retention
(เงินประกันผลงาน, 5–10%), on a fixed billing cycle (รอบวางบิล) — see [[Purchase To Pay]]. (Those
typical figures are general practice and **unsourced** — tracked in [[Open Questions]].)

**Implemented (ADR-025 Phase 3a):** the invoice carries a `withholding_tax_rate` and `retention_rate`
(percent of amount); the API computes `net_payable = amount − WHT − retention`. These reduce the
**cash paid now**, not the **cost booked** — approval still posts the **gross** amount to
[[Cost Control]]. Billing-cycle scheduling and VAT handling are not modelled yet.

## How it links
- Embodies [[Segregation of Duties]]: handled by ฝ่ายบัญชี-การเงิน (AP), separate from ordering
  (จัดซื้อ) and receiving (คลัง/หน้างาน).
- Contrast: an issued [[Purchase Order]] is *committed* cost; this approved invoice is *actual* cost.

## Sources
- [[ADR-019-Procurement-Model]] · [[ADR-018-Cost-Control-Model]] · [[Purchase To Pay]] · [[boq3D Platform Overview (TH)]]
