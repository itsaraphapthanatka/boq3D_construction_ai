---
type: entity
entity_kind: tool
aliases: ["dataview plugin"]
summary: "Obsidian community plugin that queries page YAML frontmatter to generate dynamic tables and lists."
keywords: [dataview, obsidian plugin, frontmatter, query, dynamic tables]
domain: tooling
importance: medium
source_count: 1
updated: 2026-06-07
tags: [tool, obsidian, plugin]
---

# Dataview

An [[Obsidian]] community plugin that runs queries over page **YAML frontmatter**, generating
dynamic tables and lists. Noted in [[LLM Wiki]] as the reason to keep frontmatter clean.

## How we use it
This vault's schema (`CLAUDE.md` §7–9, §26) standardizes frontmatter — `type`, `domain`,
`importance`, `tags`, `updated`, `source_count`, `confidence` — specifically so Dataview can build
live views (e.g. "all `type: source` pages by `date_ingested`", or "all `importance: high`
concepts in `domain: bim`"). This is the **RAG-readiness** payoff: structured metadata that is
queryable now and embeddable later.

## Example query
~~~
```dataview
TABLE domain, importance, updated
FROM "wiki"
WHERE type = "concept"
SORT importance DESC
```
~~~

## Related Concepts
- [[Three-Layer Architecture]] · [[Compiled Knowledge vs RAG]]

## Related Entities
- [[Obsidian]] · [[qmd]]

## Sources
- [[LLM Wiki]]
