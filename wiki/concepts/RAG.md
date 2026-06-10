---
type: concept
aliases: [RAG, Retrieval-Augmented Generation]
summary: "Retrieval-Augmented Generation: grounding an LLM's answers in retrieved, authoritative context rather than the model's parametric memory. The platform's assistant uses context-assembly RAG over live project data; a vector store (Qdrant) is provisioned for a future semantic-retrieval upgrade."
keywords: [RAG, retrieval augmented generation, LLM, embeddings, vector store, grounding, assistant]
domain: construction-ai
importance: medium
source_count: 2
updated: 2026-06-10
tags: [concept, ai, rag, llm, milestone-7]
---

# RAG

## Definition
**Retrieval-Augmented Generation** grounds an LLM by *retrieving relevant context and putting it in the
prompt*, so answers are based on authoritative data, not parametric memory. In this platform the
[[AI Agents|project assistant]] (Milestone 7, [[ADR-022-AI-Agent-Workforce]]) uses **context-assembly
RAG** — it assembles the relevant live project records (cost report, BOQ, issues, …) into the prompt.
A vector store ([[Qdrant]], [[ADR-006-Qdrant-Vector-Store]]) is **provisioned but not yet used**; the
upgrade path is embeddings + semantic retrieval once the corpus grows.

## Why It Matters
RAG is what makes an LLM answer trustworthy questions about *this* project. It is also the bridge from
the maintained knowledge graph (see [[Compiled Knowledge vs RAG]]) to on-demand answers — the two are
complementary: compile durable knowledge into the wiki, retrieve volatile data per query.

## Related Concepts
- [[AI Agents]] — the assistant that uses RAG
- [[Compiled Knowledge vs RAG]] — compile-vs-retrieve trade-off

## Related Entities
- [[Qdrant]] — vector DB provisioned for future semantic RAG ([[ADR-006-Qdrant-Vector-Store]])

## Sources
- [[ADR-022-AI-Agent-Workforce]] · [[ADR-006-Qdrant-Vector-Store]]
