---
type: entity
entity_kind: tool
aliases: [React]
summary: "UI library powering the frontend SPA (with Vite, TypeScript, Tailwind, TanStack Query)."
keywords: [react, spa, typescript, vite, tailwind, tanstack query, frontend]
domain: construction-ai
importance: high
source_count: 1
updated: 2026-06-08
tags: [entity, tool, frontend]
---

# React

A component-based UI library. **In this platform** it is the frontend single-page app (React 18 +
TypeScript), built with Vite, styled with TailwindCSS + shadcn-style components, with TanStack Query
for server state and React Router for routing — driving the whole commercial-lead workflow (projects,
IFC upload, BOQ generate/override/price/finalize/export, rate library, 3D viewer). See
[[ADR-007-React-Frontend]]. Served same-origin behind Nginx ([[ADR-014-Frontend-Container-Nginx-Proxy]]).

## Sources
- [[boq3D Platform Overview (TH)]] · [[ADR-007-React-Frontend]]
