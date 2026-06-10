---
type: architecture
summary: "Confirmed Step-1 requirements for Milestone 1 — the IFC → BOQ quantity-takeoff core."
updated: 2026-06-07
tags: [requirements, milestone-1, boq, ifc, takeoff]
---

# Requirements — IFC to BOQ Takeoff (Milestone 1)

Confirmed scope for the first production-grade milestone (decisions captured 2026-06-07; see
[[Implementation Plan]] and the [[ADR-001-Clean-Architecture-DDD|ADRs]]).

## Decisions of record
| Question | Decision |
|---|---|
| First milestone | **IFC → BOQ takeoff core** (upload IFC → extract quantities → structured BOQ) |
| Stack | **FastAPI · PostgreSQL · IFC.js (viewer) · Qdrant · React** |
| Primary user | **PM / commercial lead** |
| Deployment | **Self-hosted Docker, single instance first** (designed to scale out later) |

## Business goals
- Convert an uploaded **[[IFC]] (BIM) model** into an accurate, **auditable** [[BOQ]] with minimal manual effort.
- Give a **commercial lead** traceability from every BOQ quantity back to the model elements that produced it.
- Support **model revisions** — re-parse a new IFC version and show quantity deltas for cost control.
- Be production-grade from day one: secure, observable, tested, documented.

## User roles
- **Commercial Lead / PM** (primary) — creates projects, uploads models, reviews & overrides quantities, classifies, finalizes and exports BOQs.
- **Admin** — manages users and org settings.
- **Viewer** — read-only access to projects/BOQs (reporting).
Role-based access enforced from day one (see [[ADR-010-JWT-RBAC-Auth]]).

## Functional requirements
1. **Auth & users** — login, JWT sessions, RBAC, admin user management.
2. **Projects** — CRUD; a project has a currency and a code.
3. **Model upload** — upload IFC files (IFC2X3 / IFC4), versioned per project; validated and stored.
4. **Async parsing** — server-side extraction of elements (IfcWall, IfcSlab, IfcColumn, IfcBeam, …) and their **base quantities** (areas, volumes, lengths, counts). See [[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]].
5. **Quantity review** — browse elements grouped by type/storey with their quantities; inspect any element.
6. **BOQ generation** — roll up element quantities into BOQ items grouped by a **classification system** ([[Quantity Takeoff|takeoff]] → [[BOQ]]).
7. **Manual override** — edit a BOQ item's quantity/description with a **mandatory reason**, fully audited; original (source) quantity is preserved.
8. **Traceability** — drill from a BOQ item down to the contributing elements.
9. **Revision diff** — compare two model versions and report added/removed/changed quantities.
10. **Export** — XLSX and CSV of a BOQ.
11. **3D viewer** — visualize the model and select elements in-browser via [[IFC.js]].

## Non-functional requirements
- **Scalability** — stateless API + workers; large models (100k+ elements) parsed asynchronously without blocking requests. Single-instance now, horizontally scalable later (see [[Deployment Architecture]]).
- **Security** — see [[Security Architecture]]: authn/authz, input & file validation, rate limiting, audit log, secret management.
- **Auditability** — audit fields on every table + append-only `audit_log`; overrides are never silent (commercial liability). See [[Database Schema]].
- **Observability** — structured JSON logging, request/trace IDs, Prometheus metrics, health/readiness probes.
- **Performance** — paginated APIs, indexed queries, streamed parsing, bounded worker memory.
- **Developer experience** — Clean Architecture (see [[ADR-001-Clean-Architecture-DDD]]), typed models, one-command `docker compose up`, full test suite.

## Risks
| Risk | Mitigation |
|---|---|
| IFC export variance across authoring tools (missing BaseQuantities) | Fall back to **derived** geometric quantities via IfcOpenShell; flag source on each quantity; mark low-confidence. |
| Quantity accuracy → commercial liability | Preserve source vs. overridden values; mandatory override reasons; full audit trail; never silently correct. |
| Large model memory/time | Async worker, streaming iteration, per-job memory limits, status lifecycle + retries. |
| Classification mapping ambiguity | **UniFormat** base + a **custom mapping** layer ([[ADR-012-Classification-Uniformat]]); IFC type→code rules are explicit and overridable; AI suggestions deferred to the Qdrant phase. |
| Unit inconsistency (mm vs m) | Normalize to SI on ingest using the IFC project unit context; store canonical units. |

## Constraints
- Architecture: **SOLID, DRY, Clean Architecture, DDD**; layers Domain / Application / Infrastructure / Presentation; no business logic in controllers.
- API: **REST, versioned `/api/v1`**, RFC 7807 error model.
- Every feature ships with **docs + tests** (unit, integration, API). Code without documentation is incomplete (CLAUDE.md §24).
- Deployment: **Docker Compose**, env-driven config, health checks, secret management.

## Out of scope (later milestones)
Cost rates/pricing engine, procurement, inventory, ERP, AI classification suggestions (Qdrant RAG), and AI Vision QC. Qdrant is provisioned now but not yet used for inference — see [[ADR-006-Qdrant-Vector-Store]].

## Sources
- Project design decisions (this milestone); confirmed with the technical owner 2026-06-07.
- Domain framing: [[BOQ]] · [[Quantity Takeoff]] · [[IFC]] · [[BIM]] *(domain facts pending sourced material — see [[Open Questions]]).*
