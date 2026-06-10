---
type: concept
aliases: ["Bill of Quantities", "bill of quantities"]
summary: "Bill of Quantities — an itemized, classified schedule of measured quantities for a project; the primary output of the M1 engine."
keywords: [boq, bill of quantities, measurement, classification, estimating]
domain: boq
importance: high
source_count: 0
updated: 2026-06-07
tags: [boq, domain, stub]
---

# BOQ

> [!info] Stub — unsourced
> General background only (per `CLAUDE.md` §2). Confirm measurement conventions against authoritative
> standards (e.g. NRM2) on the next ingest.

## Definition
A **Bill of Quantities (BOQ)** is an itemized, structured schedule listing the measured quantities of
materials, parts, and labor for a construction project, grouped by a **classification system**
(here **[[Uniformat]]** + a custom mapping — [[ADR-012-Classification-Uniformat]]). Each item has a description, unit, and quantity (and later a rate
and amount).

## Why It Matters
The BOQ is the **primary deliverable** of Milestone 1: element quantities from the model
([[Quantity Takeoff]]) are rolled up into classified BOQ items that the commercial lead reviews,
overrides (with audit), finalizes, and exports. Our model preserves **source vs. overridden**
quantities and full **traceability** to elements — see [[Database Schema]] and [[API Specification]].

## Related Concepts
- [[Quantity Takeoff]] · [[IFC]] · [[BIM]]

## Related Entities
- [[Uniformat]] *(chosen base classification)*

## Sources
- *None yet — pending domain ingest.*
