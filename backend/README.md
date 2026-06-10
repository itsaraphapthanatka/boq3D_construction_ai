# BOQ Backend

Backend for the **AI-Native Construction Platform** — Milestone 1: **IFC → Quantity Takeoff → BOQ**.

Design of record lives in the wiki: `../wiki/architecture/`, `../wiki/database/Database Schema.md`,
`../wiki/api/API Specification.md`, and the ADRs in `../wiki/adr/`.

## Status — Phases 0–2 complete (Milestone 1 backend)
- **Foundation:** Clean Architecture/DDD, env config, structured JSON logging, request-id +
  Prometheus metrics, RFC 7807 errors, liveness + DB-checked readiness, OpenAPI.
- **Auth & RBAC:** Argon2id, JWT access + rotating/revocable refresh, roles admin/commercial_lead/viewer.
- **Projects & IFC ingest:** project CRUD; IFC upload (validation, sha256, versioning); local file
  storage behind `StoragePort` (ADR-009); Arq worker + IfcOpenShell parse pipeline (elements + base
  quantities, SI-normalized).
- **Classification & BOQ:** UniFormat (seeded subset) + custom IFC→code mapping; BOQ generation
  (aggregate by code × quantity kind × unit, element traceability), audited + optimistic-locked
  overrides, finalize, and XLSX/CSV export.
- **Persistence:** async SQLAlchemy 2.0 — PostgreSQL (asyncpg) in prod, SQLite for tests;
  Alembic migrations `0001`–`0003`.

## Layout (Clean Architecture)
```
src/boq/
  core/            config, logging, observability, errors
  domain/          identity, projects, models, takeoff, classification, boq
  application/     use cases + ports, per bounded context
  infrastructure/  db, per-context ORM+repos, storage, ifc (IfcOpenShellParser),
                   tasks (Arq queue + worker), security, export (BoqExporter)
  presentation/    routers (health + /api/v1: auth, users, projects, models, classification, boq)
  main.py          create_app() + lifespan (DB, storage, Arq pool, seeds)
alembic/           migrations 0001 identity · 0002 projects/models/takeoff · 0003 classification/boq
tests/             unit + integration (auth, projects, upload, parse pipeline, classification, BOQ)
```

## Quickstart
Requires Python 3.12+ (Docker pins 3.12; verified on 3.14 locally).
```bash
make install && make test     # ruff + mypy clean, 36 tests (SQLite — no Postgres needed)
make run                      # uvicorn at http://127.0.0.1:8000
docker compose up --build     # full stack: api + worker + postgres + redis + qdrant
```

## Key endpoints (`/api/v1`)
| Path | Auth | Purpose |
|------|------|---------|
| `POST /auth/login` · `/refresh` · `/logout` · `GET /auth/me` | mixed | authentication |
| `POST /users` · `GET /users` | admin | user management |
| `POST/GET/GET{id}/PATCH /projects` | viewer+/lead | projects |
| `POST /projects/{id}/models` | lead | upload IFC (202 → async parse) |
| `GET /models/{id}` · `GET /models/{id}/elements` | viewer | model status / extracted elements |
| `GET /classification-systems[/{id}/codes]` | viewer | classification systems + codes |
| `POST /projects/{id}/boqs` | lead | **generate a BOQ** from a model + classification system |
| `GET /boqs/{id}` · `GET /boqs/{id}/items` | viewer | BOQ header / items |
| `PATCH /boqs/{id}/items/{itemId}` | lead | **override** (reason + `row_version`) |
| `GET /boqs/{id}/items/{itemId}/elements` | viewer | traceability → contributing element ids |
| `POST /boqs/{id}/finalize` | lead | lock the BOQ |
| `GET /boqs/{id}/export?format=xlsx\|csv` | viewer | download |

## BOQ pipeline
Generation reads a parsed model's elements, maps each `ifc_type` to a UniFormat code (custom mapping;
unmapped → `UNCLASSIFIED`), aggregates quantities by (code × kind × unit), and records contributing
elements for traceability. Each item keeps a `source_quantity` next to the editable `quantity`.
Overrides require a reason, use optimistic locking, and append to `audit_log`. Finalize locks the BOQ.
*Cost rates are optional now; pricing is Milestone 2.*

## Tests
`pytest` — Argon2/JWT, storage, a real IFC parse → elements/quantities, project CRUD, IFC upload, the
full parse pipeline, classification seeding/endpoints, and the **full BOQ flow**
(generate → override + audit → optimistic-lock → finalize → export) on a real parsed model. CI also
validates Alembic migrations against PostgreSQL.
