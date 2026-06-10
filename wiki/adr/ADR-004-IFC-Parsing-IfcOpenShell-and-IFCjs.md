---
type: adr
status: Accepted
summary: "Server-side IFC parsing with IfcOpenShell; client-side 3D viewing with IFC.js."
updated: 2026-06-07
tags: [adr, ifc, ifcopenshell, ifcjs, parsing]
---

# ADR-004 — IFC Parsing (IfcOpenShell server-side) + Viewing (IFC.js client-side)

## Decision
Use **[[IfcOpenShell]]** (Python) in the worker for **authoritative** element and quantity
extraction. Use **[[IFC.js]]** (web-ifc) in the React frontend **only** for in-browser 3D
visualization and element selection.

## Context
The owner confirmed IFC.js in the stack. IFC.js is excellent for browser rendering but is not the
right tool for repeatable, server-side quantity extraction on large models. Quantities drive
commercial decisions and must be computed once, server-side, deterministically, and audited.

## Alternatives
- **IFC.js for everything (parse in browser, send quantities up)** — untrusted client, memory-bound, non-deterministic across machines; rejected for authoritative data.
- **Commercial IFC SDK** — cost/licensing; unnecessary given IfcOpenShell's maturity.

## Consequences
- (+) Authoritative quantities, large-file handling, BaseQuantity reading + geometric fallback, unit normalization — all server-side.
- (+) Clear split: server = truth, client = visualization.
- (−) Two IFC libraries to maintain; geometry derivation (when BaseQuantities absent) needs careful validation.

## Status
Accepted — server-side parsing is required by the takeoff requirement; **IfcOpenShell** chosen as the implementation.

## Related Pages
- [[System Architecture]] · [[Requirements - IFC to BOQ Takeoff]] · [[IfcOpenShell]] · [[IFC.js]]
