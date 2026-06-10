---
type: architecture
summary: "Self-hosted Docker Compose topology, configuration, health checks, observability, and the path to horizontal scale."
updated: 2026-06-08
tags: [architecture, deployment, docker, devops, observability]
---

# Deployment Architecture

Self-hosted, single-instance Docker Compose for [[Requirements - IFC to BOQ Takeoff|Milestone 1]],
designed so the API and workers scale out later without re-architecture
([[ADR-008-Self-Hosted-Docker-Deployment]]). The web UI is containerized and serves the API
same-origin ([[ADR-014-Frontend-Container-Nginx-Proxy]]).

## Topology
```mermaid
flowchart TB
  Browser(["Browser"])
  subgraph Host["Single Docker host"]
    FE["frontend :8080<br/>Nginx — serves SPA + proxies /api"]
    API["api :8000<br/>FastAPI (gunicorn + uvicorn)"]
    FE -->|/api → api:8000| API
    API --> DB[("postgres")]
    API --> RD[("redis")]
    API --> QD[("qdrant")]
    API --> VOL[["ifc-storage volume"]]
    WK["worker<br/>Arq + IfcOpenShell"] --> DB
    WK --> RD
    WK --> VOL
  end
  Browser --> FE
  TLS["(future) TLS reverse-proxy<br/>Traefik/Caddy"] -. public exposure .-> FE
```

Services in `docker-compose.yml`: `frontend` (Nginx, the web entrypoint on `:8080` — serves the SPA build
and reverse-proxies `/api` to `api:8000`, same-origin / no CORS — [[ADR-014-Frontend-Container-Nginx-Proxy]]),
`api`, `worker`, `postgres`, `redis`, `qdrant`. A TLS-terminating reverse-proxy (Traefik/Caddy) in front of
`frontend` is a future addition for public exposure.

## Configuration
- 12-factor: all config via environment variables; `.env.example` enumerates them (DB, Redis, Qdrant URLs; JWT keys; storage path/creds; CORS origins; log level; worker concurrency).
- The SPA defaults to **same-origin** (`VITE_API_BASE_URL` unset → relative `/api/v1`); only set it for a cross-origin API, and then enable `BOQ_CORS_ORIGINS`. The frontend image keeps any local `.env` out via `.dockerignore`.
- Named volumes for `postgres-data`, `qdrant-data`, and `ifc-storage` (uploaded files). Document a backup routine for these volumes.
- Image build: multi-stage Dockerfiles (builder → slim runtime); non-root user (api); pinned base images and dependency lockfiles.

## Health checks
- `api`: image `HEALTHCHECK` probes `GET /health`. Compose `depends_on` can gate on `condition: service_healthy`.
- `frontend`: `wget` against `http://127.0.0.1/` — **not** `localhost`. Alpine resolves `localhost` to IPv6 `::1` first, but nginx `listen 80;` binds IPv4 only, so a `localhost` probe is refused even though the server is up.
- `worker`: healthcheck **disabled** in compose — it runs Arq, not an HTTP server, so it cannot satisfy the image's inherited `GET /health` probe (liveness = restart policy + logs; it processes jobs fine).
- `postgres`/`redis`/`qdrant`: native healthchecks.

## Observability
- **Logs:** structured JSON to stdout (Docker log driver); correlation/request IDs propagated API→worker.
- **Metrics:** `/metrics` (Prometheus) on the API; worker queue depth via a Redis exporter. Dashboards optional for M1.
- **Tracing:** OpenTelemetry hooks left in place (exporter off by default).

## Scaling path (post-M1)
- API and worker are **stateless** → `docker compose up --scale api=N --scale worker=M`, or move to Kubernetes. Sessions are JWT (no server affinity).
- Postgres → managed/replicated; Redis → managed/Sentinel; storage → S3/MinIO via the existing [[ADR-009-File-Storage-Abstraction|storage port]]. None require code changes.

## CI/CD (foundation)
- CI: lint (ruff/mypy/eslint), unit+integration+API tests against ephemeral Postgres/Redis (compose or services), build images. Migrations (`alembic upgrade head`) run on deploy.

## Related
- [[System Architecture]] · [[Security Architecture]] · [[ADR-008-Self-Hosted-Docker-Deployment]] · [[ADR-014-Frontend-Container-Nginx-Proxy]] · [[ADR-009-File-Storage-Abstraction]]
