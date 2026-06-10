---
type: adr
status: Accepted
summary: "Use PostgreSQL as the system of record, with SQLAlchemy + Alembic."
updated: 2026-06-07
tags: [adr, database, postgresql]
---

# ADR-003 — PostgreSQL Database

## Decision
Use **PostgreSQL** as the primary relational store, accessed via **SQLAlchemy** with **Alembic**
migrations. See [[Database Schema]].

## Context
Confirmed by the owner. The data is highly relational (projects → models → elements → quantities →
BOQ items) with strong integrity, reporting, and audit needs. Postgres also offers `jsonb` (element
properties), `numeric` (money/quantities), and generated columns.

## Alternatives
- **MySQL** — viable, but weaker `jsonb`/CTE/partial-index story.
- **MongoDB** — poor fit for the relational integrity and reporting this domain requires.

## Consequences
- (+) ACID, rich indexing (GIN on jsonb), exact decimal arithmetic, mature ops.
- (−) Schema migrations require discipline (mitigated by Alembic review).

## Status
Accepted (owner-confirmed 2026-06-07).

## Related Pages
- [[Database Schema]] · [[System Architecture]]
