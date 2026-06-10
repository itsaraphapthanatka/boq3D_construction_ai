# Index

Content catalog of the wiki. Read this first when answering a question, then drill into pages.
Updated on every ingest. Conventions: see CLAUDE.md.

## Overview
- [[Overview]] — purpose, current thesis, map, and next sources for this vault

## Sources (2)
- [[LLM Wiki]] — methodology this vault runs on: LLM-maintained personal knowledge bases · 2026-06-07
- [[boq3D Platform Overview (TH)]] — end-to-end description of the implemented platform (M1 + M2) · 2026-06-08

## Concepts (19)
- [[Compiled Knowledge vs RAG]] — compile knowledge once into a maintained wiki vs. retrieve chunks per query
- [[Three-Layer Architecture]] — immutable `raw/` · LLM-owned `wiki/` · `CLAUDE.md` schema
- [[Wiki Operations]] — the Ingest / Query / Lint workflows
- [[Open Questions]] — knowledge-debt register: unknowns, gaps, assumptions, contradictions
- [[BIM]] — Building Information Modeling; data backbone for automated takeoff *(stub, unsourced)*
- [[IFC]] — Industry Foundation Classes; open BIM schema, the takeoff input *(stub, unsourced)*
- [[BOQ]] — Bill of Quantities; the primary M1 output *(stub, unsourced)*
- [[Quantity Takeoff]] — deriving measured quantities from a model; the core compute step *(stub, unsourced)*
- [[Uniformat]] — elemental classification; the chosen BOQ taxonomy + custom mapping *(stub, unsourced)*
- [[Cost Estimation]] — pricing a BOQ: unit rates (rate cards) + markup roll-up *(Milestone 2)*
- [[Purchase To Pay]] — the PR→RFQ→PO→goods receipt→invoice→payment chain; Thai documents + AP rules (WHT/VAT/retention) *(Milestone 4–5)*
- [[Segregation of Duties]] — internal-control principle behind the procurement IA + RBAC; Thai departmental ownership *(Milestone 4–5)*
- [[Cost Control]] — budget (from a priced BOQ) vs committed/actual/forecast/variance, L/M/E split; the M3 bounded context *(Milestone 3)*
- [[Procurement]] — source-to-pay: supplier master, RFQ→quote→award, PO (=commitment), goods receipt, 3-way-matched invoice *(Milestone 4)*
- [[Inventory]] — multi-warehouse stock: item/warehouse masters, stock-move ledger (derive-by-replay), moving-average valuation, goods-receipt auto stock-in *(Milestone 5)*
- [[Digital Twin]] — live model: zones from IFC storeys, per-zone progress, QC issues, 3D heatmap, S-curve *(Milestone 6)*
- [[AI Agents]] — deterministic attention feed (cost/quality/procurement/schedule) + LLM RAG copilot *(Milestone 7)*
- [[RAG]] — retrieval-augmented generation; assistant grounded in live project data; Qdrant provisioned *(Milestone 7)*
- [[AI Vision QC]] — computer-vision defect/progress detection feeding the Digital Twin *(planned, §3)*

## Entities (16)
- [[Obsidian]] — local-first markdown app; the human's reader for this vault
- [[Dataview]] — Obsidian plugin querying page frontmatter; powers dynamic tables/views
- [[qmd]] — on-device hybrid search over markdown; optional upgrade as the wiki grows
- [[IfcOpenShell]] — server-side IFC parser / quantity engine (Python)
- [[IFC.js]] — client-side IFC viewer (JS/WASM)
- [[FastAPI]] — async Python web framework; the backend REST API *(tool)*
- [[PostgreSQL]] — relational database (async SQLAlchemy + Alembic) *(tool)*
- [[Qdrant]] — vector DB provisioned for future AI/RAG; not yet used *(tool)*
- [[React]] — frontend SPA library (Vite + Tailwind + TanStack Query) *(tool)*
- [[Three.js]] — WebGL 3D library; renders the IFC viewer *(tool)*
- [[web-ifc]] — WASM IFC parser in the browser (for the 3D viewer) *(tool)*
- [[Supplier]] — org-level vendor master; the party POs/quotes/invoices reference; global across projects *(master)*
- [[Purchase Order]] — PO / subcontract = the Cost Control Commitment; issued ⇒ committed cost *(document)*
- [[Goods Receipt]] — delivery against a PO; receiving leg of the 3-way match; auto stock-in *(document)*
- [[Supplier Invoice]] — vendor bill, 3-way matched; approval posts a Cost Control actual *(document)*
- [[Variation Order]] — approved change order that revises the budget baseline (QS/PM) *(document)*

## Architecture (6)
- [[Requirements - IFC to BOQ Takeoff]] — confirmed Step-1 requirements for Milestone 1
- [[System Architecture]] — components, Clean Architecture/DDD layering, data flow
- [[Security Architecture]] — authn/authz, validation, rate limiting, audit, secrets
- [[Deployment Architecture]] — Docker Compose topology, health checks, scaling path
- [[Implementation Plan]] — phased delivery with complexity/risk/dependencies + build status
- [[Design System]] — the enterprise UI language (tokens, sidebar shell, light/dark) — see [[ADR-023-Frontend-Design-System]]

## Database (1)
- [[Database Schema]] — PostgreSQL ERD, tables, indexes, constraints, audit, migrations

## API (1)
- [[API Specification]] — REST `/api/v1` endpoints, models, errors, auth

## ADRs (30)
- [[ADR-001-Clean-Architecture-DDD]] — layered Clean Architecture + DDD *(Accepted)*
- [[ADR-002-FastAPI-Backend]] — FastAPI/Python backend *(Accepted)*
- [[ADR-003-PostgreSQL-Database]] — PostgreSQL + SQLAlchemy/Alembic *(Accepted)*
- [[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]] — IfcOpenShell (server) + IFC.js (client) *(Accepted)*
- [[ADR-005-Async-Processing-Arq-Redis]] — Arq + Redis async job queue *(Accepted)*
- [[ADR-006-Qdrant-Vector-Store]] — Qdrant provisioned for future AI/RAG *(Accepted)*
- [[ADR-007-React-Frontend]] — React + TS + TailwindCSS + shadcn/ui *(Accepted)*
- [[ADR-008-Self-Hosted-Docker-Deployment]] — Docker Compose, single instance *(Accepted)*
- [[ADR-009-File-Storage-Abstraction]] — storage port; local now, S3/MinIO-ready *(Accepted)*
- [[ADR-010-JWT-RBAC-Auth]] — JWT + RBAC, org-scoped *(Accepted)*
- [[ADR-011-Monorepo-Layout]] — code + wiki in one monorepo (`backend/`, compose) *(Accepted)*
- [[ADR-012-Classification-Uniformat]] — UniFormat elemental classification + custom mapping *(Accepted)*
- [[ADR-013-BOQ-Document-Model]] — BOQ as an audited, optimistic-locked document snapshot *(Accepted)*
- [[ADR-014-Frontend-Container-Nginx-Proxy]] — SPA as an Nginx image; same-origin `/api` proxy (no CORS) *(Accepted)*
- [[ADR-015-Cost-Estimation-Model]] — reusable rate library, snapshot pricing, BOQ markup roll-up *(Accepted)*
- [[ADR-016-Client-Side-IFC-Viewer]] — in-browser IFC 3D viewer (web-ifc + three.js), lazy-loaded *(Accepted)*
- [[ADR-017-Built-Up-Rates]] — rate-card lines carry an optional labor/material/equipment breakdown (rate = L+M+E) *(Accepted)*
- [[ADR-018-Cost-Control-Model]] — Cost Control bounded context: budget baselined from any BOQ + commitments/actuals/variations, L/M/E variance *(Accepted)*
- [[ADR-019-Procurement-Model]] — Procurement: org Supplier master, RFQ→Quote→award sourcing, Commitment-as-PO, goods receipts + invoices (3-way match) → Cost Control actuals *(Accepted)*
- [[ADR-020-Inventory-Model]] — ERP Inventory: item + warehouse masters, stock-move ledger, moving-average valuation, goods-receipt auto stock-in *(Accepted)*
- [[ADR-021-Digital-Twin-Model]] — Digital Twin: zones from IFC storeys, per-zone progress, QC issues pinned to zones/elements, project roll-up, 3D heatmap *(Accepted)*
- [[ADR-022-AI-Agent-Workforce]] — AI Agent Workforce: deterministic attention feed (cost/quality/procurement/schedule agents) first, LLM RAG copilot next *(Accepted)*
- [[ADR-023-Frontend-Design-System]] — Frontend design system: left-sidebar shell, light+dark tokens (cool-gray + indigo), Inter, density; applied via shadcn primitives *(Accepted)*
- [[ADR-024-Internationalization]] — Frontend i18n: dependency-free EN/Thai switcher (context + t() over a message dictionary), persisted; shell + entry pages translated, extended incrementally *(Accepted)*
- [[ADR-025-Procurement-IA-Segregation-of-Duties]] — Split P2P docs (PO/GRN/Supplier Invoice) out of the Cost Control page into Procurement (sourcing→PO→receiving→AP); VO stays in Cost Control; mirrors Thai segregation of duties *(Accepted — Phases 1/2/3a + 3b maker-checker done; dept role enum deferred)*
- [[ADR-026-Material-Issue-To-Cost]] — issue stock to a budget line → consumes inventory at moving-avg + books a material Cost Control actual (purchase→stock→consume→cost); reuses ledger, no new table *(Accepted, M5)*
- [[ADR-027-AP-Payments]] — accounts-payable: record net payment + retention release against approved invoices; derive paid/outstanding/fully-paid; over-payment refused *(Accepted, M5)*
- [[ADR-028-Subcontract-Progress-Claims]] — subcontract เบิกงวดงาน: %-of-contract periodic billing, cumulative-% tracking + retention; approval posts the period gross as a cost actual *(Accepted, M5)*
- [[ADR-029-Portfolio-Dashboard]] — read-only org rollup: project count, cost (budget/committed/actual/variance), inventory value, AP outstanding; composes existing services, no migration *(Accepted, M5)*
- [[ADR-030-Earned-Value]] — Earned Value (cost): twin progress × budget = EV vs actual → CV/CPI on the Twin; the deferred M6 piece; schedule (SV/SPI) needs a planned baseline (deferred) *(Accepted, M6)*

## Implementation (code)
- `backend/` — FastAPI service. **Phases 0–2 complete & verified** (Milestone 1 backend: IFC → Quantity Takeoff → BOQ): Clean Architecture/DDD, JWT + RBAC, async PostgreSQL + Alembic (0001–0020), project CRUD, IFC upload + local storage (ADR-009), Arq + IfcOpenShell parse pipeline, UniFormat classification + BOQ generation/override/audit/finalize/export. Since extended with **Cost Estimation** (M2 — rate cards + markup), **built-up L/M/E rates** (M3.1), the full **Cost Control** context (M3 — budget baselined from any BOQ + variations / commitments / actuals → forecast & variance, all split L/M/E), **Procurement** (M4 — supplier master, RFQ → quotes → award → PO → goods receipt → supplier invoice → posts actuals to Cost Control), **Inventory** (M5 complete — multi-warehouse item/warehouse masters + a stock-move ledger replayed into on-hand & moving-average valuation, and goods-receipt auto stock-in linking M4 → M5), and a **Digital Twin** (M6 complete — zones from IFC storeys with per-zone progress + a QC-issue register + project roll-up, a 3D heatmap coloring the web-ifc viewer by zone progress with red flagging open-issue elements, and progress snapshots → an actual S-curve), and an **AI Agent Workforce** (M7.1 — a deterministic cross-domain attention feed where cost/quality/procurement/schedule agents surface ranked insights; M7.2 — a Gemini-backed project assistant grounded in live project data behind a provider-agnostic `LlmPort`, graceful when no key is set). `ruff` + `mypy` clean, **133/133 pytest**, migrations verified on SQLite + PostgreSQL. See `backend/README.md`.
- `frontend/` — React + TS + Vite SPA (Tailwind + shadcn-style + TanStack Query). **Phase 3+ delivered**: login, projects, IFC upload, elements/quantities, BOQ generate/override/finalize/export, Rate Library (built-up L/M/E rates), BOQ pricing + L/M/E roll-up, Cost Control (baseline + report + actuals/commitments/variations/goods-receipts/invoices), and Procurement (Suppliers, RFQs + quotes/award), plus the client-side **IFC.js 3D viewer** ([[ADR-016-Client-Side-IFC-Viewer]]). `tsc` clean, **6/6 Vitest**, `vite build` OK. **Containerized** (Nginx, same-origin `/api` proxy — [[ADR-014-Frontend-Container-Nginx-Proxy]]). See `frontend/README.md`.
- `docker-compose.yml` — single-host topology: **frontend** (Nginx `:8080`, [[ADR-014-Frontend-Container-Nginx-Proxy]]) + api + **worker** + postgres + redis + qdrant. `docker compose up` serves the whole product at http://localhost:8080; a TLS reverse-proxy for public exposure is the remaining add.
- `.github/workflows/ci.yml` — lint, type-check, tests, and PostgreSQL migration validation.

---
*`wiki/bim/` and `wiki/ai/` await content as domain sources / AI-phase work arrive.*
