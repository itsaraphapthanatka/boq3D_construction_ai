---
type: adr
status: Accepted
summary: "Containerize the React SPA as an Nginx image that serves the build and reverse-proxies /api to the API service (same-origin, no CORS)."
updated: 2026-06-08
tags: [adr, frontend, docker, nginx, deployment]
---

# ADR-014 — Frontend Container + Nginx Same-Origin Reverse Proxy

## Decision
Build the `frontend/` SPA into a **multi-stage Docker image** (`node:22-alpine` build → `nginx:1.27-alpine`
runtime) that serves the static bundle **and reverse-proxies `/api` to `api:8000`**. Add it to
`docker-compose.yml` as the `frontend` service on port **8080**, so `docker compose up` brings up the whole
product — web + API — at one same-origin URL. See [[Deployment Architecture]].

## Context
The SPA needs an origin to be served from in a deployment, and the browser must reach the API. Two models:
- **Cross-origin** (SPA on one origin, API on another) → requires CORS on the backend and bakes a
  client-visible API origin into the bundle.
- **Same-origin** (one origin serves the SPA and forwards `/api` to the backend) → no CORS, no
  client-visible API origin, and the bundle calls a relative `/api/v1`.

The SPA already defaults to same-origin (`VITE_API_BASE_URL` unset → relative `/api/v1`), and dev already
proxies `/api` via Vite. Mirroring that with Nginx in production keeps one networking model across dev and prod.

## Alternatives
- **Separate TLS reverse-proxy now (Traefik/Caddy) fronting FE + API** — the right home for TLS and
  multi-service routing, but premature for single-instance M1; deferred as a future front addition.
- **Serve the SPA from FastAPI (StaticFiles)** — couples web assets to the API image/lifecycle and blurs the
  API service's responsibility; rejected.
- **CDN/static host + cross-origin API** — adds CORS surface and a second origin; unnecessary for self-hosted.

## Consequences
- (+) `docker compose up` serves the entire product at `http://localhost:8080` — no separate `npm` step.
- (+) Same-origin → **no CORS**; the bundle ships no hard-coded API origin (`.env` is kept out of the image
  via `.dockerignore`).
- (+) Nginx handles SPA history fallback, `client_max_body_size 550m` (above the API's 500 MiB IFC limit),
  gzip, immutable caching of fingerprinted assets, and streamed (unbuffered) upload bodies.
- (−) Operator still adds TLS termination (the future reverse-proxy) for public exposure.
- (−) Two container-healthcheck gotchas to remember (see [[Deployment Architecture]]): probe `127.0.0.1`
  (Alpine prefers IPv6 `::1`, nginx binds IPv4 `:80`); the Arq `worker` has no HTTP server, so its inherited
  HTTP healthcheck is disabled.

## Status
Accepted (2026-06-08). Implemented: `frontend/Dockerfile`, `frontend/nginx.conf`, `frontend/.dockerignore`,
and the `frontend` service in `docker-compose.yml`. Verified on the live stack: image build (`npm ci` +
`vite build`); at `:8080` — SPA served (200), `/api/v1` proxied to the backend, deep-link history fallback
(200), **same-origin login (200)**; container reports **healthy**.

## Related Pages
- [[Deployment Architecture]] · [[ADR-007-React-Frontend]] · [[ADR-008-Self-Hosted-Docker-Deployment]]
