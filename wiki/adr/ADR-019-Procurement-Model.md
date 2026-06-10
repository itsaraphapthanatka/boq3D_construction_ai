---
type: adr
status: Accepted
summary: "Procurement as a new bounded context: an org-level Supplier master, RFQ → supplier Quotes → award sourcing, the M3.4 Commitment reused as the Purchase Order, then Goods Receipts and Supplier Invoices (3-way matched) whose approved invoices post actual costs back to Cost Control."
updated: 2026-06-10
tags: [adr, procurement, supplier, rfq, purchase-order, milestone-4]
---

# ADR-019 — Procurement Model (Supplier, RFQ/Quote, PO, GRN, Invoice)

## Decision
Milestone 4 adds a **`procurement` bounded context** implementing source-to-pay, reusing the
Commitment from [[ADR-018-Cost-Control-Model]] as the Purchase Order rather than inventing a parallel one.

**Aggregates / entities:**
- **Supplier** — an **org-level master** (`code`, `name`, contact email/phone, `status` active|archived).
  First-class vendor record; the M3.4 `commitment` gains an optional `supplier_id` (its free-text
  `vendor` is kept for back-compat / ad-hoc POs).
- **Rfq** + **RfqLine** — a Request for Quotation (project-level): `code`, `title`,
  `status (draft|sent|closed)`; lines carry `description`, `quantity`, `unit`.
- **Quote** + **QuoteLine** — a supplier's response to an RFQ: `supplier_id`, `status
  (received|awarded|rejected)`; lines quote a `rate`/`amount` per RFQ line. Comparing quotes and
  **awarding** one is the sourcing decision.
- **Purchase Order** — the existing **`commitment`** (cost-control-scoped committed cost). An awarded
  quote seeds a commitment; no separate PO table. This keeps "committed cost" single-sourced.
- **GoodsReceipt** + **GoodsReceiptLine** — deliveries against a commitment (PO): received quantity
  per commitment line.
- **SupplierInvoice** + **SupplierInvoiceLine** — a vendor invoice against a commitment, **3-way
  matched** (commitment line ↔ goods receipt ↔ invoice). On approval it **posts a Cost Control actual
  `cost_entry`** for the invoiced amount — closing the loop M4 → M3 so the cost report stays current.

## Context
The roadmap (§32) places Procurement after Cost Control. Commitments already model committed cost
against a budget; the missing pieces are **sourcing** (which supplier, at what price) and **receiving
+ paying** (what actually arrived and was invoiced). Reusing the commitment as the PO avoids a second
"committed" source of truth, and routing approved invoices into `cost_entry` means actuals are a
byproduct of procurement rather than hand-entered (M3.3 stays the manual fallback).

## Alternatives
- **Separate `purchase_order` table** (parallel to commitment) — duplicates "committed cost" and
  forces reconciliation; rejected in favour of reusing the commitment.
- **No RFQ/Quote (PO-only)** — simpler, but the user chose sourcing; RFQ→Quote→award is included.
- **Free-text vendors (no Supplier master)** — rejected; the user chose a first-class Supplier master.
- **Auto-create commitments on award** — convenient but couples contexts tightly; v1 keeps award and
  commitment creation as distinct steps (award is advisory; the user issues the PO/commitment).
- **Inventory on receipt** — deferred to M5 (ERP); goods receipts record delivery, not stock yet.

## Consequences
- (+) End-to-end source-to-pay; suppliers reusable across projects; committed cost stays single-sourced.
- (+) Approved invoices feed Cost Control actuals automatically — procurement drives the cost report.
- (+) New bounded context; the only change to existing contexts is an optional `commitment.supplier_id`.
- (−) Larger surface (6+ aggregates); delivered in increments (M4.1 supplier → M4.2 RFQ → M4.3 quotes/
  award → M4.4 goods receipts → M4.5 invoices + 3-way match + post actuals), each shipping runnable (§27).
- (−) 3-way matching tolerance rules are a v1 simplification (exact/῾over-tolerance flag); refine later.

## Status
Accepted (2026-06-09) — scope confirmed with the user: **full source-to-pay with a Supplier master**.
Builds on [[ADR-018-Cost-Control-Model]] (Cost Control complete). Implementation staged M4.1–M4.5.
**M4.1 (Supplier master)** is delivered + verified: the `procurement` context with a `supplier`
aggregate (org-level, unique `(org_id, code)`, active/archived), create/list/get/update service +
`/suppliers` API, and a Suppliers page (create + archive). ruff/mypy clean, **71 tests** (+5 supplier:
create/list/get, duplicate-code rejected, per-org uniqueness, archive, not-found), `0011` up/down on
SQLite + PostgreSQL; deployed; browser-verified (create + archive; `EmailStr` correctly rejects the
reserved `.test` TLD). **M4.2 (RFQ)** is also delivered: project-level `rfq` + `rfq_line` (status
draft → sent → closed), create / list / get / add-line / set-status service + API, and a project RFQs
card + an RFQ detail page (add lines, change status). ruff/mypy clean, **74 tests** (+3 RFQ),
`0012` up/down on SQLite + PostgreSQL; deployed; browser-verified (RFQ with 3 lines, status → sent).
**M4.3 (supplier quotes + award)** is also delivered: `quote` + `quote_line` (status
received/awarded/rejected; line amount = RFQ qty × rate), `QuoteService` (create, compare, award —
awarding rejects sibling quotes and closes the RFQ), the `/rfqs/{id}/quotes` + `/quotes/{id}` +
`/quotes/{id}/award` API, and a Quotes-comparison section on the RFQ page (per-line rate entry + award).
ruff/mypy clean, **78 tests** (+4 quote), `0013` up/down on SQLite + PostgreSQL; deployed;
browser-verified (2 quotes compared, cheaper awarded → sibling rejected, RFQ closed). **M4.4 (goods
receipts)** is also delivered: `goods_receipt` (PO-level delivery value against a `commitment`),
`GoodsReceiptService` (validates the commitment by org via the cost-control repo), the
`/commitments/{id}/goods-receipts` + `/cost-controls/{id}/goods-receipts` API, and a Goods Receipts
card on the Cost Control page. ruff/mypy clean, **80 tests** (+2 GRN), `0014` up/down on SQLite +
PostgreSQL; deployed; browser-verified (PO + 2 receipts = 45,000 received). **M4.5 (supplier invoices +
3-way match → Cost Control actuals)** is also delivered: `supplier_invoice` (received → approved/
rejected), `SupplierInvoiceService.approve_invoice` posts a Cost Control `cost_entry` **allocated across
the commitment's lines** (preserving budget line + L/M/E category), the `/commitments/{id}/
supplier-invoices` + `/cost-controls/{id}/supplier-invoices` + `/supplier-invoices/{id}/approve|reject`
API, and a Supplier Invoices card on the Cost Control page.

**Milestone 4 (Procurement) is complete** — full source-to-pay: Supplier master → RFQ → quotes → award
→ PO (commitment) → goods receipt → supplier invoice → **approved invoice posts the actual to Cost
Control**, closing the loop M4 → M3. 84 tests, migrations `0011`–`0015` up/down on SQLite + PostgreSQL,
deployed, browser-verified (an approved 5,000 invoice posted actuals labor 3,000 / material 2,000).
Next milestone: **M5 ERP** (§32).

## Related Pages
- [[ADR-018-Cost-Control-Model]] · [[ADR-013-BOQ-Document-Model]] · [[ADR-025-Procurement-IA-Segregation-of-Duties]] · [[Cost Estimation]] · [[Database Schema]] · [[API Specification]] · [[Overview]]
