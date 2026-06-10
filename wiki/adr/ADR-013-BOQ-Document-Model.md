---
type: adr
status: Accepted
summary: "A BOQ is a denormalized point-in-time document; overrides are audited + optimistically locked; finalize freezes it."
updated: 2026-06-08
tags: [adr, boq, audit, document]
---

# ADR-013 — BOQ Document Model (snapshot, audited overrides, finalize)

## Decision
A BOQ is generated as a **point-in-time document**. Each item **denormalizes** its classification
code/title and unit (no FK to the live code table), so later code-table edits never mutate an issued
bill. Generation aggregates element quantities by **(classification code, quantity kind, unit)**,
keeps the model-derived **`source_quantity`** alongside the editable **`quantity`**, and links the
contributing elements (`boq_item_element`) for traceability. **Overrides** require a reason, are
**optimistically locked** via `row_version`, and append a row to **`audit_log`**. **Finalize** flips
`draft → final` and rejects further edits.

## Context
Commercial BOQs are liability-bearing: every change must be attributable and an issued bill must be
stable. Denormalization makes the document self-contained; source-vs-override preserves the
model-derived truth; audit + finalize provide traceability and a lock.

## Alternatives
- **Normalized `boq_item → classification_code` FK** — couples the issued document to mutable
  reference data; rejected.
- **Hierarchical `boq_item` (`parent_id`)** — deferred; v1 groups flat by UniFormat code.
- **Mutable BOQ without finalize** — no point-in-time integrity; rejected.

## Consequences
- (+) Stable, auditable documents; clean element traceability; safe concurrent edits.
- (−) Code/title duplicated per item; re-generate (a new BOQ) to pick up classification changes.
- Cost rates are optional now; pricing is **Milestone 2 (Cost Estimation)**.

## Status
Accepted (2026-06-08) — implemented in Phase 2.

## Related Pages
- [[ADR-012-Classification-Uniformat]] · [[Database Schema]] · [[BOQ]] · [[Implementation Plan]]
