---
type: adr
status: Accepted
summary: "Adopt Clean Architecture + DDD with Domain/Application/Infrastructure/Presentation layers."
updated: 2026-06-07
tags: [adr, architecture, ddd, clean-architecture]
---

# ADR-001 — Clean Architecture + Domain-Driven Design

## Decision
Structure the backend in four layers — **Domain · Application · Infrastructure · Presentation** —
with dependencies pointing inward, and organize the domain into bounded contexts
(`identity`, `projects`, `models`, `takeoff`, `boq`).

## Context
CLAUDE.md §31 mandates SOLID, DRY, Clean Architecture, and DDD, with no business logic in
controllers. The platform will grow well beyond M1 (cost, ERP, AI), so we need clear seams and
testable domain logic. Applied in the Phase 0.1 backend skeleton.

## Alternatives
- **Flat/MVC FastAPI app** — fast to start, but business logic leaks into routers and ORM models; poor for a long-lived platform.
- **Microservices now** — premature; operational overhead unjustified at single-instance scale.

## Consequences
- (+) Pure, framework-free domain → fast unit tests; swappable infrastructure (parser, storage, DB) via ports.
- (+) Bounded contexts can later be extracted to services with minimal churn (modular monolith).
- (−) More upfront boilerplate and discipline; mapping between layers.

## Status
Accepted — mandated by CLAUDE.md §31 and applied in the Phase 0.1 backend.

## Related Pages
- [[System Architecture]] · [[Implementation Plan]]
