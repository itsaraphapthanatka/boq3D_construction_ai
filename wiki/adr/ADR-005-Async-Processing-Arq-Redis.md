---
type: adr
status: Accepted
summary: "Run IFC parsing as async jobs on Arq (asyncio-native) with Redis as the queue."
updated: 2026-06-07
tags: [adr, async, arq, redis, workers]
---

# ADR-005 — Async Processing with Arq + Redis

## Decision
Process IFC parsing as **background jobs** using **Arq** (asyncio-native task queue) with **Redis**
as the job queue/result store. Redis also serves caching and rate-limiting.

## Context
Confirmed by the owner (supersedes the earlier Celery proposal). IFC parsing is heavy and must run
off the async API request path, with retries and status tracking. The backend is async FastAPI, so
an asyncio-native queue shares the same idioms, event loop, and Redis client and avoids Celery's
prefork/config weight.

## Alternatives
- **Celery** — most mature/featureful, `flower` monitoring; but heavier config and a sync worker model that pairs awkwardly with an async codebase. Originally proposed; not chosen.
- **RQ** — simple but fewer features and sync-oriented.
- **In-process FastAPI BackgroundTasks** — no isolation/retries/visibility; rejected.

## Consequences
- (+) Async-native (`async def` tasks), light footprint, single Redis for queue + cache + rate-limit, scales to N worker processes.
- (+) Shares Pydantic models and the async DB/Redis clients with the API.
- (−) Smaller ecosystem than Celery; no built-in dashboard (queue is inspectable via Redis / the `arq` CLI; expose metrics via a small exporter).
- (−) **CPU-bound IfcOpenShell work must be offloaded to a thread/process executor** inside the async worker so it does not block the event loop.

## Status
Accepted (owner-confirmed 2026-06-07).

## Related Pages
- [[System Architecture]] · [[Deployment Architecture]] · [[Implementation Plan]] · [[IfcOpenShell]]
