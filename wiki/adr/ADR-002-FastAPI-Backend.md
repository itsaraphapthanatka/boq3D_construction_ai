---
type: adr
status: Accepted
summary: "Use FastAPI (Python) for the backend API and application layer."
updated: 2026-06-07
tags: [adr, backend, fastapi, python]
---

# ADR-002 — FastAPI (Python) Backend

## Decision
Implement the backend with **FastAPI** on Python 3.12+, served by gunicorn + uvicorn workers.

## Context
Confirmed by the technical owner. The domain is Python-centric: **IfcOpenShell** (IFC parsing) and
the future AI/RAG stack are Python-native, so a Python API avoids a language split.

## Alternatives
- **Node/NestJS** — strong, but IFC + AI tooling is weaker in JS; would force a polyglot backend.
- **Django REST** — heavier, ORM-centric; less natural fit with Clean Architecture and async.

## Consequences
- (+) First-class async, Pydantic validation, auto OpenAPI, same language as parser/AI.
- (+) Large ecosystem (SQLAlchemy, Alembic, Arq).
- (−) CPU-bound parsing must run off the request path → handled by the worker ([[ADR-005-Async-Processing-Arq-Redis]]).

## Status
Accepted (owner-confirmed 2026-06-07).

## Related Pages
- [[System Architecture]] · [[API Specification]]
