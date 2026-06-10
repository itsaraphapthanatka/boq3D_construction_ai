---
type: adr
status: Accepted
summary: "Render IFC models in the browser with web-ifc (WASM) + three.js; serve the raw IFC via a same-origin endpoint; lazy-load the heavy viewer chunk."
updated: 2026-06-08
tags: [adr, frontend, ifc, viewer, three, web-ifc]
---

# ADR-016 — Client-Side IFC 3D Viewer (web-ifc + three.js)

## Decision
Render the uploaded IFC model in the browser:
- **web-ifc** (WebAssembly) parses the IFC and streams geometry; **three.js** renders it with
  orbit/zoom and **click-to-inspect** (raycast → expressID → `GetLine` → IFC type / name / GlobalId).
- The SPA fetches the raw IFC from a new same-origin endpoint **`GET /api/v1/models/{id}/file`**
  (authenticated + org-scoped; streams the stored bytes via the `StoragePort`).
- The viewer is **lazy-loaded** (`React.lazy`) so three.js + web-ifc (~512 KB gzip) form a separate
  chunk fetched only when the user opens the viewer — the main bundle stays ~79 KB gzip.
- `web-ifc.wasm` is copied to the static root at build (predev/prebuild) and loaded via
  `SetWasmPath("/")`. Models open with `COORDINATE_TO_ORIGIN: true`.

## Context
The viewer was deferred in Phase 3 (WASM, browser-only — not meaningfully testable headless). With a
real model in use (AC20-FZK-Haus, 102 elements) it became worth wiring. Parsing client-side keeps
server load low and reuses the already-stored IFC; **quantities remain server-authoritative** — the
viewer is for visual inspection + traceability, not measurement.

## Alternatives
- **web-ifc-three / @thatopen/components** — higher-level, but heavier and peer-coupled to specific
  three versions; using web-ifc + three directly pins cleanly to current three.
- **Server-side render to glTF/fragments** — adds a conversion pipeline + storage; deferred.

## Consequences
- (+) Interactive 3D view + element inspection in the browser; no extra server compute.
- (+) Lazy chunk keeps the main app lean; single-threaded WASM served same-origin (no COOP/COEP).
- (−) Very large models stress the browser (no geometry tiling/streaming yet) — fine at building scale.
- (−) Linking a picked element to *our* quantity records (by GlobalId) is future; v1 shows the IFC
  entity's own properties.

## Status
Accepted (2026-06-08). Implemented: `GET /models/{id}/file`, `frontend/src/components/IfcViewer.tsx`,
lazy-mount in `ModelPage`, wasm-copy build step. Verified in-browser on AC20-FZK-Haus (renders centred
with materials/site; click → `IfcSlab` "Dach-2"); backend + frontend gates green.

## Related Pages
- [[ADR-004-IFC-Parsing-IfcOpenShell-and-IFCjs]] · [[ADR-007-React-Frontend]] · [[API Specification]] · [[Quantity Takeoff]]
