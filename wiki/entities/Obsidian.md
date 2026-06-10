---
type: entity
entity_kind: tool
aliases: ["Obsidian.md app"]
summary: "Local-first markdown app the human uses to read and browse this wiki."
keywords: [obsidian, markdown, graph view, backlinks, reader]
domain: tooling
importance: medium
source_count: 1
updated: 2026-06-07
tags: [tool, markdown, reader]
---

# Obsidian

The local-first markdown app the human uses to **read and browse this wiki**. Per [[LLM Wiki]]:
*"Obsidian is the IDE; the LLM is the programmer; the wiki is the codebase."* This vault *is* an
Obsidian vault (`.obsidian/`).

## Features used here
- **Graph view** — see the wiki's shape: hubs, clusters, and orphans (a Lint target, per
  [[Wiki Operations]]).
- **Backlinks / outgoing links** — navigate the `[[wikilink]]` web both directions.
- **Unresolved links** — `[[Page Not Yet Written]]` shows as a frontier node marking work to do.
- **[[Dataview]]** — queries our YAML frontmatter (`type`, `tags`, `domain`, `importance`,
  `updated`, `source_count`) into dynamic tables. Keep frontmatter clean so it works.
- **[[Marp]]** — markdown slide decks for presentation-style answers.
- **[[Obsidian Web Clipper]]** — browser extension converting web articles to markdown for `raw/`.

## Related Concepts
- [[Three-Layer Architecture]] · [[Wiki Operations]]

## Related Entities
- [[Dataview]] · [[Marp]] · [[Obsidian Web Clipper]]

## Sources
- [[LLM Wiki]]
