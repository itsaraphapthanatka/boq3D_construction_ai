---
type: overview
summary: "Home page and evolving synthesis for the construction-AI knowledge vault."
keywords: [construction ai, bim, ifc, boq, quantity takeoff, cost, erp, digital twin]
domain: construction-ai
importance: high
updated: 2026-06-10
tags: [overview, home]
---

# Overview

The home page and evolving synthesis for this vault. Start here.

## Purpose
A **construction-AI knowledge operating system** (per `CLAUDE.md`). Scope spans **BIM, IFC, BOQ /
[[Quantity Takeoff]], Cost Estimation & Control, Construction ERP, Procurement, Inventory, Project
Management, [[AI Agents]], [[AI Vision QC]], and [[Digital Twin]]**. Sources go in `raw/`; this
wiki is compiled and maintained on top of them via the [[Wiki Operations]] workflow. It also doubles
as the engineering knowledge base for the system being built (architecture / database / api / adr).

## Current thesis
No external domain sources ingested yet, so there is **no sourced market thesis** — domain stubs
([[BIM]], [[IFC]], [[BOQ]], [[Quantity Takeoff]]) are flagged unsourced pending real material.

What **is** established is the **engineering blueprint for Milestone 1 — the IFC→BOQ takeoff core**
(the project's own design decisions, a valid knowledge input): see
[[Requirements - IFC to BOQ Takeoff]], [[System Architecture]], [[Database Schema]],
[[API Specification]], [[Implementation Plan]], and [[ADR-001-Clean-Architecture-DDD|ADRs 001–012]] (stack approved 2026-06-07).
**Milestones 1 and 2 are delivered end to end** (CLAUDE.md §27). The `backend/` service
(Clean Architecture, JWT + RBAC, async PostgreSQL + Alembic, Docker + CI) provides the
IFC → [[Quantity Takeoff]] → [[BOQ]] pipeline (Arq + [[IfcOpenShell]] extraction; UniFormat
classification; BOQ generate/override/audit/finalize/delete/export) **plus [[Cost Estimation]]**
(reusable rate cards applied onto BOQ items; overhead/profit/contingency markup → cost roll-up).
The `frontend/` React SPA (Vite + Tailwind + shadcn-style + TanStack Query) drives the whole
commercial-lead workflow in the browser, including a **client-side IFC 3D viewer** (web-ifc + three.js).
Deployed via Docker Compose — `docker compose up` serves the product at `http://localhost:8080`.
For the full end-to-end picture see [[boq3D Platform Overview (TH)]]; build history in `log.md`.
**Delivered:** **Milestone 3 — Cost Control** (M3.1–M3.5, [[ADR-018-Cost-Control-Model]]). The
`cost_control` context turns a priced BOQ into a living cost report: a budget **baselined from any BOQ**
(L/M/E split), then **variations** (approved change orders → revised budget), **commitments (PO)**, and
**actual cost entries** tracked against it — producing **budget → revised → committed → actual →
forecast (EAC) → variance**, every figure split by labor/material/equipment.

**Delivered:** **Milestone 4 — Procurement** (M4.1–M4.5, [[ADR-019-Procurement-Model]]) — full
source-to-pay reusing the Commitment as the PO: **Supplier master → RFQ → supplier quotes → award → PO →
goods receipt → supplier invoice**, and an **approved invoice posts the actual cost to Cost Control**
(allocated across the PO's lines), closing the loop M4 → M3.

**Delivered:** **Milestone 5 — Construction ERP** (§32). Began with multi-warehouse **Inventory**
([[ADR-020-Inventory-Model]], M5.1–M5.3): org-level **item + warehouse masters**, an immutable
`stock_move` ledger (receipt/issue/adjustment/transfer) replayed into **on-hand per (item, warehouse)**
and **per-item moving-average value**, plus **goods-receipt auto stock-in** (a GRN naming item/qty/
warehouse auto-posts a `receipt` move, closing **M4 → M5**). Then extended with four ERP modules:
**material issue → cost** ([[ADR-026-Material-Issue-To-Cost]] — issuing stock to a budget line books a
material actual at moving-avg, closing purchase→stock→consume→cost), **accounts-payable payments +
retention release** ([[ADR-027-AP-Payments]] — derive paid/outstanding/fully-paid), **subcontract
progress claims / เบิกงวดงาน** ([[ADR-028-Subcontract-Progress-Claims]] — %-of-contract periodic billing
with cumulative-% tracking + retention, approval posts the period gross), and a read-only **portfolio
dashboard** ([[ADR-029-Portfolio-Dashboard]] — org rollup: cost, [[Inventory]] value, AP outstanding).
The procurement UI was also reorganized by [[Segregation of Duties]] ([[ADR-025-Procurement-IA-Segregation-of-Duties]]):
P2P documents (PO/GRN/invoice) live in the Procurement module; **maker-checker** enforces that the
recorder of an invoice can't approve it. See [[Purchase To Pay]] · [[Cost Control]] · [[Procurement]].

**Delivered:** **Milestone 6 — Digital Twin** (§32, [[ADR-021-Digital-Twin-Model]]) — complete
(M6.1–M6.3) — a live overlay on the IFC model linking **geometry → progress → quality**: a `twin`
context with **Zones** derived from IFC storeys (per-zone % complete + derived status), a **QC Issues**
register (defects pinned to a zone and/or element), a project roll-up, a **Twin dashboard** page; a
**3D heatmap** coloring the web-ifc viewer by zone progress (gray → amber → green) with **red flagging
open-issue elements**, recoloured live by GlobalId; and **progress snapshots → an actual S-curve** over
time. Scope (user-chosen): progress + QC, zones from storeys, with the heatmap. **Full Earned Value
Management** is now delivered ([[ADR-030-Earned-Value]]): the **cost** side (twin progress × budget =
**EV** vs actual → **CV / CPI**) plus the **schedule** side — a user-editable **planned-progress
baseline** (the planned S-curve) gives **Planned Value**, yielding **SV = EV − PV** and **SPI = EV ÷ PV**.
The Twin page shows all seven metrics, a baseline editor, and a planned-vs-actual S-curve overlay
(gracefully degrading to the cost side when no baseline is set).

**In progress:** **Milestone 7 — AI Agent Workforce** (§32, [[ADR-022-AI-Agent-Workforce]]).
**M7.1 delivered**: a deterministic **attention feed** — specialized agents (cost overruns, open
critical/high QC issues, supplier invoices awaiting approval, stalled zones) analyze the M1–M6 data and
emit ranked `Insight`s, surfaced as an **Attention card** on the project page (each links to where to
act). **M7.2 delivered**: a **project assistant** behind a provider-agnostic `LlmPort` (**OpenAI**
adapter by default; Gemini also supported) that answers questions **grounded in live project data**
(twin summary + cost reports + attention feed) — context-assembly RAG; the key comes from
`BOQ_LLM_API_KEY` (env) and the UI degrades gracefully to "not configured" when unset. Scope
(user-chosen): feed first, copilot next; provider selectable via `BOQ_LLM_PROVIDER` (default OpenAI,
`gpt-4o-mini`). **Next: M7.3 — vector RAG over the knowledge vault** (Qdrant + embeddings).

## Map of the wiki
- **Methodology** — [[LLM Wiki]] · [[Compiled Knowledge vs RAG]] · [[Three-Layer Architecture]] · [[Wiki Operations]]
- **Tools** — [[Obsidian]] · [[Dataview]] · [[qmd]]
- **Domain** — [[Cost Estimation]] *(sourced)* · [[BIM]] · [[IFC]] · [[BOQ]] · [[Quantity Takeoff]] · [[Uniformat]] *(stubs, awaiting external sourced material)*
- **Knowledge debt** — [[Open Questions]]
- **Engineering — Milestone 1 (IFC→BOQ)** — [[Requirements - IFC to BOQ Takeoff|Requirements]] · [[System Architecture]] · [[Security Architecture]] · [[Deployment Architecture]] · [[Database Schema]] · [[API Specification]] · [[Implementation Plan]] · [[ADR-001-Clean-Architecture-DDD|ADRs]]
- **Stack** — [[IfcOpenShell]] · [[IFC.js]] · [[FastAPI]] · [[PostgreSQL]] · [[Qdrant]] · [[React]] · [[Three.js]] · [[web-ifc]]
- **Navigation** — `index.md` · `log.md` · `CLAUDE.md`

## Next sources to find
See [[Open Questions]] for the live research queue (BOQ tooling, IFC→quantity extraction,
classification standards, automated takeoff accuracy, vendors).

> Drop a source into `raw/` and say "ingest this" to start filling the thesis.

## Sources
- [[LLM Wiki]] — the methodology this vault runs on
- [[boq3D Platform Overview (TH)]] — end-to-end description of the implemented platform (Milestones 1–6 + M7 in progress)
