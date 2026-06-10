---
type: entity
entity_kind: tool
aliases: [PostgreSQL, Postgres]
summary: "The platform's relational database (via async SQLAlchemy + Alembic migrations)."
keywords: [postgresql, postgres, sql, asyncpg, sqlalchemy, alembic, jsonb]
domain: construction-ai
importance: high
source_count: 1
updated: 2026-06-08
tags: [entity, tool, database]
---

# PostgreSQL

A mature open-source relational database. **In this platform** it stores all domain data
(organizations, projects, model versions, elements/quantities, classification, BOQs, rate cards,
audit log), accessed via async SQLAlchemy 2.0 over `asyncpg`, with Alembic migrations
(see [[ADR-003-PostgreSQL-Database]] and the [[Database Schema]]). JSONB + GIN is used for flexible
element properties; money/quantities are `numeric` (never float). Tests run the same models on
SQLite for speed; migrations are verified on both.

## Sources
- [[boq3D Platform Overview (TH)]] · [[ADR-003-PostgreSQL-Database]] · [[Database Schema]]
