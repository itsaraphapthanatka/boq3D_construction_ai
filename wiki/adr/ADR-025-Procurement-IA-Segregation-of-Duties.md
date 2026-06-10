---
type: adr
status: Accepted
summary: "Information-architecture decision: split the purchase-to-pay documents (PO/Commitment, Goods Receipt, Supplier Invoice) out of the single Cost Control detail page into the Procurement module as a sourcing→PO→receiving→AP pipeline, while Variations (VO) stay with Cost Control as a commercial/contract change. Mirrors how Thai contractors segregate duties across procurement, store/site, accounting-AP, and QS/PM. Backend domain logic is unchanged; this is a frontend IA change plus a few project/org-scoped list endpoints, delivered in phases."
updated: 2026-06-10
tags: [adr, procurement, cost-control, ux, ui, information-architecture, segregation-of-duties, milestone-4, milestone-5, thai-workflow]
---

# ADR-025 — Procurement IA & Segregation of Duties (split P2P out of Cost Control)

## Decision
Reorganize where the four cost/procurement documents live in the UI, organizing them by the **two
real workflows** (and the **departments that own them** in a Thai contractor) rather than keeping all
four buried in one Cost Control record:

- **Purchase-to-pay (P2P) → the Procurement module.** Surface the chain
  **RFQ (สอบราคา) → Purchase Order / [[Commitment]] (ใบสั่งซื้อ) → [[Goods Receipt]] (ใบรับของ) →
  [[Supplier Invoice]] (ใบแจ้งหนี้ / AP)** as sibling sub-menus under [[Procurement]]. Today only RFQ
  lives there; PO/GRN/Invoice are promoted out of the Cost Control page.
- **Variations (VO / ใบงานเพิ่ม-ลด) → stay in Cost Control.** A [[Variation Order]] is a
  commercial/contract change that revises the budget baseline (owned by QS/PM), **not** a procurement
  clerk's document. It remains under [[Cost Control]].
- **Cost Control becomes a read-only rollup + drill-through for P2P.** The Cost Control detail page
  keeps the budget→committed→actual→forecast→variance report, the actuals, and VO, but shows
  PO/GRN/Invoice as **read-only summaries that link out** to the Procurement module — it stops being
  the data-entry host for them.
- **Cross-cutting vs project-scoped.** P2P worklists (PO queue, AP/invoice queue) lean toward a
  **portfolio/global** surface with a project filter — mirroring a central จัดซื้อ/บัญชี department
  that works across all projects (like the existing global [[Suppliers]] and [[Inventory]] menus).
  VO and the cost report stay **project/QS-scoped**.

Crucially, this does **not** create a single "documents" menu lumping all four together (VO belongs to
a different workflow and owner), and it does **not** change the backend domain model or the automatic
links between contexts.

## Context
The platform currently hosts **all four** documents — PO/Commitment, Variation, Goods Receipt, and
Supplier Invoice — as forms + tables inside the single Cost Control detail page
(`frontend/src/pages/CostControlPage.tsx`), while the Procurement module
(`frontend/src/pages/project/ProcurementPage.tsx`) holds only RFQ. So the documents that are
intrinsically *procurement* (PO/GRN/Invoice) do not appear in the Procurement menu at all.

The backend already separates the bounded contexts (per [[ADR-018-Cost-Control-Model]] and
[[ADR-019-Procurement-Model]]): Commitment (PO) and Variation live in the `cost_control` context;
Goods Receipt and Supplier Invoice live in the `procurement` context. All four are anchored to a
`cost_control_id`, and the design is deliberately **cost-control-centric** — the PO *is* the
Commitment ("single source of committed cost", ADR-019), an approved Supplier Invoice posts a Cost
Control actual (`cost_entry`), and an approved Variation revises the budget. Today's list endpoints
are mostly `/cost-controls/{id}/{commitments,variations,goods-receipts,supplier-invoices}` and
`/commitments/{id}/...`; there is no project- or org-wide PO/invoice list yet.

**Why reorganize — the Thai working model.** Thai contractors (รับเหมาก่อสร้าง) run a
document-driven back office with strong **segregation of duties (การแบ่งแยกหน้าที่)** for internal
control. The four documents are owned by different departments and sit on different workflows:
- **ฝ่ายจัดซื้อ (Procurement):** PR → สอบราคา/เปรียบเทียบราคา (RFQ) → ออก PO / สัญญาจ้างเหมาช่วง —
  works a cross-project PO worklist.
- **คลัง / หน้างาน (Store / Site):** การตรวจรับ / ใบรับของ (GRN) + stock-in (sometimes a
  คณะกรรมการตรวจรับ for larger orders).
- **ฝ่ายบัญชี-การเงิน (Accounting / AP):** วางบิล / ใบแจ้งหนี้ → 3-way match (PO↔GRN↔Invoice) →
  ตั้งเบิก → จ่าย, with หัก ณ ที่จ่าย (WHT), เงินประกันผลงาน (retention), input VAT, and fixed
  billing cycles (รอบวางบิล).
- **QS / PM (Commercial):** BOQ, budget, **VO**, and reading the cost report.

Burying everything inside one QS-owned cost register forces procurement and accounting staff to drill
into a specific cost-control record to do their own job, which contradicts the worklist-driven,
role-segregated way these teams actually operate. This aligns with the roadmap (CLAUDE.md §32): M4
Procurement, then M5 Construction ERP (where AP/finance lives).

## Alternatives
- **One combined "documents" menu for all four** — rejected. A Variation is a commercial/contract
  change, not a P2P document; grouping it with PO/GRN/Invoice mixes owners and workflows.
- **Status quo (everything in the Cost Control page)** — rejected. Convenient for a tiny project, but
  it doesn't match segregation of duties or how procurement/AP teams work (per-document worklists,
  cross-project).
- **A separate `purchase_order` table** (parallel to Commitment) — rejected, reaffirming
  [[ADR-019-Procurement-Model]]: the PO stays the Commitment so "committed cost" is single-sourced.
  This IA change is about *where the UI surfaces it*, not a second source of truth.
- **GRN under Inventory instead of Procurement** — considered (receiving feeds stock, [[ADR-020-Inventory-Model]]).
  Decision: keep GRN under Procurement *receiving* (it is matched against the PO) with a link to the
  Inventory stock-in it triggers — receiving is a procurement/store act, valuation is Inventory's.
- **Project-scoped only vs global** — chosen split: P2P worklists lean global + project filter
  (central departments); VO + cost report stay project-scoped.

## Consequences
- (+) Matches Thai departmental ownership and segregation of duties; each role gets a focused worklist
  instead of drilling into a QS's cost register.
- (+) The Procurement module becomes the real source-to-pay home (RFQ→PO→GRN→Invoice); the Cost
  Control page slims down to a report + VO + read-only P2P rollup.
- (+) **Phase 1 needs no backend/DB change** — it relocates existing forms/tables in the SPA and makes
  the Cost Control tables read-only with drill-through links. Incremental, low-risk.
- (+) Sets up a clean seam for RBAC-by-role and Thai AP specifics later (both roadmap-aligned).
- (−) Phase 2 needs **new list endpoints** (e.g. `/projects/{id}/commitments`, an org-wide invoice
  queue) since today's lists are cost-control-scoped.
- (−) A PO/GRN/Invoice becomes visible in two places (Procurement = primary/editable; Cost Control =
  read-only). The **single write path** must stay in Procurement to avoid divergence.
- (−) Full segregation of duties implies splitting the current `admin | commercial_lead | viewer`
  roles into procurement / AP-finance / QS roles — a larger future change (deferred).

## Implementation status & phased plan
**Phases 1, 2, 3a, 3b-maker-checker delivered (2026-06-10); 3b-roles (departmental enum) pending.**
Phase 3 was split into **3a (Thai AP specifics)** and **3b (segregation-of-duties enforcement)**, with
3b further split into **maker-checker (done)** and the **departmental role enum (deferred)** — see notes.

- **Phase 1 (frontend IA, no backend change) — DONE.** The project's **Procurement** tab is now a
  section with a secondary sub-nav (`ProcurementLayout`): **Sourcing** (the existing RFQ page, index) ·
  **Purchase orders** · **Goods receipts** · **Invoices** at `/projects/:id/procurement/{·,orders,
  receipts,invoices}`. The PO/GRN/Supplier-Invoice forms + tables moved out of `CostControlPage.tsx`
  into `src/pages/project/procurement/{Orders,Receipts,Invoices}Page.tsx`. Because the backend lists
  are still cost-control-scoped, the three doc pages share a **budget (cost-control) selector**
  (`budgetContext.tsx`, defaults to the project's first budget). The Cost Control page now shows a
  read-only **"Procurement documents"** card linking out to those pages, and keeps the report,
  actuals, **Variations**, and budget lines. New `proc.*` nav/context i18n keys (EN/TH) per
  [[ADR-024-Internationalization]]; `buttonVariants` exported for the drill-through links. Verified:
  `typecheck` + 6 tests + `build` green, **0 missing keys** + placeholder parity, browser e2e (the
  new sub-nav, Orders budget-selector + PO form, Cost Control drill-through, both langs), deployed.
- **Phase 2 (API) — DONE.** Added project-scoped list endpoints `GET /projects/{id}/commitments`,
  `/projects/{id}/goods-receipts`, `/projects/{id}/supplier-invoices` (full Clean-Architecture slice:
  repo joins through `cost_control → project` for org scoping, service pass-throughs, routes). The
  Procurement worklists now span **all of a project's cost controls**: Orders shows a project-wide PO
  table (keeps the budget selector only for the create form, which needs a cost-control line);
  Receipts and Invoices drop the budget selector entirely and use a project-wide PO picker + table.
  Read-only — **no DB/migration change**. Verified: ruff + mypy + **137 pytest** (3 new — list spans
  two cost controls + org isolation), frontend `typecheck`/test/build, deployed (api + frontend),
  browser e2e (network shows `/projects/{id}/{commitments,goods-receipts}`), no console errors.
- **Phase 3a (Thai AP specifics) — DONE.** Supplier invoices now carry **withholding tax** (ภาษีหัก
  ณ ที่จ่าย) and **retention** (เงินประกันผลงาน) rates (percent of amount), computing **net payable**
  = amount − WHT − retention. Crucially, these affect **cash paid**, not **cost booked** — an approved
  invoice still posts the **gross** amount to Cost Control (WHT is a tax-timing matter; retention is
  withheld cash still owed). Full vertical slice: domain (`SupplierInvoice` rate fields + computed
  `withholding_tax_amount`/`retention_amount`/`net_payable` properties), Alembic **0021** (two
  `numeric(7,4) not null default 0` columns; up/down verified on SQLite + PostgreSQL), draft/repo/
  schema/route, and the Invoices page (WHT % + retention % inputs, a net-payable column with a
  deductions breakdown) with EN/TH i18n. Verified: ruff + mypy + **139 pytest** (2 new — net-payable
  math + the gross-posting invariant), frontend `typecheck`/test/build + 0 missing keys + placeholder
  parity, deployed (migration applied to the real DB; OpenAPI exposes the fields), browser e2e.
- **Phase 3b — maker-checker (four-eyes) on invoice approval — DONE.** The core SoD *enforcement*:
  **the user who recorded a supplier invoice may not approve it** — a different user must authorize
  payment. **`admin` is exempt (break-glass)**, so the single bootstrap admin can still create +
  approve and the existing flow isn't blocked. Identity-based (compares the invoice's `created_by`
  to the approver), so **no new roles and no migration** — `SupplierInvoice` exposes `created_by`,
  `SupplierInvoiceService.approve_invoice` takes `actor_role` and raises `SelfApprovalForbidden`
  (→ 403), and the Invoices page disables the Approve button for an invoice you recorded (with a
  tooltip) — Reject stays (you can withdraw your own). Verified: ruff + mypy + **141 pytest** (2 new —
  self-approval blocked for a non-admin maker + a different user approves; admin break-glass), frontend
  `typecheck`/test/build + 0 missing keys, deployed (OpenAPI exposes `created_by`), browser e2e.
- **Phase 3b — departmental role enum (procurement / AP / QS) — DEFERRED.** Naming the SoD roles in
  the `Role` enum needs a cross-dialect native-enum migration (PG `ALTER TYPE ADD VALUE`, no clean
  downgrade; SQLite has no native enum) and is **lower marginal value now that maker-checker enforces
  the create↔approve separation**. Belongs with the broader M5 ERP identity work (multi-user orgs);
  billing-cycle scheduling also lands there.

The automatic cross-context behavior is **unchanged**: approving a Supplier Invoice still posts a Cost
Control actual; approving a Variation still revises the budget.

## Status
Accepted (2026-06-10) — direction ratified with the user after an IA analysis of the four documents
against Thai contractor working practice. **Phases 1, 2, 3a, and 3b-maker-checker implemented +
verified + deployed (2026-06-10); only the 3b departmental role enum is deferred** (see above). Each
phase ends with runnable software + passing tests + synced docs per CLAUDE.md §27.

## Related Pages
- [[ADR-019-Procurement-Model]] · [[ADR-018-Cost-Control-Model]] · [[ADR-020-Inventory-Model]] ·
  [[ADR-023-Frontend-Design-System]] · [[ADR-024-Internationalization]]
- [[Procurement]] · [[Cost Control]] · [[Purchase Order]] · [[Goods Receipt]] · [[Supplier Invoice]] ·
  [[Variation Order]] · [[Segregation of Duties]] · [[Purchase To Pay]]
- [[System Architecture]] · [[Overview]]

## Sources
- [[ADR-018-Cost-Control-Model]] — Commitment (PO) + Variation in the `cost_control` context; the cost report.
- [[ADR-019-Procurement-Model]] — Supplier/RFQ/Quote, Commitment-as-PO, Goods Receipt + Supplier Invoice (3-way match) → posts Cost Control actuals.
- [[ADR-023-Frontend-Design-System]] — the module-grouped sidebar + project-workspace sub-pages this IA extends.
- Current code: `frontend/src/pages/CostControlPage.tsx` (hosts all four today), `frontend/src/pages/project/ProcurementPage.tsx` (RFQ only), `backend/src/boq/domain/{cost_control,procurement}.py`, `backend/src/boq/presentation/api/v1/{cost_control,procurement}.py`.
