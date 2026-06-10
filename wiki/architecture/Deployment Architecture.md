---
type: architecture
summary: "Self-hosted Docker Compose topology, configuration, health checks, observability, co-hosting on a shared server, and the path to horizontal scale."
updated: 2026-06-11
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
- CI: lint (ruff/mypy/eslint), unit+integration+API tests against ephemeral Postgres/Redis (compose or services), build images. Migrations (`alembic upgrade head`) run on deploy. CI workflow: `.github/workflows/ci.yml`.

## Co-hosting on a shared server (production)
The dev `docker-compose.yml` publishes `api:8000` + `frontend:8080`. For a server that **already runs an
unrelated stack** (e.g. `pet_transport`, which holds host `:8000`), a dedicated
`docker-compose.prod.yml` deploys boq3D **alongside** it without collision:
- **Namespaced** — top-level `name: boq3d` ⇒ containers/volumes/network are `boq3d_*`, disjoint from the other stack's `*`.
- **Single published port** — only `frontend` is published, at `${WEB_BIND:-127.0.0.1}:${WEB_PORT:-8080}:80`. The API takes **no host port**; the frontend nginx reverse-proxies `/api → api:8000` over the internal network ([[ADR-014-Frontend-Container-Nginx-Proxy]]), so the `:8000` clash is structurally avoided.
- **Self-contained backing services** — its own postgres16/redis/qdrant, internal-only (no host ports) ⇒ no clash with the other stack's DB/redis.
- **Host reverse proxy** — `deploy/nginx.boq3d.conf.example` routes a domain → `127.0.0.1:8080` (TLS via certbot); `client_max_body_size 550m` for IFC uploads. A separate server block, so the co-hosted app is untouched.
- Secrets via server-side `.env` (from `.env.prod.example`; gitignored). Full runbook: `DEPLOY.md`.

## Controlled CD (manual deploy)
`.github/workflows/deploy.yml` deploys over SSH but is **deliberately not** triggered on every push to
`main` (the server hosts a live app). It runs on **`workflow_dispatch`** (manual) or a **`v*` tag**, then
SSHes in and runs `git pull && docker compose -f docker-compose.prod.yml up -d --build` (= `deploy/deploy.sh`;
migrations run on api boot). Server access uses repo secrets `DEPLOY_SSH_{HOST,USER,KEY,PORT}` + `DEPLOY_APP_DIR`
(SSH keys live only in GitHub Secrets — never in the repo).

## Related
- [[System Architecture]] · [[Security Architecture]] · [[ADR-008-Self-Hosted-Docker-Deployment]] · [[ADR-014-Frontend-Container-Nginx-Proxy]] · [[ADR-009-File-Storage-Abstraction]]
