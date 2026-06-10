---
type: adr
status: Accepted
summary: "Frontend UX/UI redesign into a unified enterprise design language (CLAUDE.md §26): a left-sidebar app shell, light+dark themes via CSS-variable tokens (cool-gray neutrals + indigo brand accent), Inter typography, higher information density, and a persisted theme toggle — all driven through the shadcn-style primitives so every page restyles at once."
updated: 2026-06-10
tags: [adr, design-system, frontend, ui, ux, theming, milestone-design]
---

# ADR-023 — Frontend Design System (sidebar shell, dark mode, indigo accent)

## Decision
Adopt a unified enterprise design language per [[CLAUDE.md]] §26 (Linear primary; Palantir Foundry;
Autodesk Construction Cloud; Notion). Implemented as a **design-system foundation** — tokens + shell +
shared primitives — so the restyle propagates to every page at once.

- **Tokens** (`src/index.css`, HSL CSS variables for light `:root` + dark `.dark`): **cool-gray**
  neutrals + an **indigo brand accent** (`--primary` ≈ indigo-600 light / brighter on dark), plus
  `--success` / `--warning`, a dedicated `--sidebar` surface, and a brand **focus ring** (`--ring` =
  primary). `color-scheme` set per theme so native controls/scrollbars follow.
- **App shell** (`Layout.tsx`): a persistent **left sidebar** (brand, icon nav with active state via
  `useLocation`, Appearance/theme toggle, role badge + sign-out). **Responsive** — sidebar on `md+`,
  a compact top bar + horizontal nav on mobile. Replaces the old centered top-nav.
- **Theming** (`lib/theme.tsx`): light/dark toggle, **persisted** (`localStorage`), system-preference
  default, applied by toggling `.dark` on `<html>`; `initTheme()` runs in `main.tsx` to avoid a flash.
- **Type + density**: **Inter** (Google Fonts, system-font fallback), tightened card padding
  (`p-6 → p-5`), 1px borders, subtle shadows, `tabular-nums` for figures — higher information density.
- **Primitives** (`button`, `card`, `badge`, `input`, `table`): token-driven, so the new language
  applies everywhere without touching individual pages. `darkMode: "class"` + `fontFamily.sans` +
  `sidebar`/`success`/`warning` colors added to `tailwind.config.js`.

## Context
The UI was the stock shadcn slate baseline — generic, light-only, top-nav, low density — not the
enterprise language §26 specifies. The platform now spans many sections (projects, BOQ, cost control,
procurement, inventory, digital twin, AI), which a left sidebar serves better than a top bar. Driving
the change through tokens + primitives is the highest-leverage, lowest-risk approach: one foundation
pass restyles all screens, and deep per-screen work can follow.

## Alternatives
- **Restyle the top bar in place** — less structural change, but doesn't scale to the section count;
  the user chose the sidebar.
- **Light-only / dark-first** — the user chose **light + dark with a toggle** (most flexible).
- **A heavier UI kit (MUI/Mantine/Ant)** — rejected; stays on the existing Tailwind + shadcn-style
  stack (§26), keeping bundle and control.
- **Per-screen redesign first** — rejected as the first pass; the token/shell foundation gives the
  biggest lift for the least risk, then screens are refined.

## Consequences
- (+) Every page gains the new look immediately (tokens + primitives); consistent, dense, professional.
- (+) Dark mode across the app; brand accent unifies primary actions / active nav / focus.
- (+) Clean seam for follow-up per-screen polish (tables, the BOQ/Twin pages, empty states).
- (−) Inter via Google Fonts adds an external font fetch (graceful system fallback if blocked); could
  self-host later.
- (−) The viewer's hard-coded scene background stays light for now — a later token-aware pass.

## Navigation IA update (2026-06-10)
Per the user, the navigation was restructured into **modules with sub-menus**:
- **Global sidebar grouped into modules** (collapsible-style sections): `Projects` · **Commercial**
  (Rate Library, Suppliers) · **Inventory** (Stock, Items, Warehouses). The single Inventory page was
  split into three routes (`/inventory/{stock,items,warehouses}`; `/inventory` → redirect to stock).
- **Project workspace** (`ProjectLayout`): opening a project shows a project header + a left
  **sub-menu** (Overview · Models · BOQ · Cost Control · Procurement · Digital Twin · AI) over an
  `<Outlet/>`. The former one-long-page `ProjectDetailPage` was split into focused sub-pages under
  `src/pages/project/*` (nested routes `/projects/:id/{·,models,boq,cost,procurement,twin,ai}`); the
  old page was removed. Responsive: sub-menu is a left column on `md+`, a scrollable bar on mobile.
- Delivered with 2 parallel sub-agents (project split; inventory split + Twin tweak) over a
  stub-file + nested-route scaffold I owned. Verified: typecheck + 6 tests + build green, **0 of 376
  `t()` keys missing**, browser e2e (grouped sidebar + project workspace navigating Overview→Cost
  Control with the real "Cost AC20" rendering); deployed.

## Status
Accepted (2026-06-10) — scope confirmed with the user: **left sidebar**, **light + dark toggle**,
**design-system foundation**, then **module nav + project workspace sub-pages** (above). Delivered +
verified: `npm run typecheck`/`test`/`build` green; browser e2e in both themes + the new IA;
deployed to the stack. Per-screen deep redesigns (tables, BOQ/Twin polish, empty states) are a
follow-up.

## Related Pages
- [[Design System]] · [[System Architecture]] · [[Overview]] · [[React]] · [[ADR-025-Procurement-IA-Segregation-of-Duties]] · [[boq3D Platform Overview (TH)]]
