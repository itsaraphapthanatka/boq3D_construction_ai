---
type: adr
status: Accepted
summary: "Keep code and the knowledge wiki in one monorepo: backend/, frontend/ (later), compose at root, wiki/ as the design system of record."
updated: 2026-06-07
tags: [adr, repo, monorepo, layout]
---

# ADR-011 — Monorepo Layout (code + wiki)

## Decision
Keep implementation code and the knowledge wiki in **one repository**:
```
backend/      FastAPI service (Clean Architecture; see ADR-001/002)
frontend/     React SPA (added in Phase 3; see ADR-007)
docker-compose.yml   single-host topology (root)
wiki/         design + domain knowledge (system of record)
raw/          immutable sources
CLAUDE.md index.md log.md
```

## Context
This vault began as an Obsidian knowledge base; §27 (Delivery Rules) now requires the design to
produce running code. Code needs a home. Co-locating code with the wiki keeps the
"docs evolve with code" rule (CLAUDE.md §24/§28) trivially enforceable and gives one place to clone.
**Assumption flagged for owner review** (made under §27 "document assumptions and continue"): a
single monorepo is preferred over a separate code repo.

## Alternatives
- **Separate code repo** — cleaner separation, but splits docs from code and complicates the
  "synchronized documentation" rule; more overhead for a solo/small team.
- **Code inside `wiki/`** — pollutes the knowledge graph and Obsidian indexing. Rejected.

## Consequences
- (+) One clone; docs and code reviewed together; `.obsidian` ignores non-markdown so the vault stays clean.
- (+) `docker compose up` from root brings up the stack.
- (−) Mixed-language repo tooling (Python + JS) — handled by per-package configs (`backend/pyproject.toml`, future `frontend/package.json`).
- (−) If the team later wants independent code release cadence, split is a one-time `git filter-repo`.

## Status
Accepted (2026-06-07) — code lives in the monorepo (`backend/`), built through Phase 0.

## Related Pages
- [[System Architecture]] · [[Deployment Architecture]] · [[Implementation Plan]] · [[ADR-001-Clean-Architecture-DDD]]
