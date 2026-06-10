---
type: architecture
summary: "System and application architecture for the IFC→BOQ takeoff core: components, Clean Architecture layering, and data flow."
updated: 2026-06-07
tags: [architecture, system, clean-architecture, ddd, data-flow]
---

# System Architecture

Architecture for [[Requirements - IFC to BOQ Takeoff|Milestone 1]]. Style and stack decisions are
recorded as ADRs (see [[ADR-001-Clean-Architecture-DDD]] and siblings).

## System components
```mermaid
flowchart LR
  U["Commercial Lead / PM<br/>React SPA"] -->|"HTTPS /api/v1"| RP["Reverse proxy (TLS)"]
  RP --> API["FastAPI<br/>Presentation + Application"]
  U -. 3D view .-> VIEW[["IFC.js viewer<br/>(in browser)"]]
  API --> PG[("PostgreSQL")]
  API --> RDS[("Redis<br/>queue + cache + rate-limit")]
  API --> OBJ[["Object storage<br/>local volume / S3-ready"]]
  API -->|"enqueue parse job"| RDS
  RDS --> W["Arq worker<br/>IfcOpenShell parser"]
  W --> PG
  W --> OBJ
  API --> QD[("Qdrant<br/>provisioned, future RAG")]
  subgraph Observability
    API --> LOG["Structured logs"]
    W --> LOG
    API --> MET["Prometheus metrics"]
  end
```

- **React SPA** ([[ADR-007-React-Frontend]]) — the PM-facing UI; renders the model with [[IFC.js]] client-side and talks to the REST API.
- **FastAPI** ([[ADR-002-FastAPI-Backend]]) — presentation (routers) + application (use cases) layers; stateless, horizontally scalable.
- **PostgreSQL** ([[ADR-003-PostgreSQL-Database]]) — system of record; see [[Database Schema]].
- **Arq worker + Redis** ([[ADR-005-Async-Processing-Arq-Redis]]) — async IFC parsing; Redis is the Arq queue + cache + rate-limit store.
- **IfcOpenShell** ([[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]]) — **server-side** authoritative element/quantity extraction (distinct from the client-side IFC.js viewer).
- **Object storage** ([[ADR-009-File-Storage-Abstraction]]) — uploaded IFC files; local Docker volume now, S3/MinIO-ready behind a port.
- **Qdrant** ([[ADR-006-Qdrant-Vector-Store]]) — provisioned for future classification-suggestion / semantic search; unused for inference in M1.

## Application architecture (Clean Architecture / DDD)
Four layers, dependencies point inward only ([[ADR-001-Clean-Architecture-DDD]]):

```
presentation/   FastAPI routers, request/response schemas, dependency wiring
application/    use cases (services), DTOs, ports (interfaces), unit-of-work
domain/         entities, value objects, domain services, domain events — no framework imports
infrastructure/ SQLAlchemy repositories, Arq tasks, IfcOpenShell adapter, storage, Qdrant client
```

- **Bounded contexts:** `identity` (users/auth), `projects`, `models` (IFC ingest/parse), `takeoff` (elements/quantities), `boq` (items/overrides/export). Each is a domain module with its own entities and repository ports.
- **Ports & adapters:** domain/application depend on interfaces (`ModelStoragePort`, `IfcParserPort`, `BoqRepository`, …); infrastructure provides implementations. Enables swapping IfcOpenShell, storage, or DB without touching domain logic, and makes unit tests pure.
- **No business logic in controllers** — routers validate input, call an application use case, map the result to a response.

## Primary data flow — upload → BOQ
```mermaid
sequenceDiagram
  participant PM as Commercial Lead
  participant API as FastAPI
  participant S as Storage
  participant Q as Redis/Arq
  participant W as Worker (IfcOpenShell)
  participant DB as PostgreSQL
  PM->>API: POST /projects/{id}/models (IFC upload)
  API->>S: store file (key, sha256)
  API->>DB: ModelVersion(status=UPLOADED)
  API->>Q: enqueue parse(model_version_id)
  API-->>PM: 202 Accepted {model_version_id, status}
  W->>S: fetch IFC
  W->>W: parse elements + base/derived quantities, normalize units
  W->>DB: persist Elements + ElementQuantities
  W->>DB: ModelVersion(status=READY)
  PM->>API: POST /projects/{id}/boqs (model_version + classification)
  API->>DB: generate BoqItems (roll up quantities by classification)
  PM->>API: PATCH /boqs/{id}/items/{itemId} (override + reason)
  API->>DB: update item + append audit_log
  PM->>API: GET /boqs/{id}/export?format=xlsx
```

Status lifecycle for a model version: `UPLOADED → PARSING → READY | FAILED` (with retry). The client
polls `GET /models/{id}` (or subscribes via SSE) for progress.

## Cross-cutting concerns
- **Security** → [[Security Architecture]] (JWT, RBAC, validation, rate limiting, audit, secrets).
- **Deployment** → [[Deployment Architecture]] (Docker Compose topology, health checks, scaling path).
- **Observability** — JSON logs with correlation IDs, Prometheus `/metrics`, liveness `/health` + readiness `/health/ready` (checks DB, Redis, Qdrant, storage).

## Tradeoffs
- **Server-side parse (IfcOpenShell) vs. client-side (IFC.js):** authoritative, repeatable quantities and large-file handling win over browser parsing; IFC.js is kept purely for visualization. ([[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]])
- **Arq/Redis vs. in-process background tasks:** a real queue isolates heavy CPU work, survives restarts, and scales to multiple workers — worth the extra moving part. ([[ADR-005-Async-Processing-Arq-Redis]])
- **Monolithic modular backend vs. microservices:** a modular monolith (clear bounded contexts) is the right call for a single-instance start; contexts can later be extracted to services with minimal churn.

## Related
- [[Requirements - IFC to BOQ Takeoff]] · [[Database Schema]] · [[API Specification]] · [[Security Architecture]] · [[Deployment Architecture]] · [[Implementation Plan]] · [[ADR-011-Monorepo-Layout]]
