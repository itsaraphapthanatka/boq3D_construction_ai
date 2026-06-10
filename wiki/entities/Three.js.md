---
type: entity
entity_kind: tool
aliases: [Three.js, three.js, three]
summary: "WebGL 3D library; renders the in-browser IFC model viewer."
keywords: [three.js, webgl, 3d, rendering, orbit controls, raycasting, viewer]
domain: construction-ai
importance: medium
source_count: 1
updated: 2026-06-08
tags: [entity, tool, frontend, 3d]
---

# Three.js

A WebGL 3D rendering library. **In this platform** it renders the client-side IFC viewer: geometry
streamed from [[web-ifc]] is built into three.js meshes, with orbit/zoom controls, lighting,
bounding-sphere camera fit, and raycast click-to-inspect. Loaded **lazily** so it doesn't weigh down
the main bundle. See [[ADR-016-Client-Side-IFC-Viewer]].

## Sources
- [[boq3D Platform Overview (TH)]] · [[ADR-016-Client-Side-IFC-Viewer]]
