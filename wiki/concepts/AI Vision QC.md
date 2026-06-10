---
type: concept
aliases: [AI Vision QC, Vision QC, AI Vision]
summary: "Computer-vision quality control: detecting defects and verifying progress from site images/video, feeding the Digital Twin's QC-issue register and progress. A planned capability (CLAUDE.md §3) — not yet implemented."
keywords: [AI vision, vision QC, quality control, defect detection, progress verification, computer vision]
domain: construction-ai
importance: medium
source_count: 1
updated: 2026-06-10
tags: [concept, ai, vision, qc, digital-twin, planned]
---

# AI Vision QC

## Definition
**AI Vision QC** applies computer vision to site imagery (photos, 360° captures, drone/video) to
**detect defects** and **verify progress** automatically — raising QC issues and updating completion
without manual inspection.

> [!note] Planned, not yet built
> This is a roadmap capability (CLAUDE.md §3); there is **no implementation or ADR yet**. The
> [[Digital Twin]] already holds a manual **QC-issue register** and per-zone progress — the natural
> sink for vision-derived findings when this lands. Tracked in [[Open Questions]].

## Why It Matters
Manual QC and progress measurement are slow and subjective; vision automates the capture, feeding the
[[Digital Twin]] and giving [[AI Agents]] quality signals to surface. It closes the loop from physical
site → twin → cost/schedule.

## Related Concepts
- [[Digital Twin]] — where vision findings land (QC issues, progress)
- [[AI Agents]] — consume quality signals
- [[BIM]] · [[IFC]] — the model vision findings are pinned to

## Related Entities
- (no bounded context yet — planned)

## Sources
- Roadmap capability per CLAUDE.md §3; design pending — see [[Open Questions]].
