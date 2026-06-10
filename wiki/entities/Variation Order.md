---
type: entity
entity_kind: other
aliases: [VO, Variation, Variation Order, Change Order, ใบงานเพิ่ม-ลด, งานเพิ่ม-ลด]
summary: "An approved change order that revises the Cost Control budget baseline. A commercial/contract event owned by QS/PM — not a procurement document — which is why it stays in Cost Control while P2P documents move to Procurement."
keywords: [variation order, change order, VO, revised budget, scope change, approval, commercial]
domain: construction-ai
importance: high
source_count: 4
updated: 2026-06-10
tags: [entity, cost-control, variation, change-order]
---

# Variation Order

A variation order (ใบงานเพิ่ม-ลด, VO / change order) is an **approved change that revises the
[[Cost Control]] budget baseline**. It is a **commercial/contract** event owned by QS/PM — *not* a
procurement document — which is why [[ADR-025-Procurement-IA-Segregation-of-Duties]] keeps it in Cost
Control while the [[Purchase To Pay]] documents move to [[Procurement]].

## Data model & lifecycle
- **Header:** `code`, `description`, `status (draft → approved | rejected)`, `approved_at`.
- **Lines:** `cost_control_line_id` (**nullable** — a VO may add a brand-new scope line), `category`,
  `quantity`, `rate`, `amount` (**may be negative** for a de-scope / omission).
- Only an **approved** VO changes the budget: `revised budget = original budget + Σ approved
  variations` (per [[ADR-018-Cost-Control-Model]]). Revised budget then drives forecast (EAC) and
  variance.

## How it links
- Feeds the [[Cost Control]] report's revised budget — the contractual baseline the project is then
  measured against.
- Contrast with the procurement documents: a [[Purchase Order]] is *committed* cost and a
  [[Supplier Invoice]] is *actual* cost, whereas a VO changes the *budget* itself.
- [[Segregation of Duties]]: raised/owned by QS, authorized by ผู้มีอำนาจอนุมัติ / the client.

## Sources
- [[ADR-018-Cost-Control-Model]] · [[ADR-025-Procurement-IA-Segregation-of-Duties]] · [[Cost Control]] · [[boq3D Platform Overview (TH)]]
