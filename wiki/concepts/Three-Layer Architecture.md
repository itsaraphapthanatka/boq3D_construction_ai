---
type: concept
aliases: ["three layers", "wiki architecture", "raw/wiki/schema"]
summary: "The three-layer structure of the vault: immutable raw sources, the LLM-owned wiki, and the CLAUDE.md schema."
keywords: [architecture, raw, wiki, schema, ownership, layers]
domain: methodology
importance: high
source_count: 1
updated: 2026-06-07
tags: [methodology, architecture]
---

# Three-Layer Architecture

## Definition
How this vault is structured (per [[LLM Wiki]]). Three layers with strict ownership rules.

1. **Raw sources — `raw/`.** Curated, **immutable** source documents (articles, papers, images,
   data). Read but never edited. The source of truth. Attachments live in `raw/assets/`.
2. **The wiki — `wiki/`.** LLM-generated markdown: source summaries (`wiki/sources/`), entity
   pages (`wiki/entities/`), concept pages (`wiki/concepts/`), engineering pages
   (`wiki/architecture/`, `wiki/database/`, `wiki/api/`, `wiki/bim/`, `wiki/ai/`, `wiki/adr/`),
   and the [[Overview]] synthesis. The LLM **owns this layer entirely**.
3. **The schema — `CLAUDE.md`.** Defines structure, conventions, and workflows — what makes the
   LLM a *disciplined wiki maintainer* rather than a generic chatbot. Co-evolved over time.

Shared navigation files: `index.md` (catalog, read first on every query) and `log.md`
(append-only timeline).

| Layer | Path | Owner | Mutable by LLM? |
|---|---|---|---|
| Raw | `raw/` | Human | **No** |
| Wiki | `wiki/` | LLM | Yes |
| Schema/nav | `CLAUDE.md`, `index.md`, `log.md` | Shared | Yes |

## Why It Matters
The ownership boundary is the whole point: raw stays trustworthy because it is never rewritten,
while the wiki can be freely refactored as understanding improves. The schema layer is what keeps
the wiki disciplined and consistent across sessions. Knowledge priority follows the same spine
(schema §2): **wiki › raw › user instructions › external search › model knowledge**.

## Related Concepts
- [[Compiled Knowledge vs RAG]]
- [[Wiki Operations]]

## Related Entities
- [[Obsidian]]

## Sources
- [[LLM Wiki]]
