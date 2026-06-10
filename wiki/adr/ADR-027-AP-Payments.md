---
type: adr
status: Accepted
summary: "Accounts-payable payments: record cash paid against an approved supplier invoice — a net `payment` and, later, a `retention_release`. paid_total / outstanding / fully_paid are derived by summing payments (no denormalized balance). Only approved invoices can be paid; over-payment beyond the amount payable (amount − WHT) is refused."
updated: 2026-06-10
tags: [adr, erp, procurement, accounts-payable, payments, retention, milestone-5]
---

# ADR-027 — AP Payments (net payment + retention release)

## Decision
Track the **cash side** of [[Supplier Invoice]]s. A new `supplier_payment` ledger records each cash
movement against an **approved** invoice:
- **`payment`** — the net payable (`amount − WHT − retention`), paid now.
- **`retention_release`** — the retained guarantee (เงินประกันผลงาน), released later (after the
  warranty period).

Derived on the invoice (by summing its payments — no stored balance):
- `payable_total = amount − withholding_tax_amount` (total cash owed to the vendor over time; WHT goes
  to the revenue department, not the vendor; retention is part of payable, just paid later).
- `paid_total = Σ payments`, `outstanding = payable_total − paid_total`, `fully_paid = outstanding ≈ 0`.

- **Endpoints:** `POST /supplier-invoices/{id}/payments` (`commercial_lead`/`admin`), `GET …/payments`.
- **Controls:** only an **approved** invoice can be paid (`SupplierInvoiceNotApproved` → 409);
  a payment that would push `paid_total` past `payable_total` is refused (`PaymentExceedsPayable` → 409).
- **UI:** the Invoices worklist shows **outstanding / fully-paid** per approved invoice and an inline
  **Pay** form (type = payment | retention release, amount defaulting to outstanding).

## Context
[[ADR-025-Procurement-IA-Segregation-of-Duties|Phase 3a]] added WHT + retention to invoices (the
*net payable*), and approval posts the cost actual — but there was **no record of cash actually paid**.
A construction AP function pays the net now and **releases retention** after the defects-liability
period; tracking outstanding vendor balances is core ERP. This adds that cash ledger on top of the
existing invoice model.

## Alternatives
- **A `paid` status flag on the invoice** — rejected; can't represent partial payment + a later
  retention release, or an audit trail of payments. A payment ledger is the honest model.
- **Denormalized `paid_total` column** — rejected; derive it by summing payments (same
  derive-from-ledger discipline as [[Inventory]] stock and the cost report) — no balance to drift.
- **Model WHT remittance + VAT here** — out of scope; WHT-to-revenue-department and input VAT are a
  later tax module. This ADR is vendor cash only.

## Consequences
- (+) Real AP: outstanding vendor balances, retention tracked and released, full payment history.
- (+) Reuses the invoice's computed `payable_total`; payments are a thin append-only ledger.
- (−) Invoice list queries now also sum payments per invoice (one extra grouped query per list).
- (−) No payment *reversal* yet (a correcting negative entry / void is a later addition).

## Status
Accepted (2026-06-10) — implemented + verified + deployed. `supplier_payment` table (Alembic **0022**,
up/down verified on SQLite + PostgreSQL), `SupplierPayment` domain + `SupplierPaymentService`,
`POST/GET /supplier-invoices/{id}/payments`, invoice response gains `paid_total`/`payable_total`/
`outstanding`/`fully_paid`, and the Invoices-page Pay UI. Verified: ruff + mypy + **147 pytest** (3 new
— net-then-retention settles, approval-required, over-payment blocked), frontend typecheck/test/build +
0 missing keys; deployed (migration on the real DB, OpenAPI exposes the endpoint + fields).

## Related Pages
- [[ADR-025-Procurement-IA-Segregation-of-Duties]] · [[ADR-019-Procurement-Model]] · [[ADR-029-Portfolio-Dashboard]]
- [[Supplier Invoice]] · [[Purchase To Pay]] · [[Procurement]] · [[Segregation of Duties]]
- [[System Architecture]] · [[Overview]]

## Sources
- [[ADR-025-Procurement-IA-Segregation-of-Duties]] (WHT/retention, net payable) · [[ADR-019-Procurement-Model]] (the invoice)
- Code: `backend/src/boq/domain/procurement.py`, `backend/src/boq/application/procurement.py` (`SupplierPaymentService`), `backend/alembic/versions/0022_supplier_payments.py`, `frontend/src/pages/project/procurement/InvoicesPage.tsx`
