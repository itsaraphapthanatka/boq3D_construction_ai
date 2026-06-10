---
type: concept
aliases: ["ingest", "query", "lint", "operations", "workflow"]
summary: "The three maintenance workflows of the vault: Ingest, Query, and Lint."
keywords: [ingest, query, lint, workflow, maintenance, bookkeeping]
domain: methodology
importance: high
source_count: 1
updated: 2026-06-07
tags: [methodology, workflow]
---

# Wiki Operations

## Definition
The three workflows that maintain this vault (per [[LLM Wiki]]). Full step-by-step procedures live
in `CLAUDE.md` §21–23; this page is the conceptual summary.

- **Ingest.** Human drops a source into `raw/` and asks for it. The LLM reads it, discusses
  takeaways, writes a source summary, updates the entity / concept / engineering pages it touches,
  refreshes cross-references, updates [[Overview]] and `index.md`, and appends to `log.md`. A
  single source may touch **10–15 pages**. Default cadence: one source at a time, human in the
  loop. *No ingest is complete until filing is complete.*
- **Query.** Human asks a question. The LLM reads `index.md` first, locates and reads relevant
  pages, and synthesizes an answer **with citations**. Answer forms vary: prose, comparison table,
  [[Marp]] deck, matplotlib chart, Canvas. **Good answers are filed back** as new pages so
  exploration compounds.
- **Lint.** Periodic health check: orphans, stale/superseded claims, contradictions, missing
  entities/concepts, missing backlinks, unresolved links. Surfaces fixes plus new questions and
  sources to find — feeding [[Open Questions]].

## Why It Matters
Ingest is where [[Compiled Knowledge vs RAG|compilation]] happens; Lint is the maintenance that
keeps compiled knowledge from going stale; Query is where the compiled knowledge pays off and, by
filing answers back, itself becomes ingest. The loop is what makes the wiki *compound* rather than
merely accumulate.

## Related Concepts
- [[Compiled Knowledge vs RAG]]
- [[Three-Layer Architecture]]
- [[Open Questions]]

## Related Entities
- [[Obsidian]] · [[Marp]]

## Sources
- [[LLM Wiki]]
