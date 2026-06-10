---
type: adr
status: Accepted
summary: "Classify BOQ items with UniFormat (elemental) as the base, plus a custom IFC→code mapping layer."
updated: 2026-06-07
tags: [adr, classification, uniformat, boq]
---

# ADR-012 — Classification: UniFormat + Custom Mapping

## Decision
Use **UniFormat** (ASTM E1557 elemental classification) as the **base** BOQ classification, plus a
**custom mapping layer** that maps [[IFC]] element types/properties → UniFormat codes (org-overridable).
See [[Uniformat]].

## Context
Confirmed by the owner. A model-driven [[BOQ]] benefits from an **elemental** classification:
UniFormat organizes by building element/system (A Substructure, B Shell, C Interiors, D Services,
E Equipment & Furnishings, F Special, G Sitework), which maps naturally from IFC element types
(IfcWall, IfcSlab, …). A custom mapping handles IFC-type→code rules and client-specific extensions.

## Alternatives
- **Uniclass 2015** (UK) — very granular, multi-table; heavier than needed for M1 and a less direct element map.
- **MasterFormat** (work-results) — organizes by trade/section, not elements; weaker fit for model-derived takeoff.
- **NRM** (UK measurement rules) — a measurement standard, complementary rather than a classification taxonomy.

## Consequences
- (+) Clean element→code mapping for automated takeoff; compact hierarchy; familiar in North America.
- (+) Custom mapping layer absorbs IFC-type rules and client tweaks without forking the standard.
- (−) UniFormat is coarser than Uniclass — fine for M1; if fine-grained output is later needed, add another `classification_system` + mapping rather than replace.

## Status
Accepted (owner-confirmed 2026-06-07) — implemented in Phase 2: a default UniFormat subset is seeded
as a global system, and the IFC→code mapping drives BOQ generation (see [[ADR-013-BOQ-Document-Model]]).

## Related Pages
- [[Uniformat]] · [[BOQ]] · [[Quantity Takeoff]] · [[Database Schema]]
