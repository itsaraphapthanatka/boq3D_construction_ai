---
type: entity
entity_kind: tool
aliases: ["IFC.js", "web-ifc", "that-open"]
summary: "JavaScript/WASM toolkit for parsing and rendering IFC in the browser; our client-side 3D viewer."
keywords: [ifc.js, web-ifc, three.js, viewer, frontend, wasm]
domain: tooling
importance: medium
source_count: 0
updated: 2026-06-07
tags: [tool, ifc, frontend, viewer]
---

# IFC.js

JavaScript/WebAssembly toolkit (a.k.a. web-ifc / That Open) for parsing and **rendering IFC models in
the browser** on top of Three.js. Confirmed in the stack; used as the **client-side 3D viewer**
([[ADR-007-React-Frontend]]).

## Role in the platform
In the React SPA, IFC.js renders the uploaded model and lets the commercial lead select elements and
see their quantities. It is **not** used for authoritative quantity extraction — that is done
server-side by [[IfcOpenShell]] ([[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]]).

## Related Concepts
- [[IFC]] · [[BIM]]

## Related Entities
- [[IfcOpenShell]] · [[React|React frontend]]

## Sources
- Project decision: [[ADR-007-React-Frontend]], [[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]].
