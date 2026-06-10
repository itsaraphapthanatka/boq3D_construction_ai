---
type: concept
aliases: [Digital Twin, ดิจิทัลทวิน]
summary: "A live digital model of the project that mirrors site reality: zones derived from IFC storeys, per-zone progress, a QC-issue register, a 3D heatmap over the IFC viewer, progress snapshots forming an actual S-curve, and a planned-progress baseline that drives full Earned Value Management (EV/PV/CV/SV/CPI/SPI)."
keywords: [digital twin, zones, progress, QC issues, heatmap, S-curve, baseline, planned value, earned value, EVM, IFC, BIM, milestone-6]
domain: construction-ai
importance: high
source_count: 2
updated: 2026-06-10
tags: [concept, digital-twin, bim, progress, qc, milestone-6]
---

# Digital Twin

## Definition
A **digital twin** keeps a digital model in step with the physical build. In this platform
(Milestone 6, per [[ADR-021-Digital-Twin-Model]]) it is built from the [[IFC]] model: **zones** are
derived from IFC storeys, each carries **% progress** and a **QC-issue** register (issues pinned to
zones/elements), and a project roll-up summarizes status. A **3D heatmap** colors the [[IFC.js|web-ifc]]
viewer by zone progress (flagging open-issue elements red), and periodic **progress snapshots** form an
actual **S-curve**. A user-editable **planned-progress baseline** (the planned S-curve) overlays the
actual one and drives the schedule side of Earned Value (per [[ADR-030-Earned-Value]]).

## Why It Matters
A static [[BIM]] model says what *should* be built; the twin tracks what *is* — turning the model into
a control surface. It connects to [[Cost Control]] (progress vs spend) — its overall progress and a
planned baseline feed **full Earned Value Management** (EV/PV/CV/SV/CPI/SPI, [[ADR-030-Earned-Value]]),
so one view answers both *are we under cost?* (CPI) and *are we on schedule?* (SPI) — to
[[Quantity Takeoff]]/[[BOQ]] (zones map to scope), and is where [[AI Vision QC]] would feed automated
defect/progress detection, and where [[AI Agents]] surface schedule/quality signals.

## Related Concepts
- [[BIM]] · [[IFC]] — the model the twin is built from
- [[Cost Control]] — progress read against budget/actuals
- [[AI Vision QC]] · [[AI Agents]] — future automation over the twin

## Related Entities
- The `twin` bounded context (zones, issues, snapshots) — see [[ADR-021-Digital-Twin-Model]] and [[boq3D Platform Overview (TH)]].

## Sources
- [[ADR-021-Digital-Twin-Model]] · [[boq3D Platform Overview (TH)]]
