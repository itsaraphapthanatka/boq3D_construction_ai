---
type: concept
aliases: ["QTO", "quantity takeoff", "takeoff"]
summary: "Quantity takeoff — deriving measured quantities (areas, volumes, lengths, counts) from a model; the core compute step of M1."
keywords: [quantity takeoff, qto, measurement, base quantities, estimating]
domain: takeoff
importance: high
source_count: 0
updated: 2026-06-07
tags: [takeoff, domain, stub]
---

# Quantity Takeoff

> [!info] Stub — unsourced
> General background only (per `CLAUDE.md` §2). Confirm measurement rules against authoritative
> standards on the next ingest.

## Definition
**Quantity takeoff (QTO)** is the process of deriving measured quantities — lengths, areas, volumes,
counts, weights — for each building element, as the basis for a [[BOQ]] and cost estimate.
Historically manual from drawings; here it is **automated** from the [[IFC]] model.

## Why It Matters
QTO is the **core compute step** of Milestone 1. Our worker reads each element's IFC BaseQuantities
where present and **derives** them from geometry where absent, normalizes to SI units, records the
**source** of each quantity, and stores them for roll-up into the [[BOQ]]. Accuracy is a commercial
liability, so every quantity is traceable and auditable — see [[System Architecture]],
[[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]], and [[Database Schema]].

## Related Concepts
- [[BOQ]] · [[IFC]] · [[BIM]]

## Related Entities
- [[IfcOpenShell]]

## Sources
- *None yet — pending domain ingest.*
