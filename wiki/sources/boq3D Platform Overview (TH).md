---
type: source
title: "boq3D Platform Overview (TH)"
source_file: "raw/boq3D Platform Overview (TH).md"
source_type: internal-doc
author: "Claude (generated at owner's request)"
date_published: 2026-06-08
date_ingested: 2026-06-08
confidence: high
tags: [overview, architecture, construction-ai, milestone-1, milestone-2, thai]
---

# boq3D Platform Overview (TH)

> [!note] Source note
> A Thai-language, end-to-end description of the **implemented** platform (Milestones 1 + 2),
> generated at the owner's request and saved at `raw/boq3D Platform Overview (TH).md`. High
> confidence: it describes the actual, verified codebase — cross-checked against the architecture
> pages and ADRs below.

## Summary
The **AI-Native Construction Platform** (boq3D): upload a BIM model (IFC) → auto-extract quantities
→ classify (UniFormat) → produce a **BOQ** → price it → get a costed estimate, with an in-browser
3D viewer. Built on **Clean Architecture + DDD** (domain / application / infrastructure /
presentation; ports & adapters) across bounded contexts (identity, projects, models, takeoff,
classification, boq, pricing). **Milestones 1 (IFC→[[Quantity Takeoff]]→[[BOQ]]) and 2
([[Cost Estimation]]) are delivered**; roadmap continues to Cost Control → Procurement → ERP →
[[Digital Twin]] → [[AI Agents]].

## Key Takeaways
- **Stack:** FastAPI · PostgreSQL (asyncpg) · Arq+Redis · [[IfcOpenShell]] · JWT+Argon2 RBAC ·
  React+Vite+Tailwind · three.js + web-ifc. Deployed via Docker Compose ([[Deployment Architecture]]).
- **Ingest pipeline:** upload `.ifc` → store → Arq worker parses with IfcOpenShell → elements +
  base quantities (SI-normalized); **feature/void elements (IfcOpeningElement) are excluded**.
- **BOQ is a frozen document** ([[ADR-013-BOQ-Document-Model]]): denormalized snapshot, optimistic
  lock (`row_version`), audited override/finalize/delete, XLSX/CSV export.
- **Cost (M2):** reusable org **rate cards** → applied (snapshotted) onto BOQ items; BOQ-level
  markup (overhead/profit/contingency) compounds to a grand total ([[ADR-015-Cost-Estimation-Model]]).
- **Auth:** access token 15 min + rotating refresh 14 d; the SPA auto-refreshes on 401.
- **Quality gate per feature:** ruff + mypy + pytest, Alembic up/down on SQLite + PostgreSQL,
  tsc + Vitest + build, and real-browser e2e.

## Important Claims
- Currency is **per-project** (single-currency); a rate card must match the BOQ currency to apply.
- Unmapped IFC types fall to an `UNCLASSIFIED` bucket by design (nothing is dropped).
- The 3D viewer parses IFC **client-side** (web-ifc/WASM); server quantities remain authoritative
  ([[ADR-016-Client-Side-IFC-Viewer]]).
- The platform is the engineering subject of the [[Implementation Plan]] and [[ADR-001-Clean-Architecture-DDD|ADRs 001–016]].

## Related Concepts
- [[BOQ]] · [[Quantity Takeoff]] · [[Cost Estimation]] · [[IFC]] · [[BIM]] · [[Uniformat]]

## Related Entities
- [[IfcOpenShell]] · [[IFC.js]] · [[FastAPI]] · [[PostgreSQL]] · [[React]] · [[Three.js]] · [[web-ifc]]

## Sources
- `raw/boq3D Platform Overview (TH).md` (this page summarizes it)
- Cross-references: [[System Architecture]] · [[Deployment Architecture]] · [[Database Schema]] · [[API Specification]] · [[Implementation Plan]]
