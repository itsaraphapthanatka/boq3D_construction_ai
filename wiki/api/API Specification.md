---
type: api
summary: "REST /api/v1 specification for the IFC→BOQ core: auth, projects, models, elements, BOQs, rate cards (cost), classification, export, health."
updated: 2026-06-10
tags: [api, rest, openapi, v1]
---

# API Specification

Versioned REST API for [[Requirements - IFC to BOQ Takeoff|Milestone 1]]. FastAPI auto-publishes
OpenAPI at `/api/v1/openapi.json` and Swagger UI at `/api/v1/docs`.

## Versioning
- Base path **`/api/v1`**. Breaking changes → `/api/v2`; additive changes are non-breaking within a version.
- Media type `application/json`; uploads `multipart/form-data`.

## Conventions
- **Auth:** `Authorization: Bearer <access_jwt>` on all routes except `/auth/login`, `/auth/refresh`, `/health*`.
- **Pagination:** `?limit=&cursor=` (cursor-based); responses wrap data as `{ "items": [...], "next_cursor": "..." }`.
- **Errors:** RFC 7807 `application/problem+json` → `{ "type", "title", "status", "detail", "instance", "errors": [...] }`.
- **Idempotency:** uploads accept an optional `Idempotency-Key` header.
- **Correlation:** every response carries `X-Request-ID`.

## Endpoints
### Auth & identity
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/auth/login` | public | email+password → access+refresh tokens |
| POST | `/auth/refresh` | public | rotate refresh → new access token |
| POST | `/auth/logout` | auth | revoke refresh token |
| GET | `/auth/me` | auth | current user profile |
| GET/POST | `/users` | admin | list / create users |
| PATCH/DELETE | `/users/{id}` | admin | update / deactivate user |

### Projects
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET/POST | `/projects` | viewer / commercial_lead | list / create |
| GET | `/projects/{id}` | viewer | detail |
| PATCH | `/projects/{id}` | commercial_lead | update |

### Models (IFC ingest)
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/projects/{id}/models` | commercial_lead | **multipart** IFC upload → `202` `{model_version_id, status}` |
| GET | `/projects/{id}/models` | viewer | list versions |
| GET | `/models/{id}` | viewer | status + metadata (poll for parse progress) |
| GET | `/models/{id}/file` | viewer | raw IFC bytes (for the in-browser 3D viewer — [[ADR-016-Client-Side-IFC-Viewer]]) |
| GET | `/models/{id}/events` | viewer | **SSE** stream of status transitions |
| GET | `/models/{id}/elements` | viewer | paginated; filters `?ifc_type=&storey=` |
| POST | `/models/{id}/reparse` | commercial_lead | re-run extraction |
| GET | `/models/{id}/diff/{otherId}` | viewer | quantity delta between two versions |

### BOQ
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/projects/{id}/boqs` | commercial_lead | generate from `{model_version_id, classification_system_id}` |
| GET | `/projects/{id}/boqs` | viewer | list |
| GET | `/boqs/{id}` | viewer | header + totals |
| GET | `/boqs/{id}/items` | viewer | paginated, hierarchical |
| PATCH | `/boqs/{id}/items/{itemId}` | commercial_lead | override `quantity`/`description`/`rate` (+ `override_reason`); requires `row_version` |
| GET | `/boqs/{id}/items/{itemId}/elements` | viewer | traceability → contributing elements |
| POST | `/boqs/{id}/apply-rate-card` | commercial_lead | apply a rate card → snapshot rates onto items (currency must match, else `422`) |
| PATCH | `/boqs/{id}/markup` | commercial_lead | set `overhead_pct`/`profit_pct`/`contingency_pct` |
| POST | `/boqs/{id}/finalize` | commercial_lead | draft → final (locks edits) |
| DELETE | `/boqs/{id}` | commercial_lead | delete BOQ + items (audited; allowed for draft or final) |
| GET | `/boqs/{id}/export?format=xlsx\|csv` | viewer | download generated file (incl. cost summary) |

### Rate cards (pricing — Milestone 2)
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET/POST | `/rate-cards` | viewer / commercial_lead | list / create reusable rate cards |
| GET | `/rate-cards/{id}` | viewer | card + its rate lines |
| POST | `/rate-cards/{id}/items` | commercial_lead | bulk add/**upsert** rate lines (keyed by `code`+`unit`) |
| PATCH/DELETE | `/rate-cards/{id}/items/{itemId}` | commercial_lead | update / delete a rate line |

### Cost control (Milestone 3)
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/projects/{id}/cost-controls` | commercial_lead | baseline a budget (snapshot) from a BOQ |
| GET | `/projects/{id}/cost-controls` | viewer | list cost controls in a project |
| GET | `/cost-controls/{id}` | viewer | cost control + cost report + budget lines |
| POST | `/cost-controls/{id}/cost-entries` | commercial_lead | record an actual cost against a budget line |
| POST | `/cost-controls/{id}/material-issues` | commercial_lead | issue stock to a budget line → draws inventory down at moving-avg cost + books a material actual (ADR-026); over-issue → `409` |
| GET | `/cost-controls/{id}/cost-entries` | viewer | list recorded actual costs |
| POST | `/cost-controls/{id}/commitments` | commercial_lead | record a commitment (PO / subcontract) |
| GET | `/cost-controls/{id}/commitments` | viewer | list commitments |
| GET | `/projects/{id}/commitments` | viewer | list all POs across the project's cost controls (project worklist, ADR-025 Phase 2) |
| POST | `/cost-controls/{id}/variations` | commercial_lead | record a variation (change order) |
| GET | `/cost-controls/{id}/variations` | viewer | list variations |

### Procurement (Milestone 4)
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/suppliers` | commercial_lead | create a supplier (org vendor master) |
| GET | `/suppliers` | viewer | list suppliers |
| GET | `/suppliers/{id}` | viewer | a supplier |
| PATCH | `/suppliers/{id}` | commercial_lead | update / archive a supplier |
| POST | `/projects/{id}/rfqs` | commercial_lead | create an RFQ (header) |
| GET | `/projects/{id}/rfqs` | viewer | list RFQs |
| GET | `/rfqs/{id}` | viewer | RFQ + line items |
| POST | `/rfqs/{id}/lines` | commercial_lead | add a line item to an RFQ |
| PATCH | `/rfqs/{id}` | commercial_lead | update RFQ status (draft→sent→closed) |
| POST | `/rfqs/{id}/quotes` | commercial_lead | submit a supplier quote against an RFQ |
| GET | `/rfqs/{id}/quotes` | viewer | list / compare quotes for an RFQ |
| GET | `/quotes/{id}` | viewer | quote + lines |
| POST | `/quotes/{id}/award` | commercial_lead | award a quote (rejects others, closes the RFQ) |
| POST | `/commitments/{id}/goods-receipts` | commercial_lead | record a goods receipt against a PO (optional item/qty/warehouse → auto stock-in, M5.3) |
| GET | `/commitments/{id}/goods-receipts` | viewer | list goods receipts for a PO |
| GET | `/cost-controls/{id}/goods-receipts` | viewer | list goods receipts across a cost control |
| GET | `/projects/{id}/goods-receipts` | viewer | list all goods receipts across the project's cost controls (ADR-025 Phase 2) |
| POST | `/commitments/{id}/supplier-invoices` | commercial_lead | record a supplier invoice against a PO |
| GET | `/cost-controls/{id}/supplier-invoices` | viewer | list supplier invoices |
| GET | `/projects/{id}/supplier-invoices` | viewer | list all supplier invoices across the project's cost controls (ADR-025 Phase 2) |
| POST | `/supplier-invoices/{id}/approve` | commercial_lead | approve → posts a Cost Control actual (3-way match). **Maker-checker (ADR-025 Phase 3b):** the recorder can't approve their own invoice (→ `403`); `admin` exempt |
| POST | `/supplier-invoices/{id}/reject` | commercial_lead | reject an invoice |
| POST | `/supplier-invoices/{id}/payments` | commercial_lead | record a payment (net / retention release) against an approved invoice (ADR-027); only-approved & over-payment → `409` |
| GET | `/supplier-invoices/{id}/payments` | viewer | list payments for an invoice |
| POST | `/commitments/{id}/progress-claims` | commercial_lead | record a subcontract progress claim (งวดงาน); cumulative % must increase & ≤100 → `409` (ADR-028) |
| GET | `/commitments/{id}/progress-claims` | viewer | list a subcontract's progress claims |
| GET | `/projects/{id}/progress-claims` | viewer | list all progress claims across a project's subcontracts |
| POST | `/progress-claims/{id}/approve` | commercial_lead | approve → posts the period gross as a Cost Control actual |
| POST | `/progress-claims/{id}/reject` | commercial_lead | reject a claim |
| GET | `/dashboard` | viewer | org-level portfolio rollup: project count, cost (budget/committed/actual/variance), inventory value, AP outstanding (ADR-029) |
| GET | `/projects/{id}/twin/earned-value` | viewer | Full EVM (ADR-030): cost — EV = progress × budget, CV = EV − AC, CPI; schedule — PV from the baseline S-curve, SV = EV − PV, SPI. `EarnedValueResponse { overall_progress, planned_progress, budget, earned_value, planned_value, actual_cost, cost_variance, schedule_variance, cpi?, spi?, currency }` (PV 0 / SPI null when no baseline) |

### Inventory (Milestone 5)
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST/GET | `/inventory/items` | commercial_lead / viewer | create / list inventory items (material master) |
| PATCH | `/inventory/items/{id}` | commercial_lead | update / archive an item |
| POST/GET | `/inventory/warehouses` | commercial_lead / viewer | create / list warehouses |
| PATCH | `/inventory/warehouses/{id}` | commercial_lead | update / archive a warehouse |
| POST/GET | `/inventory/items/{id}/moves` | commercial_lead / viewer | record a stock move (`receipt`/`issue`/`adjustment`) / list an item's moves |
| POST | `/inventory/transfers` | commercial_lead | transfer stock of an item between two warehouses (returns the out/in move pair) |
| GET | `/inventory/stock` | viewer | on-hand quantity + moving-average valuation per item per warehouse |

*Stock moves (M5.2):* `receipt`/`issue` take a positive magnitude (the service applies the sign);
`adjustment` is a signed correction; `unit_cost` re-weights the per-item moving average on
inbound moves only. `POST /inventory/transfers` rejects equal source/destination (`400`). On-hand and
value are derived by replaying the `stock_move` ledger (per [[ADR-020-Inventory-Model]]); nothing is
stored denormalized.

### Digital Twin (Milestone 6)
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/projects/{id}/twin/zones/sync` | commercial_lead | create zones from the project's IFC storeys (idempotent; preserves progress) |
| GET | `/projects/{id}/twin/zones` | viewer | list zones (name, % complete, derived status) |
| PATCH | `/projects/{id}/twin/zones/{zone_id}` | commercial_lead | set a zone's percent complete (clamped 0–100) |
| POST/GET | `/projects/{id}/twin/issues` | commercial_lead / viewer | raise / list QC issues (pinned to a zone and/or element GUID) |
| PATCH | `/projects/{id}/twin/issues/{issue_id}` | commercial_lead | update an issue (status / severity / text) |
| GET | `/projects/{id}/twin` | viewer | project roll-up: overall % complete + open-issue counts by severity |
| GET | `/projects/{id}/twin/heatmap` | viewer | per-element zone status + open-issue GUIDs, for coloring the 3D model (M6.2) |
| POST | `/projects/{id}/twin/snapshots` | commercial_lead | capture the current overall progress for a date (default today; one/day, upserted) (M6.3) |
| GET | `/projects/{id}/twin/snapshots` | viewer | progress snapshots over time (the actual S-curve) (M6.3) |
| GET | `/projects/{id}/twin/baseline` | viewer | the planned-progress baseline points `[{ id, planned_on, planned_pct }]` (the planned S-curve) (ADR-030) |
| PUT | `/projects/{id}/twin/baseline` | commercial_lead | replace the baseline wholesale `{ points: [{ planned_on, planned_pct(0–100) }] }` → feeds PV/SV/SPI; audited `twin.set_baseline` (ADR-030) |

*Twin (M6.1):* zones are synced from the latest **ready** model version's storeys (NULL → "Unzoned");
zone `status` is derived from `progress_percent`. Issues carry `severity (low|medium|high|critical)`
and `status (open|in_progress|closed)`; the roll-up's `overall_progress` is the mean of zone progress
and `open_by_severity` excludes closed issues (per [[ADR-021-Digital-Twin-Model]]). Mutations are
project-ownership scoped (`404` otherwise). The **heatmap** (M6.2) returns `{model_version_id,
elements:[{guid, zone_name, status, progress}], issue_guids}` keyed by IFC GlobalId; the viewer colors
meshes by status (gray/amber/green) with red overriding for open-issue elements.

### AI Agent Workforce (Milestone 7)
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/projects/{id}/insights` | viewer | cross-domain attention feed — ranked cost / quality / procurement / schedule insights (M7.1) |
| GET | `/projects/{id}/assistant/status` | viewer | whether the LLM assistant is configured (provider + model) (M7.2) |
| POST | `/projects/{id}/assistant/ask` | viewer | ask the project assistant a question grounded in live project data — `503` if no provider key (M7.2) |

*Insights (M7.1):* deterministic agents analyze the existing data and emit `{category, severity,
title, detail, link}`, ranked critical → warning → info. Read-only, derived on demand (no state). The
LLM RAG copilot (M7.2) is a later increment behind an `LlmPort` once a provider key is supplied (per
[[ADR-022-AI-Agent-Workforce]]).

*Assistant (M7.2):* a provider-agnostic `LlmPort` (OpenAI adapter by default — `BOQ_LLM_PROVIDER=openai`,
`gpt-4o-mini`; Gemini also supported) answers questions grounded in a context assembled from live project
data (twin summary + cost reports + attention feed). The key comes from `BOQ_LLM_API_KEY` (env) — never in
the API; when unset, `status.configured = false` and `ask` returns `503`. Vector RAG over the vault
(Qdrant + embeddings) is a later increment.

### Classification & health
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/classification-systems` | viewer | list systems |
| GET | `/classification-systems/{id}/codes` | viewer | hierarchical codes |
| GET | `/health` | public | liveness |
| GET | `/health/ready` | public | readiness (DB, Redis, Qdrant, storage) |
| GET | `/metrics` | internal | Prometheus |

## Request models (selected)
- `LoginRequest { email, password }`
- `ModelUpload (multipart) { file: binary, version_label?: str }`
- `BoqCreate { model_version_id: uuid, classification_system_id: uuid, name: str }`
- `BoqItemUpdate { quantity?: decimal, description?: str, rate?: decimal, override_reason: str, row_version: int }`
- `ApplyRateCard { rate_card_id: uuid }`
- `BoqMarkup { overhead_pct: decimal, profit_pct: decimal, contingency_pct: decimal }`
- `RateCardCreate { name: str, currency: char(3), version: str, source?: str }`
- `RateCardItems { items: [{ classification_code: str, unit?: str, rate?: decimal, labor?: decimal, material?: decimal, equipment?: decimal, description?: str }] }` — supply a flat `rate` **or** an L/M/E breakdown (server stores `rate = labor+material+equipment`); `PATCH .../items/{itemId}` accepts the same optional fields
- `CostControlCreate { boq_id: uuid, name: str }` — baselines a budget by snapshotting the BOQ's priced lines (incl. the L/M/E split)
- `CostEntryCreate { cost_control_line_id: uuid, category: labor|material|equipment|other, amount: decimal, description?: str, occurred_on?: date }`
- `CommitmentCreate { code: str, vendor?: str, status?: draft|issued|closed (default issued), committed_on?: date, lines: [{ cost_control_line_id: uuid, category, amount: decimal, description?: str }] }`
- `VariationCreate { code: str, description?: str, status?: draft|approved|rejected (default approved), approved_on?: date, lines: [{ cost_control_line_id?: uuid (null = new scope), category, amount: decimal (+/-), description?: str }] }`
- `SupplierCreate { code: str, name: str, contact_email?: email, contact_phone?: str }` · `SupplierUpdate { name?, contact_email?, contact_phone?, status?: active|archived }`
- `RfqCreate { code: str, title: str }` · `RfqLineInput { description: str, quantity: decimal, unit: str }` · `RfqStatusUpdate { status: draft|sent|closed }`
- `QuoteCreate { supplier_id: uuid, lines: [{ rfq_line_id: uuid, rate: decimal }] }` — amount per line = RFQ line quantity × rate
- `GoodsReceiptCreate { code: str, amount: decimal, received_on?: date, note?: str, item_id?, quantity?, warehouse_id? }` — the three stock-in fields are all-or-none (`422` otherwise); when set, the GRN posts a `receipt` move at `unit_cost = amount/quantity` (bad item/warehouse → `404`, rolls back).
- `SupplierInvoiceCreate { code: str, amount: decimal, invoice_date?: date, note?: str, withholding_tax_rate?: pct(0–100), retention_rate?: pct(0–100) }` — the two rates are Thai-AP withholding (ADR-025 Phase 3a)
- `ItemCreate { code: str, name: str, unit: str }` · `WarehouseCreate { code: str, name: str }` (+ `*Update { name?, unit?, status?: active|archived }`)

## Response models (selected)
- `TokenResponse { access_token, refresh_token, token_type: "bearer", expires_in }`
- `ModelVersionResponse { id, version_no, status, ifc_schema, element_count, parse_error?, created_at }`
- `ElementResponse { id, ifc_guid, ifc_type, name, storey, quantities: [{ kind, name, value, unit, source }] }`
- `BoqItemResponse { id, parent_id, code, description, unit, source_quantity, quantity, is_overridden, override_reason?, rate?, amount?, labor_rate?, material_rate?, equipment_rate?, row_version }` (the `*_rate` split is set when a built-up rate card is applied; NULL for flat-priced lines)
- `DiffResponse { added: [...], removed: [...], changed: [{ ifc_type, name, field, from, to }] }`
- `BoqDetailResponse { ...boq, overhead_pct, profit_pct, contingency_pct, rate_card_id?, totals: { currency, direct_total, labor_total, material_total, equipment_total, unallocated_total, contingency_amount, overhead_amount, profit_amount, grand_total, priced_item_count, unpriced_item_count } }` (`labor+material+equipment+unallocated == direct_total`; see [[ADR-017-Built-Up-Rates]])
- `RateCardResponse { id, name, currency, version, status, is_default, source?, item_count }` (detail adds `items: [{ id, classification_code, unit?, rate, labor, material, equipment, description? }]`)
- `CostControlResponse { id, project_id, boq_id, name, status, currency, line_count }` — detail (`GET /cost-controls/{id}`) adds `report: { currency, budget: {labor, material, equipment, unallocated, total}, actuals: {...}, committed: {...}, variations: {...}, budget_total, variation_total, revised_budget_total, committed_total, actual_total, remaining_total, forecast_total, variance_total }` and `lines: [{ id, classification_code, description, unit, quantity, budget: {labor, material, equipment, unallocated, total} }]` (see [[ADR-018-Cost-Control-Model]])
- `CostEntryResponse { id, cost_control_line_id, category, description, amount, occurred_on? }`
- `MaterialIssueCreate { cost_control_line_id, item_id, warehouse_id, quantity (>0), occurred_on?, note? }` → `MaterialIssueResponse { cost_entry: CostEntryResponse, item_id, warehouse_id, quantity, unit_cost, amount }` — `unit_cost` is the item's moving-average; `amount = quantity × unit_cost` is the booked actual (ADR-026)
- `CommitmentResponse { id, code, vendor, status, committed_on?, line_count, total }`
- `VariationResponse { id, code, description, status, approved_on?, line_count, total }`
- `SupplierResponse { id, code, name, contact_email?, contact_phone?, status }`
- `RfqResponse { id, project_id, code, title, status, line_count }` (detail adds `lines: [{ id, description, quantity, unit }]`)
- `QuoteResponse { id, rfq_id, supplier_id, supplier_name, status, line_count, total }` (detail adds `lines: [{ id, rfq_line_id, rate, amount }]`)
- `GoodsReceiptResponse { id, commitment_id, commitment_code, code, amount, received_on?, note, item_id?, quantity?, warehouse_id? }`
- `SupplierInvoiceResponse { id, commitment_id, commitment_code, code, amount, status, invoice_date?, note, withholding_tax_rate, retention_rate, withholding_tax_amount, retention_amount, net_payable, created_by?, paid_total, payable_total, outstanding, fully_paid }` — the `*_amount` and `net_payable` are computed (`net_payable = amount − WHT − retention`); only the gross `amount` posts to Cost Control on approval (ADR-025 Phase 3a). `created_by` drives the maker-checker on approval (Phase 3b). `payable_total = amount − WHT`, `outstanding = payable_total − paid_total` (ADR-027)
- `SupplierPaymentCreate { kind: payment|retention_release, amount (>0), paid_on?, note? }` → `SupplierPaymentResponse { id, supplier_invoice_id, kind, amount, paid_on?, note }` (ADR-027)
- `ProgressClaimCreate { period?, cumulative_pct (0–100], retention_rate? }` → `ProgressClaimResponse { id, commitment_id, commitment_code, period, cumulative_pct, gross_amount, retention_rate, retention_amount, net_amount, status, approved_on? }` — `gross_amount = contract × (cumulative_pct − last approved)/100` (ADR-028)
- `ItemResponse { id, code, name, unit, status }` · `WarehouseResponse { id, code, name, status }`

## Error model
Standard problem types: `validation_error (422)`, `unauthorized (401)`, `forbidden (403)`,
`not_found (404)`, `conflict (409 — stale row_version / duplicate)`, `payload_too_large (413)`,
`unsupported_media_type (415)`, `rate_limited (429)`, `internal (500)`. No stack traces or secrets
in payloads.

## Security rules
See [[Security Architecture]]. Every route enforces authn (except public ones) + RBAC; all queries
are org-scoped; overrides/finalize/export are audited; uploads validated & AV-gated; mutating
routes are rate-limited.

## Related
- [[System Architecture]] · [[Database Schema]] · [[Security Architecture]] · [[Implementation Plan]]
