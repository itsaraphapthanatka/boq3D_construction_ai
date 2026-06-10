---
type: adr
status: Accepted
summary: "Subcontractor progress claims (เบิกงวดงาน): periodic %-of-contract billing against a subcontract (commitment). A claim records the cumulative % complete; the period gross = contract × the % increment (snapshotted), with retention withheld. Approval posts the period gross as a Cost Control actual (allocated across the commitment's lines, like a supplier invoice). Cumulative % must increase and not exceed 100."
updated: 2026-06-10
tags: [adr, erp, procurement, cost-control, subcontract, progress-claim, milestone-5, thai-workflow]
---

# ADR-028 — Subcontract Progress Claims (งวดงาน)

## Decision
Add **progress claims** against a subcontract (a [[Purchase Order|commitment]]) — the Thai เบิกงวดงาน
flow where a subcontractor bills a **percentage of the contract per period**:
- A claim records `cumulative_pct` (total work claimed to date) + `retention_rate`.
- `gross_amount` (this period) = `commitment.total × (cumulative_pct − last_approved_cumulative_pct)/100`,
  **snapshotted at record time**; `retention_amount = gross × retention_rate`; `net_amount = gross − retention`.
- **Approval** posts the period `gross_amount` as a [[Cost Control]] actual, allocated across the
  commitment's lines in proportion to each line's committed amount (the same rule as supplier-invoice
  approval) — so committed → actual advances per งวด.
- **Control:** `cumulative_pct` must exceed the last *approved* claim's and be ≤ 100 (`InvalidProgress`).
- **Endpoints:** `POST/GET /commitments/{id}/progress-claims`, `GET /projects/{id}/progress-claims`,
  `POST /progress-claims/{id}/approve|reject`. **UI:** a new **งวดงาน** tab in the Procurement module.

## Context
M4 supplier invoices bill lump-sum / material amounts; they don't model **% completion** or
cumulative claiming. Thai subcontracts are billed by progress (งวดงาน) with retention each period — a
core construction-ERP flow. A subcontract is already a commitment, so claims attach there and reuse
the cost-posting allocation; the new dimension is cumulative-% tracking + auto-computing the period
value from the contract total.

## Alternatives
- **Reuse supplier invoices with a `progress_pct` field** — rejected; it conflates lump-sum material
  invoices with progress billing and can't cleanly enforce cumulative-% rules. A dedicated claim is
  clearer.
- **Store only the period amount (not cumulative %)** — rejected; cumulative % is what subcontractors
  actually certify, and it's needed to prevent over-claiming past 100% and to derive the increment.
- **Recompute gross from the live commitment each read** — rejected; snapshot the gross at record
  time (like the invoice `amount`) so an approved claim is a stable fact.

## Consequences
- (+) Real subcontract progress billing with retention, distinct from material invoices.
- (+) Reuses the commitment + the invoice-style cost-posting allocation; approval advances actuals.
- (+) Cumulative-% guard prevents over-claiming; each period's value is auto-derived from the contract.
- (−) Gross is a snapshot — if the commitment total later changes, prior claims keep their recorded
  gross (acceptable, same as invoices).
- (−) No payment ledger on claims yet (the approved claim becomes cost actual; vendor cash settlement
  reuses the AP-payment path on a corresponding invoice if needed) — a later unification.
- (−) No maker-checker on claim approval yet (role-gated only) — could adopt the invoice's four-eyes later.

## Status
Accepted (2026-06-10) — implemented + verified + deployed. `progress_claim` table (Alembic **0023**,
native enum `draft|approved|rejected`; up/down verified on SQLite + PostgreSQL), `ProgressClaim`
domain + `ProgressClaimService`, the four endpoints, and the Procurement **งวดงาน** page. Verified:
ruff + mypy + **149 pytest** (2 new — cumulative claiming posts 400 then 600 = the full 1000; invalid %
refused), frontend typecheck/test/build + 0 missing keys; deployed (migration on the real DB, OpenAPI
exposes the endpoints), browser render.

## Related Pages
- [[ADR-019-Procurement-Model]] · [[ADR-018-Cost-Control-Model]] · [[ADR-027-AP-Payments]] · [[ADR-029-Portfolio-Dashboard]] · [[ADR-025-Procurement-IA-Segregation-of-Duties]]
- [[Purchase Order]] · [[Cost Control]] · [[Procurement]] · [[Purchase To Pay]]
- [[System Architecture]] · [[Overview]]

## Sources
- [[ADR-018-Cost-Control-Model]] (cost-entry allocation) · [[ADR-019-Procurement-Model]] (commitment = subcontract)
- Code: `backend/src/boq/domain/procurement.py` (`ProgressClaim`), `backend/src/boq/application/procurement.py` (`ProgressClaimService`), `backend/alembic/versions/0023_progress_claims.py`, `frontend/src/pages/project/procurement/ClaimsPage.tsx`
