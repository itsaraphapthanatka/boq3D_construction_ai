---
type: entity
entity_kind: tool
aliases: ["ifcopenshell"]
summary: "Open-source Python/C++ library for parsing IFC and extracting geometry and quantities; our server-side takeoff engine."
keywords: [ifcopenshell, ifc parser, geometry, quantities, python]
domain: tooling
importance: high
source_count: 0
updated: 2026-06-07
tags: [tool, ifc, parser, backend]
---

# IfcOpenShell

Open-source (LGPL) library with Python bindings for reading/writing **[[IFC]]** and computing
geometry. Chosen as our **server-side** parser and quantity-extraction engine
([[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]]).

## Role in the platform
Runs inside the Arq worker ([[ADR-005-Async-Processing-Arq-Redis]]) on a thread/process executor (CPU-bound): iterates IFC elements,
reads IfcElementQuantity / BaseQuantities, derives quantities from geometry when missing, and
normalizes units to SI. Produces the authoritative element + quantity records that drive
[[Quantity Takeoff]] → [[BOQ]].

## Why this over IFC.js for extraction
Server-side parsing gives deterministic, repeatable, large-file-capable quantities — see the
tradeoff in [[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]]. [[IFC.js]] is used only for the browser viewer.

## Related Concepts
- [[IFC]] · [[Quantity Takeoff]]

## Related Entities
- [[IFC.js]]

## Sources
- Project decision: [[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]] *(library docs to be ingested).*
