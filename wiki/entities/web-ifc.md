---
type: entity
entity_kind: tool
aliases: [web-ifc, web-ifc-wasm]
summary: "WebAssembly IFC parser used to read geometry in the browser for the 3D viewer."
keywords: [web-ifc, wasm, ifc, geometry, that open engine, ifc.js, browser]
domain: construction-ai
importance: medium
source_count: 1
updated: 2026-06-08
tags: [entity, tool, frontend, ifc, 3d]
---

# web-ifc

A WebAssembly IFC parser/geometry engine (from the That Open Engine / [[IFC.js]] ecosystem). **In
this platform** it runs in the browser to parse the raw IFC (fetched from `GET /models/{id}/file`)
and stream mesh geometry into [[Three.js]] for the 3D viewer; models open with `COORDINATE_TO_ORIGIN`
to keep georeferenced coordinates within float precision. Server-side parsing/quantities still use
[[IfcOpenShell]] and remain authoritative — web-ifc is for visual inspection only. See
[[ADR-016-Client-Side-IFC-Viewer]] and [[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]].

## Sources
- [[boq3D Platform Overview (TH)]] · [[ADR-016-Client-Side-IFC-Viewer]]
