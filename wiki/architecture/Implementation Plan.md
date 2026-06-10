---
type: architecture
summary: "Phased delivery plan for the IFC→BOQ core with complexity, risks, and dependencies per phase."
updated: 2026-06-07
tags: [architecture, plan, roadmap, milestone-1]
---

# Implementation Plan

Delivery plan for [[Requirements - IFC to BOQ Takeoff|Milestone 1]]. Phases are sequential;
each ends in a deployable, tested increment. Complexity is relative (S/M/L/XL).

## Build status
- **2026-06-07 — Phase 0 COMPLETE** (`backend/`), foundation + auth + persistence:
  - Clean Architecture / DDD skeleton, env config, structured JSON logging, request-id + Prometheus metrics, RFC 7807 errors, liveness + DB-checked readiness.
  - **Identity context:** Organization / User / RefreshToken (async SQLAlchemy 2.0), Argon2id hashing, JWT access + rotating/revocable refresh, RBAC. Endpoints: `/api/v1/auth/{login,refresh,logout,me}` and `/api/v1/users` (admin). See [[ADR-010-JWT-RBAC-Auth]].
  - **PostgreSQL** (asyncpg) + **Alembic** migration `0001`; portable SQLite for tests.
  - Multi-stage Dockerfile (migrate-then-serve), `docker-compose.yml` (api+postgres+redis+qdrant), **GitHub Actions CI**.
  - **Verified:** `ruff` clean · **19/19 pytest** (Python 3.14) · `alembic upgrade`/`downgrade` on **SQLite and real PostgreSQL**.
- **2026-06-08 — Phase 1 COMPLETE** (`backend/`), IFC → elements/quantities:
  - **Projects** CRUD (org-scoped) and **IFC upload** API (extension/header validation, sha256, per-project versioning).
  - **Local file storage** behind `StoragePort` ([[ADR-009-File-Storage-Abstraction]]) — S3/MinIO-swappable, no domain change.
  - **Arq worker** + **IfcOpenShell** parse pipeline: element extraction, instance **base-quantity** extraction, SI unit normalization, element/quantity persistence; status `uploaded→parsing→ready/failed`.
  - Migration `0002` (project, model_version, element, element_quantity; JSONB + GIN on PostgreSQL).
  - **Verified:** ruff + mypy clean · **30/30 pytest** (incl. a real IFC parse → persistence) · migrations on SQLite + PostgreSQL.
  - *Deferred (documented):* geometric derivation of missing quantities (geometry engine), model-version diff endpoint, `.ifczip` input.
- **2026-06-08 — Phase 2 COMPLETE** (`backend/`), Classification + BOQ — **Milestone 1 backend done**:
  - UniFormat classification (seeded subset) + custom IFC→code mapping; `GET /classification-systems[/{id}/codes]`.
  - BOQ **generation** (aggregate element quantities by code × kind × unit, `UNCLASSIFIED` fallback, element traceability), **override** (mandatory reason + optimistic lock + append-only `audit_log`), **finalize** (lock), **export** (XLSX/CSV). Document model: [[ADR-013-BOQ-Document-Model]].
  - Migration `0003` (classification + boq + audit tables).
  - **Verified:** ruff + mypy clean (61 files) · **36/36 pytest** (incl. full generate→override→audit→finalize→export on a real parsed model) · migrations on SQLite + PostgreSQL.
- **2026-06-08 — Phase 3 (frontend) delivered** (`frontend/`): React + TS + Vite + Tailwind + shadcn-style UI + TanStack Query ([[ADR-007-React-Frontend]]). Commercial-lead workflow: login (JWT), projects (list/create), IFC upload + model status (auto-poll) + elements/quantities, BOQ **generate → override** (reason + optimistic lock) **→ finalize → export** (XLSX/CSV).
  - **Verified:** `tsc -b` (strict) clean · **3/3 Vitest** (API client + render) · `vite build` succeeds.
  - *Deferred (documented):* live **IFC.js 3D viewer** (WASM, browser-only — placeholder panel for now); containerized same-origin deploy (frontend Nginx image + reverse-proxy); ESLint.
- **Next:** wire the IFC.js viewer + the frontend container/reverse-proxy, or **Milestone 2 (Cost Estimation)** — rates/pricing on BOQ items.

## Phase 0 — Foundation & scaffolding
**Goal:** runnable skeleton, no domain features. **Complexity:** M.
- Clean Architecture project layout ([[ADR-001-Clean-Architecture-DDD]]); `domain/application/infrastructure/presentation`.
- `docker-compose.yml`: api, worker, postgres, redis, qdrant, frontend, reverse-proxy ([[Deployment Architecture]]).
- Config (env), structured logging, `/health` + `/health/ready`, Prometheus `/metrics`.
- Alembic baseline; CI (lint, type-check, test); `.env.example`.
- **Auth foundation:** user model, Argon2 hashing, JWT access/refresh, RBAC dependency ([[ADR-010-JWT-RBAC-Auth]]).
- **Risks:** low. **Deps:** none.
- **Tests:** auth unit + API (login/refresh/RBAC allow-deny matrix).

## Phase 1 — Model upload & async extraction
**Goal:** upload an IFC → elements + quantities persisted. **Complexity:** L.
- Projects CRUD; model upload (validation, storage port — [[ADR-009-File-Storage-Abstraction]]).
- Arq + Redis wiring ([[ADR-005-Async-Processing-Arq-Redis]]); CPU-bound IfcOpenShell offloaded to an executor; status lifecycle `uploaded→parsing→ready/failed` + retry.
- **IfcOpenShell adapter** ([[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]]): iterate elements, read BaseQuantities, derive missing quantities from geometry, normalize units to SI.
- Element + quantity APIs (paginated, filterable); SSE status stream.
- **Risks:** high — IFC export variance, large-file memory/time. **Mitigation:** derived-quantity fallback, streamed iteration, memory caps, golden-file fixtures from multiple authoring tools.
- **Deps:** Phase 0.
- **Tests:** parser unit tests on sample IFC fixtures (IFC2X3 & IFC4, with/without BaseQuantities); integration (upload→parse→persist); failure/retry paths.

## Phase 2 — BOQ generation, override, audit, export
**Goal:** elements → editable, auditable, exportable BOQ. **Complexity:** L.
- Classification systems + **UniFormat** seed + custom IFC→code mapping ([[ADR-012-Classification-Uniformat]]); BOQ generation (roll up quantities by classification with element traceability).
- BOQ item override with mandatory reason + optimistic locking + append-only `audit_log` ([[Security Architecture]]).
- Finalize (lock); XLSX/CSV export.
- **Risks:** medium — classification mapping ambiguity, rounding/units in totals. **Mitigation:** pluggable systems, canonical units, decimal arithmetic.
- **Deps:** Phase 1.
- **Tests:** generation correctness (sum of element contributions = item quantity), override+audit, finalize lock, export format.

## Phase 3 — Frontend (PM/commercial workflow)
**Goal:** the commercial lead can do the whole flow in the browser. **Complexity:** L.
- React app ([[ADR-007-React-Frontend]]): auth, projects, upload + progress, **[[IFC.js]] 3D viewer**, quantity review, **BOQ editor** (hierarchy, override, traceability drill-down, totals), model-version diff, export.
- **Risks:** medium — IFC.js performance on large models, viewer↔data sync. **Mitigation:** lazy/streamed geometry, server-authoritative quantities.
- **Deps:** Phases 1–2.
- **Tests:** component + e2e (Playwright) of the upload→review→override→export happy path.

## Phase 4 — Later milestones (out of M1 scope)
Cost/pricing engine, procurement, inventory, ERP, **AI classification suggestions** (Qdrant embeddings — [[ADR-006-Qdrant-Vector-Store]]), [[AI Vision QC]]. Qdrant is provisioned in Phase 0 but unused for inference until here.

## Critical path & dependencies
```mermaid
flowchart LR
  P0["Phase 0<br/>Foundation"] --> P1["Phase 1<br/>Upload + Parse"]
  P1 --> P2["Phase 2<br/>BOQ + Audit + Export"]
  P2 --> P3["Phase 3<br/>Frontend"]
  P3 --> P4["Phase 4<br/>AI / Cost / ERP"]
```

## Definition of done (every phase)
Code + **docs updated together** (CLAUDE.md §24) + unit/integration/API tests green + migrations +
health checks + no secrets in code. Then file/update the relevant wiki pages and append [log](../../log.md).

## Related
- [[Requirements - IFC to BOQ Takeoff]] · [[System Architecture]] · [[Database Schema]] · [[API Specification]]
