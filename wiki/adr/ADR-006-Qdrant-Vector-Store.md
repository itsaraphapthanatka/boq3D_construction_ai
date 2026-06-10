---
type: adr
status: Accepted
summary: "Provision Qdrant as the vector store for future AI/RAG features; unused for inference in M1."
updated: 2026-06-07
tags: [adr, ai, qdrant, vector-store, rag]
---

# ADR-006 — Qdrant Vector Store

## Decision
Provision **Qdrant** as the vector database from Phase 0, but **do not** use it for inference in
Milestone 1. It is reserved for later AI features: classification suggestion, semantic element
search, and RAG over project knowledge.

## Context
Confirmed in the stack. Wiring it early (compose service, client adapter, health check) avoids a
disruptive later integration, while keeping M1 scope focused on deterministic takeoff.

## Alternatives
- **pgvector** (vectors in Postgres) — fewer services, but Qdrant offers better ANN performance/filtering at scale and was the owner's choice.
- **Defer entirely** — risks a larger integration later; cheap to provision now.

## Consequences
- (+) AI roadmap unblocked; clean port for embeddings later.
- (−) One more service to run with no M1 payoff (acceptable; minimal footprint).

## Status
Accepted (owner-confirmed 2026-06-07); inference deferred to Phase 4.

## Related Pages
- [[System Architecture]] · [[Implementation Plan]] · [[Compiled Knowledge vs RAG]]
