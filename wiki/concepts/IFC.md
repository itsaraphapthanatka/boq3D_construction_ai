---
type: concept
aliases: ["Industry Foundation Classes", "IFC schema"]
summary: "Industry Foundation Classes — the open, vendor-neutral data schema for BIM models; the input format for our takeoff engine."
keywords: [ifc, industry foundation classes, buildingsmart, ifc4, ifc2x3, openbim]
domain: bim
importance: high
source_count: 0
updated: 2026-06-07
tags: [bim, ifc, standard, stub]
---

# IFC

> [!info] Stub — unsourced
> General background only (model knowledge, lowest priority per `CLAUDE.md` §2). Confirm specifics
> (schema versions, quantity sets) against authoritative buildingSMART sources on the next ingest.

## Definition
**Industry Foundation Classes (IFC)** is the open, vendor-neutral data schema (by buildingSMART) for
exchanging [[BIM]] models. It describes building elements (IfcWall, IfcSlab, IfcColumn, IfcBeam, …),
their properties (IfcPropertySet), and quantities (IfcElementQuantity / BaseQuantities). Common
schema versions: **IFC2X3**, **IFC4**, **IFC4X3**.

## Why It Matters
IFC is the **input** to our platform: the takeoff engine parses IFC to extract elements and
quantities ([[Quantity Takeoff]]) that roll up into a [[BOQ]]. Because exporters vary (some omit
BaseQuantities), our design derives missing quantities from geometry and normalizes units — see
[[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]] and [[System Architecture]].

## Related Concepts
- [[BIM]] · [[Quantity Takeoff]] · [[BOQ]]

## Related Entities
- [[IfcOpenShell]] *(server-side parser)* · [[IFC.js]] *(client-side viewer)*

## Sources
- *None yet — pending domain ingest (buildingSMART IFC specification).*
