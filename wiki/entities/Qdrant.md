---
type: entity
entity_kind: tool
aliases: [Qdrant]
summary: "Vector database provisioned for future AI/RAG; not yet used by the app."
keywords: [qdrant, vector database, embeddings, rag, ai, semantic search]
domain: construction-ai
importance: low
source_count: 1
updated: 2026-06-08
tags: [entity, tool, ai, future]
---

# Qdrant

An open-source vector database for embeddings / semantic search. **In this platform** it is
**provisioned in the Docker stack but not yet used** — reserved for later AI features (RAG over
project knowledge, semantic search, the AI-agent milestone) so the infrastructure seam exists early
(see [[ADR-006-Qdrant-Vector-Store]]). Aligns with the vault's own thesis that knowledge can be
compiled rather than only retrieved ([[Compiled Knowledge vs RAG]]).

## Sources
- [[boq3D Platform Overview (TH)]] · [[ADR-006-Qdrant-Vector-Store]]
