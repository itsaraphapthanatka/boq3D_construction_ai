---
type: entity
entity_kind: tool
aliases: ["qmd search"]
summary: "On-device hybrid (BM25 + vector) search engine for markdown; optional upgrade as the wiki grows."
keywords: [search, bm25, vector search, embeddings, re-ranking, mcp]
domain: tooling
importance: low
source_count: 1
updated: 2026-06-07
tags: [tool, search, optional]
---

# qmd

A local search engine for markdown files, suggested in [[LLM Wiki]] as the natural upgrade when a
wiki outgrows hand-navigation via `index.md`.

## What it is
- **Hybrid BM25 + vector search** with **LLM re-ranking**, all **on-device**.
- Exposes both a **CLI** (the agent can shell out) and an **MCP server** (native tool use).

## When we'd adopt it
Not needed yet. At current scale, reading `index.md` then drilling into pages (see
[[Wiki Operations|Query]]) suffices. Revisit once the wiki passes ~100 sources / hundreds of
pages, or when `index.md` lookups start missing relevant pages. Ties into the §26 RAG-readiness
goal — clean `summary`/`keywords`/`domain` frontmatter makes pages ready to embed.

## Related Concepts
- [[Compiled Knowledge vs RAG]] · [[Wiki Operations]]

## Related Entities
- [[Obsidian]]

## Sources
- [[LLM Wiki]]
