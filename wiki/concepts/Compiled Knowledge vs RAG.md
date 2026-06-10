---
type: concept
aliases: ["compiled knowledge", "wiki vs RAG", "compile vs retrieve"]
summary: "Compiling knowledge once into a maintained wiki versus retrieving raw chunks at query time."
keywords: [rag, retrieval, compiled knowledge, synthesis, knowledge base]
domain: methodology
importance: high
source_count: 1
updated: 2026-06-07
tags: [methodology, knowledge-management, core-idea]
---

# Compiled Knowledge vs RAG

## Definition
The central design choice behind this vault (per [[LLM Wiki]]): the contrast between **retrieving**
raw chunks at query time ([[RAG]]) and **compiling** knowledge once into a persistent, maintained
artifact — this wiki.

| | Standard [[RAG]] | This wiki (compiled) |
|---|---|---|
| When knowledge is assembled | At **query time**, every time | **Once at ingest**, then kept current |
| Cross-document synthesis | Re-derived on each question | Already written down & interlinked |
| Contradictions | Re-discovered (or missed) | Already flagged on the page |
| Artifact | None — answers vanish to chat | A compounding, browsable wiki |
| Cost over time | Flat (re-work each query) | Front-loaded, then cheap to query |

## Why It Matters
RAG "rediscovers knowledge from scratch on every question" — a subtle question spanning five
documents forces the model to re-find and re-piece the fragments each time, and nothing
accumulates. Compiling instead means the synthesis, the cross-references, and the contradiction
flags are **already there**, and the wiki gets richer with every source and every question. The
trade-off: compiling is front-loaded work and can go stale — hence the **Lint** operation
([[Wiki Operations]]) to catch superseded claims. This is also why §26 of the schema keeps every
page embedding-ready (`summary`/`keywords`/`domain`/`importance`): the compiled wiki can later
*feed* a RAG layer rather than be replaced by one.

## Related Concepts
- [[Three-Layer Architecture]]
- [[Wiki Operations]]
- [[RAG]]

## Related Entities
- [[qmd]] (search layer that would sit over the compiled wiki)

## Sources
- [[LLM Wiki]]
