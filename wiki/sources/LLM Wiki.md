---
type: source
title: "LLM Wiki"
source_file: "raw/llm-wiki-idea.md"
source_type: article
author: unknown
date_published:
date_ingested: 2026-06-07
confidence: high
tags: [methodology, knowledge-management, llm, meta]
---

# LLM Wiki

> [!note] Source note
> Saved verbatim at `raw/llm-wiki-idea.md`. The original was **truncated mid-sentence** in the
> "Why this works" section ("…noting when new data cont"). The throughline is intact: the value
> of the pattern is automated *bookkeeping*.

## Summary
The methodology this vault runs on: a pattern for building **personal knowledge bases** where an
LLM incrementally builds and maintains a structured, interlinked markdown wiki sitting between the
human and their raw sources. Rather than retrieving raw chunks at query time ([[RAG]]), knowledge
is **compiled once** at ingest and kept current. Realized here as the [[Three-Layer Architecture]]
and the [[Wiki Operations]] workflow, configured by `CLAUDE.md`.

## Key Takeaways
- The core shift is **compile, don't just retrieve** — see [[Compiled Knowledge vs RAG]].
- **Three layers**: immutable `raw/` sources, the LLM-owned `wiki/`, and the schema (`CLAUDE.md`).
- **Three operations**: Ingest, Query, Lint — see [[Wiki Operations]].
- **Division of labor**: human sources/explores/asks; LLM summarizes/cross-references/files.
- `index.md` + `log.md` replace embedding-based RAG infra at moderate scale (~100 sources).
- Good query answers are **filed back** as pages, so exploration compounds.

## Important Claims
- RAG "rediscovers knowledge from scratch on every question" — nothing accumulates.
- A single ingest may touch **10–15 wiki pages**.
- The index-first navigation "works surprisingly well at moderate scale (~100 sources, hundreds of
  pages) and avoids the need for embedding-based RAG infrastructure."
- *"Obsidian is the IDE; the LLM is the programmer; the wiki is the codebase."*
- The hard part of a knowledge base is the **bookkeeping**, which is exactly what the LLM automates.

## Related Concepts
- [[Compiled Knowledge vs RAG]]
- [[Three-Layer Architecture]]
- [[Wiki Operations]]
- [[Open Questions]]

## Related Entities
- [[Obsidian]] · [[qmd]] · [[Dataview]] · [[Marp]] · [[Obsidian Web Clipper]]

## Sources
- `raw/llm-wiki-idea.md` (this page summarizes it)
