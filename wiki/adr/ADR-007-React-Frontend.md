---
type: adr
status: Accepted
summary: "Frontend is a React + TypeScript SPA styled with TailwindCSS and shadcn/ui, with React Query and the IFC.js viewer."
updated: 2026-06-07
tags: [adr, frontend, react, typescript, tailwind, shadcn]
---

# ADR-007 — React Frontend (Tailwind + shadcn/ui)

## Decision
Build the UI as a **React + TypeScript** SPA: **TailwindCSS** for styling, **shadcn/ui** for
components, **React Query** for server state, a typed API client generated from OpenAPI, and
**[[IFC.js]]** for the embedded 3D viewer.

## Context
Confirmed by the owner. The primary user is a commercial lead doing a review-heavy workflow (dense
tables, overrides, 3D inspection); Tailwind + shadcn/ui give an accessible, information-dense,
non-marketing UI consistent with CLAUDE.md's UI principles. IFC.js requires a JS/TS frontend.

## Alternatives
- **MUI / Ant Design** — batteries-included, but heavier theming and a more opinionated look than the utility-first Tailwind + shadcn approach.
- **Next.js (SSR)** — useful if SSR/SEO mattered; this is an authenticated internal tool, so a static-built SPA behind Nginx is simpler (and an easy later upgrade).
- **Vue/Angular** — fine, but React pairs best with IFC.js examples.

## Consequences
- (+) Rich interactivity, typed end-to-end via OpenAPI codegen, accessible components, strong viewer support.
- (+) shadcn/ui is copy-in (not a heavy runtime dependency) → full control over components.
- (−) SPA auth/token handling needs care (see [[Security Architecture]]); Tailwind class discipline needed to avoid sprawl.

## Status
Accepted (owner-confirmed 2026-06-07): React + TypeScript + TailwindCSS + shadcn/ui + React Query.
Implemented in Phase 3 (`frontend/`, Vite SPA) — UI components follow the shadcn pattern (cva + cn)
rather than the shadcn CLI; the IFC.js 3D viewer is deferred (placeholder panel).

## Related Pages
- [[System Architecture]] · [[API Specification]] · [[IFC.js]]
