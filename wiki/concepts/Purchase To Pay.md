---
type: concept
aliases: [P2P, Purchase-to-Pay, Procure-to-Pay, Source-to-Pay, จัดซื้อจัดจ่าย, จัดซื้อจัดจ้าง]
summary: "The end-to-end document chain from sourcing a purchase to paying the vendor — requisition → RFQ → purchase order → goods receipt → supplier invoice (3-way matched) → payment — and how a Thai contractor runs it across procurement, store/site, and accounting-AP."
keywords: [purchase to pay, procure to pay, P2P, purchase order, goods receipt, supplier invoice, 3-way match, accounts payable, withholding tax, retention, RFQ, subcontract, จัดซื้อ, วางบิล]
domain: construction-ai
importance: high
source_count: 4
updated: 2026-06-10
tags: [concept, procurement, cost-control, accounts-payable, thai-workflow, milestone-4, milestone-5]
---

# Purchase To Pay

## Definition
Purchase-to-pay (P2P, *source-to-pay*) is the **end-to-end document chain** that turns a purchasing
need into a paid vendor: **PR (ใบขอซื้อ) → RFQ / สอบราคา → PO / สัญญา (ใบสั่งซื้อ / สัญญาจ้างเหมาช่วง)
→ GR / ใบตรวจรับ (ใบรับของ) → Supplier Invoice / วางบิล (ใบแจ้งหนี้) → Payment / ตั้งเบิก-จ่าย**. Each
step produces a controllable document, and the chain is held together by the **3-way match** (PO ↔
goods receipt ↔ invoice) before money moves.

In this platform the chain is modelled as **RFQ → PO (the [[Purchase Order]], which *is* the
[[ADR-018-Cost-Control-Model|Commitment]]) → [[Goods Receipt]] → [[Supplier Invoice]]**, where an
approved invoice **posts a [[Cost Control]] actual** and a goods receipt can **auto-stock-in to
[[Inventory]]** (per [[ADR-019-Procurement-Model]] and [[ADR-020-Inventory-Model]]). Two construction
variants share this skeleton:
- **Material procurement** — PO → deliver → ใบตรวจรับ (GR) → invoice → pay.
- **Subcontract (จ้างเหมาช่วง)** — สัญญา → progress (งวดงาน) → ตรวจรับงวดงาน → เบิกเงินงวด → pay, with
  **retention (เงินประกันผลงาน)** held back each payment.

## Why It Matters
P2P is where a *budget* becomes *committed cost* and then *actual spend* — the spine of construction
[[Cost Control]]. Design points that matter:
- **Single source of committed cost** — the PO is the Commitment, so "committed" is never
  double-counted (per [[ADR-019-Procurement-Model]]).
- **Actuals as a by-product** — approving the supplier invoice posts the cost-control actual, so the
  cost report stays current without re-keying.
- **3-way match is the core control** — quantity/price agreement across PO, receipt, and invoice is
  what authorizes payment; it is also the mechanism that *enforces* [[Segregation of Duties]].
- **It is cross-cutting** — procurement and accounting work P2P **across all projects**, which is why
  [[ADR-025-Procurement-IA-Segregation-of-Duties]] places the P2P worklists in the Procurement module
  (portfolio-level, project-filtered) rather than buried in one project's cost register.
- **AI leverage** — the [[ADR-022-AI-Agent-Workforce|attention feed]] can surface P2P exceptions
  (uninvoiced receipts, PO-over-budget, slow approvals) for the right role to act on.

## Thai practice — documents and who owns each
A Thai contractor runs P2P as a hand-off across departments (this is the basis for
[[Segregation of Duties]]):

| Stage | เอกสาร (Thai) | Owner |
|---|---|---|
| Requisition | ใบขอซื้อ (PR) | หน่วยงาน / หน้างาน |
| Sourcing | สอบราคา / ตารางเปรียบเทียบราคา (RFQ/CQ) | ฝ่ายจัดซื้อ |
| Order | ใบสั่งซื้อ / สัญญาจ้างเหมาช่วง (PO) | ฝ่ายจัดซื้อ + ผู้มีอำนาจอนุมัติ |
| Receiving | ใบตรวจรับ / ใบรับของ (GR) | คลัง / หน้างาน (อาจมีคณะกรรมการตรวจรับ) |
| Billing | ใบวางบิล / ใบแจ้งหนี้ / ใบกำกับภาษี | ผู้ขาย → ฝ่ายบัญชี (AP) |
| Pay | ใบสำคัญจ่าย / ตั้งเบิก | ฝ่ายบัญชี-การเงิน |

Thai-specific money rules layered onto the "pay" step (figures are **typical, verify current rates** —
see [[Open Questions]]):
- **Withholding tax (ภาษีหัก ณ ที่จ่าย)** — commonly **3%** for งานรับเหมา / จ้างทำของ; deducted at
  payment and remitted to the Revenue Department.
- **VAT (ภาษีมูลค่าเพิ่ม)** — **7%** on the tax invoice (ใบกำกับภาษี).
- **Retention (เงินประกันผลงาน)** — typically **5–10%** withheld per payment, released after the
  defects-liability / warranty period (ระยะเวลารับประกันผลงาน).
- **Billing cycles (รอบวางบิล)** — vendors submit bills and are paid on fixed dates, not ad-hoc.

## Related Concepts
- [[Segregation of Duties]] — the internal-control principle P2P implements
- [[Cost Control]] — receives committed cost (PO) and actuals (approved invoice)
- [[Cost Estimation]] · [[BOQ]] — the budget P2P spends against
- [[Quantity Takeoff]] — upstream of the BOQ/budget

## Related Entities
- The platform splits P2P across the `procurement` (RFQ/quote, goods receipt, supplier invoice) and
  `cost_control` (commitment/PO) bounded contexts — see [[boq3D Platform Overview (TH)]],
  [[ADR-019-Procurement-Model]], [[ADR-018-Cost-Control-Model]].

## Sources
- [[ADR-019-Procurement-Model]] · [[ADR-018-Cost-Control-Model]] · [[ADR-025-Procurement-IA-Segregation-of-Duties]] · [[boq3D Platform Overview (TH)]]
- Thai tax/retention figures are general industry practice and **not yet sourced** — tracked in [[Open Questions]].
