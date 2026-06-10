---
type: adr
status: Accepted
summary: "Earned Value (full EVM): join the Digital Twin's progress + Cost Control's budget/actuals + a planned-progress baseline. Cost — EV = progress × budget, CV = EV − AC, CPI = EV ÷ AC. Schedule — PV interpolated from the baseline S-curve, SV = EV − PV, SPI = EV ÷ PV. Cost side shipped first (read-only); schedule side added the twin_baseline_point table (migration 0024) + GET/PUT /twin/baseline."
updated: 2026-06-10
tags: [adr, digital-twin, cost-control, earned-value, evm, milestone-6]
---

# ADR-030 — Earned Value (EVM: cost + schedule)

## Decision
Compute project **Earned Value Management** metrics by joining three read models — the
[[Digital Twin]]'s **overall progress**, [[Cost Control]]'s **budget + actuals**, and a
**planned-progress baseline**.

**Cost side** (no new state; shipped first):
- **EV** = `overall_progress × budget`; **AC** = Σ cost-control `actual_total`; **BAC** = Σ `revised_budget_total`.
- **CV** = `EV − AC` (neg ⇒ over cost); **CPI** = `EV ÷ AC` (>1 ⇒ under cost; null when AC = 0).

**Schedule side** (adds the baseline):
- The **baseline** is the planned S-curve — an ordered set of `(planned_on, planned_pct)` points per project.
- **planned_progress(as-of)** is **linearly interpolated** between the surrounding points (clamped to the
  first/last point outside the range; `0` with no baseline).
- **PV** = `planned_progress × budget`; **SV** = `EV − PV` (neg ⇒ behind schedule);
  **SPI** = `EV ÷ PV` (>1 ⇒ ahead of schedule; null when PV = 0).

`GET /projects/{id}/twin/earned-value` (viewer) returns all of EV / PV / AC / CV / SV / CPI / SPI.
`GET/PUT /projects/{id}/twin/baseline` read / replace the baseline (PUT = admin · commercial_lead,
**full-replace** semantics, audited `twin.set_baseline`). The **Earned value (EVM)** card shows the
metrics (the schedule rows appear once a baseline exists); the **Planned baseline** editor adds/removes
points; the S-curve overlays **planned (dashed)** vs **actual (solid)** on a shared date axis. Pure
functions hold the math (`compute_earned_value`, `planned_pct_at`); `EarnedValueService` composes
`TwinService` + `CostControlService`.

## Context
[[ADR-021-Digital-Twin-Model]] deferred Earned Value entirely. The **cost half** shipped first as a thin
join over data on hand — it closes the loop *progress ↔ cost* (is the money spent buying the work done?)
with no new state. The **schedule half** was deferred only because no *planned* curve existed: the twin
tracked the *actual* S-curve but nothing planned to compare against. This ADR's second step captures that
planned curve as a small, user-editable baseline, completing EVM (PV → SV / SPI).

## Alternatives
- **Full EVM in one step** — not how it shipped; the cost side needed no migration and delivered the
  headline signal immediately, so it went first and the baseline followed as a clean increment.
- **Derive the baseline from a project schedule / BOQ sequencing** — rejected for v1; there is no
  schedule/Gantt model yet. Explicit `(date, %)` points are the minimal honest input and map 1:1 to the
  S-curve the user already sees.
- **Store PV/SV/SPI** — rejected; derive on read (only the baseline points are persisted, nothing computed).
- **Baseline as an append/versioned log** — rejected for v1; PUT replaces the whole set (simplest correct
  editor). Re-baselining history (keeping superseded baselines) is a future option.

## Consequences
- (+) Full EVM — one card answers both *"is spend earning progress?"* (CPI) and *"are we on schedule?"* (SPI).
- (+) Graceful degradation: no baseline ⇒ PV 0, SPI null, schedule rows hidden; the cost side is unaffected.
- (+) Pure `planned_pct_at` is trivially testable (interpolation, clamping, ordering, empty).
- (−) Project-level, single currency (first cost control), **linear** interpolation between points.
- (−) Baseline is hand-entered; no automatic link to a schedule yet (see Alternatives).

## Status
Accepted (2026-06-10) — full EVM implemented + verified + deployed.
- **Cost side:** `compute_earned_value`, `EarnedValueService`, `GET /twin/earned-value`, EV card.
- **Schedule side:** `BaselinePoint` + `planned_pct_at` (domain), `BaselineRepository` +
  `TwinService.list_baseline/set_baseline` (application, audited), `twin_baseline_point` table
  (**migration 0024**, FK→project cascade + index), `GET/PUT /twin/baseline`, EV card PV/SV/SPI +
  **Planned baseline** editor + planned-vs-actual S-curve overlay (EN/TH).
- **Verified:** ruff + mypy + **161 pytest** (10 new — SV/SPI ahead/behind, no-baseline ⇒ null SPI,
  `planned_pct_at` empty/interpolate/clamp/unsorted, baseline round-trip + project-ownership);
  migration 0024 up/down on SQLite **and** PostgreSQL (throwaway DB, correct DDL); frontend typecheck +
  **27 vitest** (new i18n-parity test across every message module) + build + EN/TH parity 0 missing;
  deployed (real DB at 0024). Browser e2e on Demo Tower: added a 0 %→100 % baseline → live
  **PV 344,252 / SV −344,252 / SPI 0** (behind, since actual progress is 0 %), planned dashed curve
  overlays the actual point; **Remove** path works; test data cleaned (baseline restored to empty).

## Related Pages
- [[ADR-021-Digital-Twin-Model]] · [[ADR-018-Cost-Control-Model]] · [[ADR-029-Portfolio-Dashboard]]
- [[Digital Twin]] · [[Cost Control]] · [[Overview]]

## Sources
- [[ADR-021-Digital-Twin-Model]] (progress, the deferral) · [[ADR-018-Cost-Control-Model]] (budget/actual)
- Code: `backend/src/boq/domain/twin.py` (`planned_pct_at`), `backend/src/boq/application/earned_value.py`,
  `backend/src/boq/application/twin.py`, `backend/alembic/versions/0024_twin_baseline.py`,
  `backend/src/boq/presentation/api/v1/twin.py`, `frontend/src/pages/TwinPage.tsx`
