---
type: concept
aliases: ["Building Information Modeling", "Building Information Model"]
summary: "Building Information Modeling — the digital 3D-model-based process for designing, building, and operating assets; the data backbone for automated quantity takeoff."
keywords: [bim, building information modeling, 3d model, ifc, digital model, aec]
domain: bim
importance: high
source_count: 0
updated: 2026-06-07
tags: [bim, domain, stub]
---

# BIM

> [!info] Stub — unsourced
> No domain source ingested yet. The definition below is general background only (model knowledge,
> the lowest-priority tier per `CLAUDE.md` §2). Expand and cite on the next domain ingest;
> research items are tracked in [[Open Questions]].

## Definition
**Building Information Modeling (BIM)** is the process of creating and managing a shared digital 3D
model of a built asset, carrying geometry plus structured data (materials, properties,
relationships) across design, construction, and operation. It is the **data backbone** that makes
automated [[Quantity Takeoff]] and [[BOQ]] generation possible — quantities are derived from model
objects rather than measured by hand. Tool-neutral interchange commonly uses the open [[IFC]] schema.

## Why It Matters
For this vault's domain, BIM is the upstream source of truth: the richer and more correctly
classified the model, the more of the [[BOQ]] / [[Quantity Takeoff]] and cost workflow can be
automated. It connects to [[Digital Twin]] (the operational extension of BIM) and to
[[AI Vision QC]] (verifying built work against the model).

## Related Concepts
- [[Quantity Takeoff]] · [[BOQ]] · [[Digital Twin]]

## Related Entities
- [[IFC]] *(standard)*

## Sources
- *None yet — pending domain ingest.*
