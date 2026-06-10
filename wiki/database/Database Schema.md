---
type: database
summary: "PostgreSQL schema for the IFC→BOQ core: organizations, users, projects, model versions, elements/quantities, classification, BOQ items, rate cards (cost), and audit log."
updated: 2026-06-10
tags: [database, postgresql, erd, schema, audit]
---

# Database Schema

Relational schema for [[Requirements - IFC to BOQ Takeoff|Milestone 1]] on PostgreSQL
([[ADR-003-PostgreSQL-Database]]). Migrations via **Alembic**.

> [!note] Implementation status
> - **Migration `0001`** — identity: `organization`, `app_user` (`user` is reserved in PostgreSQL), `refresh_token`.
> - **Migration `0002` (Phase 1)** — `project`, `model_version`, `element`, `element_quantity`.
>   `element.properties` is **JSONB + GIN** on PostgreSQL (plain JSON on SQLite); quantity `value` is
>   `numeric(18,6)`. Element ↔ quantity uses an explicit two-step delete (portable; no reliance on
>   SQLite FK cascade).
> - **Migration `0003` (Phase 2)** — `classification_system`, `classification_code`,
>   `classification_mapping`, `boq`, `boq_item`, `boq_item_element`, `audit_log`. Deviations from the
>   ERD below (see [[ADR-013-BOQ-Document-Model]]): `boq_item` **denormalizes**
>   `classification_code`/`title`/`unit` (document snapshot — no FK to the code table) and stores
>   `quantity_kind` as text; it is **flat** (no `parent_id` hierarchy yet); `boq_item_element.element_id`
>   has **no FK** (decouples issued BOQs from model re-parse). The `export` table is omitted — exports
>   stream on demand (XLSX/CSV).
> - **Migration `0004` (Milestone 2 — cost estimation)** — `rate_card` (org-scoped reusable rate
>   library; `status` enum `active|archived`) + `rate_card_item` (`classification_code`, `unit`
>   nullable, `rate numeric(18,4)`; unique `(rate_card_id, classification_code, unit)`). `boq` gains
>   markup columns `overhead_pct`/`profit_pct`/`contingency_pct numeric(7,4)` + last-applied
>   `rate_card_id`. Applying a card **snapshots** matched rates onto `boq_item.rate`/`amount` (see
>   [[ADR-015-Cost-Estimation-Model]]). Delete is an explicit child-first delete (`boq_item_element` →
>   `boq_item` → `boq`); `audit_log` rows survive (no FK to `boq`).
> - **Migration `0005` (built-up rates)** — `rate_card_item` gains `labor`/`material`/`equipment`
>   (`numeric(18,4)`, not-null `server_default 0`). A *built-up* line sets `rate = labor + material +
>   equipment`; a *flat* line leaves the three components `0` (backward compatible). See
>   [[ADR-017-Built-Up-Rates]].
> - **Migration `0006` (BOQ rate split)** — `boq_item` gains `labor_rate`/`material_rate`/
>   `equipment_rate` (`numeric(18,4)`, nullable). Applying a *built-up* rate card snapshots the
>   per-unit split onto each item (NULL = priced with a flat rate); `BoqTotals` rolls them up to
>   `labor_total`/`material_total`/`equipment_total` + `unallocated_total`. Milestone 3.1 / ADR-017.
> - **Migration `0007` (cost control)** — new `cost_control` (a budget register baselined/snapshotted
>   from a BOQ; `boq_id` has **no FK** so the snapshot outlives its source) + `cost_control_line`
>   (budget per line, split `budget_labor`/`material`/`equipment`/`unallocated`). Milestone 3.2 /
>   [[ADR-018-Cost-Control-Model]].
> - **Migration `0008` (cost entries)** — new `cost_entry` (an actual cost booked against a
>   `cost_control_line`; `category` enum `labor|material|equipment|other`, `amount`, `occurred_on`).
>   Summed into the cost report's `actuals` split (`other` → unallocated). Milestone 3.3 / ADR-018.
> - **Migration `0009` (commitments)** — new `commitment` (a PO / subcontract; `status` enum
>   `draft|issued|closed`) + `commitment_line` (its own `commitment_category` enum — same values as
>   `cost_category` — `amount`, FK to a `cost_control_line`). *Issued/closed* lines roll up into the
>   report's `committed` split. Milestone 3.4 / ADR-018.
> - **Migration `0010` (variations)** — new `variation` (a change order; `status` enum
>   `draft|approved|rejected`) + `variation_line` (`variation_category` enum, `amount` may be
>   **negative**, FK to a `cost_control_line` that is **nullable** for new scope). *Approved* lines
>   roll up into the report's `variations` split → revised budget. Milestone 3.5 / ADR-018.
> - **Migration `0011` (suppliers)** — new `supplier` (org-level vendor master; `status` enum
>   `active|archived`; **unique** `(org_id, code)`). Milestone 4.1 / [[ADR-019-Procurement-Model]].
> - **Migration `0012` (RFQ)** — `rfq` (project-level Request for Quotation; `status` enum
>   `draft|sent|closed`) + `rfq_line` (description / quantity / unit). Milestone 4.2 / ADR-019.
> - **Migration `0013` (quotes)** — `quote` (a supplier's response to an `rfq`; `status` enum
>   `received|awarded|rejected`; FK supplier) + `quote_line` (rate + amount per `rfq_line`).
>   Milestone 4.3 / ADR-019.
> - **Migration `0014` (goods receipts)** — `goods_receipt` (a delivery's value recorded against a
>   `commitment` / PO; `amount`, `received_on`, `note`). PO-level; the *received* side of 3-way
>   matching. Milestone 4.4 / ADR-019.
> - **Migration `0015` (supplier invoices)** — `supplier_invoice` (a vendor invoice against a
>   `commitment`; `status` enum `received|approved|rejected`). Approving posts a Cost Control
>   `cost_entry` (actual) split across the PO's lines — closes procure-to-pay. Milestone 4.5 / ADR-019.
> - **Migration `0016` (inventory masters)** — `inventory_item` + `warehouse` (org-level masters, each
>   with its own `active|archived` enum; unique `(org_id, code)`). Milestone 5.1 / [[ADR-020-Inventory-Model]].
> - **Migration `0017` (stock moves)** — `stock_move` (the inventory ledger: `kind` enum
>   `receipt|issue|adjustment|transfer_in|transfer_out`, signed `quantity`, `unit_cost`, `occurred_on`,
>   monotonic `seq`; FKs to `inventory_item`/`warehouse`, both `ON DELETE CASCADE`). On-hand and
>   moving-average value are **derived by replaying moves** (no stored balance). Milestone 5.2 / ADR-020.
> - **Migration `0018` (goods-receipt stock-in)** — adds optional `item_id` / `quantity` /
>   `warehouse_id` to `goods_receipt` (plain UUID, no DB FK — app-validated). When set, recording the
>   GRN auto-posts a `receipt` stock move (atomic, same transaction). Milestone 5.3 / ADR-020.
> - **Migration `0019` (digital twin)** — `twin_zone` (project zones derived from IFC storeys;
>   `progress_percent`) + `twin_issue` (QC defects: `severity`/`status` enums, pinned to a zone
>   (`zone_id` FK, `SET NULL`) and/or an `element_guid`). On-hand twin status is read live; progress
>   is manual. Milestone 6.1 / [[ADR-021-Digital-Twin-Model]].
> - **Migration `0020` (twin snapshots)** — `twin_snapshot` (point-in-time `overall_progress` per
>   project per `captured_on` date, unique → one/day upserted) feeding the actual S-curve.
>   Milestone 6.3 / ADR-021.
> - **Migration `0024` (twin baseline)** — `twin_baseline_point` (the planned-progress S-curve as
>   `(planned_on, planned_pct)` points per project). `planned_pct` interpolated at a date → Planned
>   Value, completing the **schedule side of EVM** (SV/SPI). Milestone 6 / [[ADR-030-Earned-Value]].

## ERD
```mermaid
erDiagram
  ORGANIZATION ||--o{ USER : has
  ORGANIZATION ||--o{ PROJECT : owns
  PROJECT ||--o{ MODEL_VERSION : has
  MODEL_VERSION ||--o{ ELEMENT : contains
  ELEMENT ||--o{ ELEMENT_QUANTITY : has
  PROJECT ||--o{ BOQ : has
  MODEL_VERSION ||--o{ BOQ : "generated from"
  CLASSIFICATION_SYSTEM ||--o{ CLASSIFICATION_CODE : defines
  CLASSIFICATION_SYSTEM ||--o{ BOQ : classifies
  BOQ ||--o{ BOQ_ITEM : contains
  CLASSIFICATION_CODE ||--o{ BOQ_ITEM : codes
  BOQ_ITEM ||--o{ BOQ_ITEM_ELEMENT : "traces to"
  ELEMENT ||--o{ BOQ_ITEM_ELEMENT : "rolled into"
```

## Tables
All tables carry **audit fields**: `created_at`, `created_by`, `updated_at`, `updated_by` (UTC
timestamptz; `*_by` → `user.id`). Editable rows (`boq_item`) also carry `row_version int` for
**optimistic locking**. Primary keys are `uuid` (v7-style, time-ordered) unless noted.

- **organization** — `id`, `name`, `slug (unique)`, audit. *(Single row in self-hosted mode; present as a scoping seam for future multi-tenancy.)*
- **user** — `id`, `org_id → organization`, `email (unique per org)`, `password_hash`, `full_name`, `role (enum: admin|commercial_lead|viewer)`, `is_active`, `last_login_at`, audit.
- **refresh_token** — `id`, `user_id`, `token_hash`, `expires_at`, `revoked_at`, `created_at`. (Server-side revocation.)
- **project** — `id`, `org_id`, `code (unique per org)`, `name`, `description`, `currency (char(3))`, `status (enum: active|archived)`, audit.
- **model_version** — `id`, `project_id`, `version_no (int)`, `original_filename`, `storage_key`, `file_sha256`, `ifc_schema (enum: IFC2X3|IFC4|IFC4X3)`, `size_bytes`, `status (enum: uploaded|parsing|ready|failed)`, `parse_started_at`, `parse_finished_at`, `parse_error`, `element_count`, audit. **Unique** `(project_id, version_no)`.
- **element** — `id`, `model_version_id`, `ifc_guid`, `ifc_type (e.g. IfcWall)`, `name`, `predefined_type`, `storey`, `material`, `properties (jsonb)`, audit. **Unique** `(model_version_id, ifc_guid)`.
- **element_quantity** — `id`, `element_id`, `quantity_kind (enum: length|area|volume|count|weight)`, `name (e.g. NetVolume)`, `value (numeric(18,6))`, `unit (canonical SI)`, `source (enum: ifc_basequantity|derived)`, audit.
- **classification_system** — `id`, `org_id (nullable → global)`, `name`, `version`, `is_default`. (Seed: **UniFormat** elemental classification + a **custom mapping** system — see [[ADR-012-Classification-Uniformat]].)
- **classification_code** — `id`, `system_id`, `code`, `title`, `parent_id (self-FK, nullable)`. **Unique** `(system_id, code)`.
- **classification_mapping** *(Phase 2)* — `id`, `system_id`, `ifc_type`, `predefined_type (nullable)`, `classification_code_id`, `priority`. Default + custom IFC→[[Uniformat|UniFormat]] rules applied during BOQ generation; org rows override defaults.
- **boq** — `id`, `project_id`, `model_version_id`, `classification_system_id`, `name`, `status (enum: draft|final)`, `currency`, `finalized_at`, `finalized_by`, **`overhead_pct`/`profit_pct`/`contingency_pct (numeric(7,4), default 0)`**, **`rate_card_id (nullable — last applied)`**, audit. *(Markup — [[ADR-015-Cost-Estimation-Model]].)*
- **boq_item** — `id`, `boq_id`, `parent_id (self-FK, nullable — hierarchy)`, `classification_code_id (nullable)`, `description`, `unit`, `source_quantity (numeric(18,6))`, `quantity (numeric(18,6))`, `is_overridden (bool)`, `override_reason`, `rate (numeric(18,4) nullable)`, `amount (quantity*rate, app-set)`, **`labor_rate`/`material_rate`/`equipment_rate` (`numeric(18,4)`, nullable — built-up split snapshotted on apply; NULL = flat-priced → rolls up as *unallocated*) *(0006)***, `sort_order`, `row_version`, audit.
- **boq_item_element** — `boq_item_id`, `element_id`, `quantity_contribution (numeric(18,6))`. Composite PK `(boq_item_id, element_id)`. **Traceability**: BOQ quantity → contributing elements.
- **rate_card** *(Milestone 2)* — `id`, `org_id`, `name`, `currency (char(3))`, `version`, `status (enum: active|archived)`, `is_default`, `source (nullable)`, audit. Org-scoped reusable unit-rate library.
- **rate_card_item** *(Milestone 2; built-up rates in `0005`)* — `id`, `rate_card_id`, `classification_code`, `unit (nullable — `*` matches any)`, `rate (numeric(18,4))`, **`labor`/`material`/`equipment` (`numeric(18,4)`, not-null default `0`)**, `description (nullable)`, timestamps. **Unique** `(rate_card_id, classification_code, unit)`. A *built-up* line stores the L/M/E split with `rate = labor + material + equipment`; a *flat* line leaves the components `0`. Applied → snapshotted onto `boq_item` together with the L/M/E split (migration `0006`), which rolls up to BOQ-level labor/material/equipment subtotals.
- **export** — `id`, `boq_id`, `format (enum: xlsx|csv)`, `storage_key`, `created_by`, `created_at`.
- **audit_log** *(append-only)* — `id`, `org_id`, `actor_id`, `action`, `entity_type`, `entity_id`, `before (jsonb)`, `after (jsonb)`, `ip`, `at`. No update/delete path.
- **cost_control** *(Milestone 3)* — `id`, `project_id (FK project)`, `boq_id (Uuid, **no FK** — snapshot)`, `name`, `status (enum: open|closed)`, `currency (char(3))`, `line_count`, `row_version`, audit. A budget baselined (copied) from any BOQ; survives deletion of the source BOQ (per [[ADR-018-Cost-Control-Model]]).
- **cost_control_line** *(Milestone 3)* — `id`, `cost_control_id (FK cost_control)`, `classification_code`, `description`, `unit`, `quantity (numeric(18,6))`, `budget_labor`/`budget_material`/`budget_equipment`/`budget_unallocated (numeric(18,4))`, `sort_order`, timestamps. One per source BOQ item; the four budget parts sum to the line budget.
- **cost_entry** *(Milestone 3)* — `id`, `cost_control_id (FK)`, `cost_control_line_id (FK)`, `category (enum: labor|material|equipment|other)`, `description`, `amount (numeric(18,4))`, `occurred_on (date, nullable)`, audit. An actual cost incurred; summed into the report's `actuals` split (`other` → unallocated) so variance/forecast go live (per [[ADR-018-Cost-Control-Model]]).
- **commitment** *(Milestone 3)* — `id`, `cost_control_id (FK)`, `code`, `vendor`, `status (enum: draft|issued|closed)`, `committed_on (date, nullable)`, `line_count`, `row_version`, audit. A purchase order / subcontract; only *issued*/*closed* count as committed cost.
- **commitment_line** *(Milestone 3)* — `id`, `commitment_id (FK)`, `cost_control_line_id (FK)`, `category (enum: commitment_category)`, `description`, `amount (numeric(18,4))`, timestamps. Summed into the report's `committed` split.
- **variation** *(Milestone 3)* — `id`, `cost_control_id (FK)`, `code`, `description`, `status (enum: draft|approved|rejected)`, `approved_on (date, nullable)`, `line_count`, `row_version`, audit. A change order; only *approved* variations revise the budget.
- **variation_line** *(Milestone 3)* — `id`, `variation_id (FK)`, `cost_control_line_id (FK, **nullable** — null = new scope)`, `category (enum: variation_category)`, `description`, `amount (numeric(18,4), may be negative)`, timestamps. Summed into the report's `variations` split.
- **supplier** *(Milestone 4)* — `id`, `org_id`, `code`, `name`, `contact_email (nullable)`, `contact_phone (nullable)`, `status (enum: active|archived)`, audit. **Unique** `(org_id, code)`. Org-level vendor master, referenced by purchase orders (commitments) and procurement (per [[ADR-019-Procurement-Model]]).
- **rfq** *(Milestone 4)* — `id`, `project_id (FK)`, `code`, `title`, `status (enum: draft|sent|closed)`, `row_version`, audit. A project-level Request for Quotation.
- **rfq_line** *(Milestone 4)* — `id`, `rfq_id (FK)`, `description`, `quantity (numeric(18,6))`, `unit`, `sort_order`, timestamps. The items to be quoted.
- **quote** *(Milestone 4)* — `id`, `rfq_id (FK)`, `supplier_id (FK supplier, RESTRICT)`, `status (enum: received|awarded|rejected)`, `row_version`, audit. A supplier's priced response; awarding one rejects the other open quotes and closes the RFQ.
- **quote_line** *(Milestone 4)* — `id`, `quote_id (FK)`, `rfq_line_id (FK)`, `rate (numeric(18,4))`, `amount (numeric(18,4) = rfq quantity × rate)`, timestamps.
- **goods_receipt** *(Milestone 4; stock-in fields M5.3)* — `id`, `commitment_id (FK)`, `code`, `amount (numeric(18,4))`, `received_on (date, nullable)`, `note`, `row_version`, audit, plus optional `item_id` / `quantity (numeric(18,6))` / `warehouse_id` (no DB FK). A delivery recorded against a PO (commitment) — the *received* side of 3-way matching; when the stock-in fields are set, recording it auto-posts a `receipt` `stock_move` (per [[ADR-020-Inventory-Model]]).
- **supplier_invoice** *(Milestone 4; +M5 AP fields, migration `0021`)* — `id`, `commitment_id (FK)`, `code`, `amount (numeric(18,4))`, `status (enum: received|approved|rejected)`, `invoice_date (date, nullable)`, `note`, `withholding_tax_rate (numeric(7,4), default 0)`, `retention_rate (numeric(7,4), default 0)`, `row_version`, audit. On approval its **gross** `amount` posts as Cost Control actuals (allocated across the commitment's lines) — closes the loop M4 → M3. The two rates are Thai-AP withholding (ภาษีหัก ณ ที่จ่าย / เงินประกันผลงาน) that reduce the *cash paid* (`net_payable`, computed), **not** the cost booked — see [[ADR-025-Procurement-IA-Segregation-of-Duties]] Phase 3a.
- **supplier_payment** *(Milestone 5, migration `0022`)* — `id`, `supplier_invoice_id (FK, cascade)`, `kind (enum: payment|retention_release)`, `amount (numeric(18,4))`, `paid_on (date, nullable)`, `note`, audit. An append-only AP cash ledger against an **approved** invoice; the invoice's `paid_total`/`outstanding` are derived by summing payments (no stored balance) — see [[ADR-027-AP-Payments]].
- **progress_claim** *(Milestone 5, migration `0023`)* — `id`, `commitment_id (FK, cascade)`, `period`, `cumulative_pct (numeric(7,4))`, `gross_amount (numeric(18,4))`, `retention_rate (numeric(7,4), default 0)`, `status (enum: draft|approved|rejected)`, `approved_on (date, nullable)`, audit. A subcontract progress claim (เบิกงวดงาน); `gross_amount` is the period value snapshotted at record time, posted as a Cost Control actual on approval — see [[ADR-028-Subcontract-Progress-Claims]].
- **inventory_item** *(Milestone 5)* — `id`, `org_id`, `code`, `name`, `unit`, `status (enum: active|archived)`, audit. **Unique** `(org_id, code)`. Org-level material master tracked in stock (per [[ADR-020-Inventory-Model]]).
- **warehouse** *(Milestone 5)* — `id`, `org_id`, `code`, `name`, `status (enum: active|archived)`, audit. **Unique** `(org_id, code)`. Org-level stock location.
- **stock_move** *(Milestone 5.2)* — `id`, `seq (bigint, app-assigned monotonic order)`, `item_id → inventory_item (CASCADE)`, `warehouse_id → warehouse (CASCADE)`, `kind (enum: receipt|issue|adjustment|transfer_in|transfer_out)`, `quantity (signed)`, `unit_cost (nullable)`, `occurred_on`, `reference`, `note`, audit. The immutable stock ledger; on-hand per `(item, warehouse)` and per-item moving-average value are **replayed** from it (per [[ADR-020-Inventory-Model]]). A transfer is a `transfer_out` + `transfer_in` pair.
- **twin_zone** *(Milestone 6.1)* — `id`, `project_id → project (CASCADE)`, `name`, `progress_percent (numeric(5,2))`, audit. **Unique** `(project_id, name)`. A digital-twin zone, synced from the project's IFC storeys; status (`not_started|in_progress|complete`) is derived from progress (per [[ADR-021-Digital-Twin-Model]]).
- **twin_issue** *(Milestone 6.1)* — `id`, `project_id → project (CASCADE)`, `zone_id → twin_zone (SET NULL, nullable)`, `element_guid (nullable, the IFC GlobalId)`, `title`, `description`, `severity (enum: low|medium|high|critical)`, `status (enum: open|in_progress|closed)`, `raised_on`, audit. A QC observation/defect pinned to a zone and/or a specific element.
- **twin_snapshot** *(Milestone 6.3)* — `id`, `project_id → project (CASCADE)`, `captured_on (date)`, `overall_progress (numeric(5,2))`, `zone_count`, audit. **Unique** `(project_id, captured_on)`. A daily capture of the project's overall percent complete, plotted as the actual S-curve (per [[ADR-021-Digital-Twin-Model]]).
- **twin_baseline_point** *(Milestone 6; migration `0024`)* — `id`, `project_id → project (CASCADE)` (indexed), `planned_on (date)`, `planned_pct (numeric(7,4))`, audit. The project's **planned-progress baseline** (the planned S-curve); `planned_pct` at a date is linearly interpolated to give **Planned Value (PV)**, yielding **SV = EV − PV** and **SPI = EV ÷ PV** — the schedule side of Earned Value. Replaced wholesale via `PUT /twin/baseline` (audited `twin.set_baseline`); see [[ADR-030-Earned-Value]].

## Relationships
Org → Users/Projects; Project → ModelVersions/BOQs; ModelVersion → Elements → ElementQuantities;
ClassificationSystem → Codes (hierarchical) and → BOQs; BOQ → BoqItems (hierarchical) →
BoqItemElement → Element. All FKs `ON DELETE` chosen per lifecycle (e.g. `RESTRICT` on finalized
BOQs; `CASCADE` from model_version → element/quantity on re-parse).

## Indexes
- FK columns indexed by default. Plus:
- `element (model_version_id, ifc_type)` — grouped quantity review.
- `element (ifc_guid)` and unique `(model_version_id, ifc_guid)`.
- `element_quantity (element_id)`.
- `boq_item (boq_id, parent_id, sort_order)`.
- `audit_log (entity_type, entity_id)`, `audit_log (org_id, at)`.
- `model_version (project_id, status)`.
- GIN index on `element.properties` (jsonb) for property filtering.
- `stock_move (seq)`, `stock_move (item_id)`, `stock_move (warehouse_id)` — ledger replay is ordered by `seq`; on-hand/valuation filter by item and warehouse.

## Constraints
- Enums enforced via Postgres enum types or `CHECK`.
- Unique: `organization.slug`, `user(org_id,email)`, `project(org_id,code)`, `model_version(project_id,version_no)`, `element(model_version_id,ifc_guid)`, `classification_code(system_id,code)`.
- `CHECK (quantity >= 0)`, `CHECK (rate IS NULL OR rate >= 0)`.
- `CHECK (is_overridden = false OR override_reason IS NOT NULL)` — overrides require a reason.
- FK `NOT NULL` on ownership columns (`org_id`, `project_id`, …).

## Migration Notes
- **Alembic** autogenerate + hand-review; one migration per logical change; never edit applied migrations.
- Re-parsing a `model_version` deletes its `element`/`element_quantity` rows and repopulates (within a transaction); BOQs reference a frozen `model_version`, so finalized BOQs are unaffected.
- Money/quantity always `numeric` (never float). Timestamps `timestamptz` in UTC.
- Seed migration: default `classification_system` + a starter `admin` user (credentials via env on first boot).

## Related
- [[System Architecture]] · [[API Specification]] · [[Security Architecture]] · [[ADR-003-PostgreSQL-Database]]
