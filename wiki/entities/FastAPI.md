---
type: entity
entity_kind: tool
aliases: [FastAPI]
summary: "Async Python web framework; the platform's backend / REST API layer."
keywords: [fastapi, python, async, rest, openapi, pydantic, asgi]
domain: construction-ai
importance: high
source_count: 1
updated: 2026-06-08
tags: [entity, tool, backend]
---

# FastAPI

A modern, async Python web framework (ASGI) with first-class Pydantic validation and
auto-generated OpenAPI/Swagger docs. **In this platform** it is the backend's presentation layer —
all `/api/v1` routes (auth, projects, models, takeoff, classification, BOQ, pricing) — chosen for
async I/O, type-driven schemas, and built-in docs (see [[ADR-002-FastAPI-Backend]]). Pairs with the
Clean Architecture layering ([[ADR-001-Clean-Architecture-DDD]]): routers stay thin and delegate to
application services.

## Sources
- [[boq3D Platform Overview (TH)]] · [[ADR-002-FastAPI-Backend]]
