---
type: adr
status: Accepted
summary: "A read-only org-level portfolio dashboard: project count, a cost rollup (budget/committed/actual/variance summed across every cost control), total inventory value, and accounts-payable outstanding. Composes existing read models on demand — no new persistence, no migration."
updated: 2026-06-10
tags: [adr, erp, dashboard, reporting, portfolio, milestone-5]
---

# ADR-029 — Portfolio Dashboard

## Decision
Add an **organization-level dashboard** that rolls up the ERP data built in M5 into one read-only
view:
- **Projects** — count for the org.
- **Cost (all projects)** — `budget / committed / actual / variance` summed across **every** cost
  control (reusing the [[Cost Control]] report).
- **Inventory value** — Σ of the [[Inventory]] stock-level values (moving-average).
- **Payables outstanding** — Σ `outstanding` over approved [[Supplier Invoice]]s + a count of unpaid
  approved invoices ([[ADR-027-AP-Payments]]).

`GET /dashboard` (any authenticated user, org-scoped). A `DashboardService` **composes existing
services** (`ProjectRepository`, `CostControlService`, `StockService`, `SupplierInvoiceRepository`) —
**no new table, no migration**. A global **Dashboard / แดชบอร์ด** nav item opens the page.

## Context
M5 produced cost control, inventory + valuation, material-issue costing, AP payments, and progress
claims — but each is viewed per project/record. A construction company needs a **portfolio glance**:
total committed vs actual, stock on hand, and who's owed. This is the natural capstone of the M5 ERP
modules, and it's pure read-side aggregation.

## Alternatives
- **Precomputed/materialized rollup table** — rejected for now; derive on read (consistent with the
  derive-from-ledger discipline elsewhere). Materialize later if the org/project count makes the
  on-read fan-out slow.
- **Per-project dashboards only** — the per-project Cost Control report already exists; the gap is the
  *cross-project* org view, which this fills.
- **Push it into the `insights` context** — kept separate; insights is the M7 attention feed (ranked
  signals), whereas this is a deterministic financial rollup.

## Consequences
- (+) One-glance portfolio view across projects; immediate value layered on M5 with zero schema risk.
- (+) Always consistent — computed from the same reports/ledgers the detail screens use.
- (−) Fan-out: iterates projects → cost controls (one report each) + invoices per project. Fine at
  current scale; a cached/materialized rollup is the optimization if it grows.
- (−) Sums across cost controls assume a **single currency** — `currency` is taken from the first cost
  control; a multi-currency org would need per-currency grouping (deferred).

## Status
Accepted (2026-06-10) — implemented + verified + deployed. `DashboardService` + `GET /dashboard` +
the global Dashboard page. Verified: ruff + mypy + **151 pytest** (2 new — project count + inventory
value; empty org), frontend typecheck/test/build + 0 missing keys; deployed — the live endpoint returns
the real org rollup (1 project, budget 783,173.42, actual 1,000) and the page renders it in EN/TH.

## Related Pages
- [[ADR-018-Cost-Control-Model]] · [[ADR-020-Inventory-Model]] · [[ADR-027-AP-Payments]] · [[ADR-026-Material-Issue-To-Cost]] · [[ADR-028-Subcontract-Progress-Claims]]
- [[Cost Control]] · [[Inventory]] · [[Procurement]] · [[Overview]]

## Sources
- Code: `backend/src/boq/application/dashboard.py`, `backend/src/boq/presentation/api/v1/dashboard.py`, `frontend/src/pages/DashboardPage.tsx`
- Composes [[ADR-018-Cost-Control-Model]] (report), [[ADR-020-Inventory-Model]] (valuation), [[ADR-027-AP-Payments]] (outstanding)
