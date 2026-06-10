---
type: adr
status: Accepted
summary: "Milestone 6 (Digital Twin) overlays live construction status on the IFC model: a `twin` bounded context with Zones derived from IFC storeys (per-zone % progress), a QC Issues register pinned to zones + specific elements, a project roll-up, and a 3D heatmap coloring the existing web-ifc viewer by zone progress + open-issue markers. Progress + quality twin (not earned-value) per the user's scope choice."
updated: 2026-06-09
tags: [adr, digital-twin, twin, progress, qc, viewer, milestone-6]
---

# ADR-021 — Digital Twin Model (zones, progress, QC issues, 3D heatmap)

## Decision
Milestone 6 (Digital Twin) adds a **`twin` bounded context** — a live data overlay on the IFC model
that links **geometry → progress → quality**. Scope confirmed with the user: **progress + QC issues**
(not earned value), **zones derived from IFC storeys**, **with a 3D heatmap**.

**Aggregates / entities:**
- **Zone** — a **project-level** twin unit, **derived from IFC storeys**. We already capture
  `element.storey` at parse time ([[ADR-…|takeoff]]); a *sync* reads the distinct storeys of the
  project's current (latest ready) model version and upserts `twin_zone` rows (create missing, never
  delete — progress is preserved). Carries `progress_percent` (0–100, set manually) and a derived
  `status` (`not_started` / `in_progress` / `complete`). Elements with no storey fall into an
  **"Unzoned"** bucket. Unique `(project_id, name)`.
- **Issue** — a **QC observation / defect / snag** pinned to a `zone` and optionally a **specific
  element** (`element_guid`, the IFC `GlobalId` the viewer can highlight). Fields: `title`,
  `description`, `severity (low|medium|high|critical)`, `status (open|in_progress|closed)`,
  `raised_on`. Audited.
- **Twin summary** — a project roll-up: overall **% complete** (average of zone progress; element-
  weighted later), zone count, and open-issue counts by severity.

**3D heatmap (M6.2):** color the existing web-ifc + three.js viewer by each element's zone progress
(red→amber→green) and flag elements that carry an **open issue**. The viewer already maps
`GlobalId`/`expressID` → mesh and swaps materials (highlighting), so the overlay reuses that: map
`element.ifc_guid → storey → zone.progress`, and mark the open-issue element GUIDs.

**API** (RBAC: `commercial_lead`/`admin` write, `viewer` read; mutations audited):
`POST /projects/{id}/twin/zones:sync`, `GET /projects/{id}/twin/zones`,
`PATCH /projects/{id}/twin/zones/{zone_id}` (progress); `POST`/`GET`/`PATCH`
`/projects/{id}/twin/issues`; `GET /projects/{id}/twin` (summary).

## Context
The platform already holds the three ingredients of a construction twin: the **IFC geometry** (web-ifc
viewer), **spatial structure** (`element.storey`), and **commercial state** (Cost Control). A Digital
Twin makes the model *live* — showing what is built, how complete, and where the quality problems are.
The user chose a **progress + quality** twin (over earned value) and **zones from storeys** (over per-
element or per-BOQ), so the twin is lightweight to maintain and maps cleanly onto the model. Earned
value is deliberately deferred — the budget/actual data (M3/M4) is already there to add it later.

## Alternatives
- **Per-element progress** — finest grain, but heavy to maintain manually; the user chose zones.
- **Per-BOQ-group units** — ties progress to priced lines, but doesn't map to geometry as cleanly as
  storeys; rejected for now.
- **Earned Value (4D+5D) now** — high value and the data exists, but the user chose the QC-issues
  track; EVM can be added as a later increment against the same Zone progress.
- **Progress as time-series snapshots** — needed for an S-curve / trend; deferred to M6.3. M6.1 stores
  current-state progress per zone (changes are captured in `audit_log`), snapshot table added later.
- **Separate QC module** — issues live *in* the twin (pinned to zones/elements) so the model is the
  single pane; a standalone QC app would fragment it.

## Consequences
- (+) A live twin overlaying progress + quality on the model; reuses storeys + the existing viewer.
- (+) New bounded context; **no changes to existing contexts** (reads elements/storeys only).
- (−) Zones depend on the IFC carrying storey data; elements without a storey are "Unzoned".
- (−) Progress is manual (no auto-derive from GRN/schedule yet) — acceptable for the twin MVP.
- (−) Larger surface; delivered in increments (M6.1 zones + progress + issues + dashboard →
  M6.2 3D heatmap → M6.3 progress snapshots / S-curve), each shipping runnable (§27).

## Status
Accepted (2026-06-09) — scope confirmed with the user: **progress + QC issues**, **zones from IFC
storeys**, **with a 3D heatmap**. Builds on the `takeoff` context (storeys) and the web-ifc viewer.
Implementation staged M6.1–M6.3. **M6.1 (zones + progress + issues + dashboard)** is delivered +
verified: a new `twin` context — `Zone` (synced from the project's latest-ready model storeys,
NULL → "Unzoned"; per-zone `progress_percent` with a derived `not_started|in_progress|complete`
status), `Issue` (QC defect pinned to a zone and/or element GUID; severity + open/in_progress/closed),
a pure `summarize()` roll-up (mean progress + open-issue counts by severity); `TwinService`
(sync / progress / issue CRUD / summary, project-ownership scoped); `twin_zone` + `twin_issue`
tables (migration `0019`); API `POST /projects/{id}/twin/zones/sync`, `GET .../zones`,
`PATCH .../zones/{id}`, `POST`/`GET .../issues`, `PATCH .../issues/{id}`, `GET /projects/{id}/twin`;
and a **Twin dashboard page** (status roll-up, zones with progress bars + inline % entry, QC issue
form + list with close/reopen), linked from the project page. ruff/mypy clean, **113 tests**
(+11 twin, incl. status derivation, mean roll-up, sync-from-storeys idempotent, ownership), `0019`
up/down on SQLite + PostgreSQL (enums dropped/recreated); deployed; API smoke (sync 2 storeys →
set 50% → issue → 25% roll-up → close) + browser e2e verified.
**M6.2 (3D heatmap)** is delivered + verified: a read-only `GET /projects/{id}/twin/heatmap` returns
per-element `{guid, zone_name, status, progress}` (mapped from each element's storey → zone) plus the
open-issue element GUIDs; the existing web-ifc viewer gained optional `colorByGuid` / `issueGuids`
props and colors each mesh by its IFC GlobalId (status palette gray/amber/green, **red overrides for
open-issue elements**), recoloring **in place** when the data changes (no model reload). The Twin page
shows the heatmap with a legend. No migration (read-only over existing tables). ruff/mypy clean,
**115 tests** (+2 heatmap: colors-by-zone + flags-issues, empty-without-model); deployed; API smoke
(82 elements → 26 complete / 56 not-started, issue GUID flagged) + browser e2e (Erdgeschoss → green,
roof/site gray, 4 exterior walls flagged → **red**) verified.
**M6.3 (progress snapshots / S-curve)** is delivered + verified — **Milestone 6 (Digital Twin) is
complete**: a `twin_snapshot` table (migration `0020`, unique `(project_id, captured_on)` — one per
day, upserted) records the project's overall progress over time; `POST /projects/{id}/twin/snapshots`
(captures the current roll-up for a date, default today) + `GET .../snapshots` feed an **actual
S-curve** rendered as a dependency-free SVG chart on the Twin page with a "Capture snapshot" button.
ruff/mypy clean, **117 tests** (+2: capture/list ordered + per-day upsert); `0020` up/down on SQLite +
PostgreSQL; deployed; API smoke (two dated captures → 25% then 50%, same-day re-capture upserts) +
browser e2e (seeded 10→30→50 + UI capture today → a rising S-curve) verified; all throwaway twin rows
cleaned. **Earned Value (PV/EV/AC, SPI/CPI) is intentionally deferred** — the budget/actual data exists
(M3/M4) to add it later as an opt-in increment. **Next milestone: M7 — AI Agent Workforce (§32).**

## Related Pages
- [[ADR-020-Inventory-Model]] · [[System Architecture]] · [[Database Schema]] · [[API Specification]] · [[Overview]] · [[Digital Twin]] · [[web-ifc]]
