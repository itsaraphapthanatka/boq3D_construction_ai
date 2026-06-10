---
type: concept
aliases: ["UniFormat", "Uniformat II", "ASTM E1557"]
summary: "Elemental classification of building systems (UniFormat); the chosen base BOQ taxonomy, with a custom IFC→code mapping."
keywords: [uniformat, elemental classification, astm e1557, boq, classification]
domain: boq
importance: high
source_count: 0
updated: 2026-06-07
tags: [boq, classification, stub]
---

# Uniformat

> [!info] Stub — unsourced
> General background only (per CLAUDE.md §2). Confirm code tables against the authoritative
> UniFormat / ASTM E1557 source on the next ingest.

## Definition
**UniFormat** is an elemental classification for construction: it organizes a building by its
**functional systems/elements** rather than by trade or product. Top-level groups: **A** Substructure,
**B** Shell, **C** Interiors, **D** Services, **E** Equipment & Furnishings, **F** Special
Construction, **G** Building Sitework — each refined hierarchically (e.g. B → B10 Superstructure →
B1010 Floor Construction).

## Why It Matters
Chosen as the base [[BOQ]] classification ([[ADR-012-Classification-Uniformat]]). Elemental codes map
cleanly from [[IFC]] element types during [[Quantity Takeoff]], so extracted quantities roll up into
recognizable BOQ sections. A **custom mapping layer** (IFC type/property → UniFormat code,
org-overridable) drives automatic assignment — see the `classification_mapping` table in
[[Database Schema]].

## Related Concepts
- [[BOQ]] · [[Quantity Takeoff]] · [[IFC]]

## Related Entities
- [[IfcOpenShell]] *(produces the elements that get classified)*

## Sources
- *None yet — pending domain ingest (UniFormat / ASTM E1557).*
