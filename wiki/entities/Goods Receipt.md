---
type: entity
entity_kind: other
aliases: [GRN, GR, Goods Receipt, Goods Received Note, ใบรับของ, ใบตรวจรับ]
summary: "A record of a delivery against a purchase order — the receiving leg of the 3-way match. It is an event (no lifecycle status); when it carries item/quantity/warehouse it auto-posts a stock-in move to Inventory."
keywords: [goods receipt, GRN, receiving, delivery, 3-way match, stock-in, inspection]
domain: construction-ai
importance: medium
source_count: 4
updated: 2026-06-10
tags: [entity, procurement, inventory, goods-receipt]
---

# Goods Receipt

A goods receipt (ใบรับของ / ใบตรวจรับ, GRN) records a **delivery against a [[Purchase Order]]**. It is
the **custody/receiving** leg of the 3-way match and is modelled as an **event** — it has no lifecycle
status of its own (per [[ADR-019-Procurement-Model]]).

## Data model
- **Fields:** `code`, `commitment_id` (the PO), `amount`, `received_on`, `note`; optional `item_id`,
  `quantity`, `warehouse_id`.
- **Inventory link:** when `item_id` / `quantity` / `warehouse_id` are present, recording the GRN
  **auto-posts a `receipt` stock move** to [[Inventory]] with `unit_cost = amount / quantity` — so
  receiving stock is a by-product of procurement (per [[ADR-020-Inventory-Model]]).

## How it links
- The **quantity leg** of the PO ↔ goods-receipt ↔ invoice match in [[Purchase To Pay]]; it sits
  between the [[Purchase Order]] and the [[Supplier Invoice]].
- Embodies [[Segregation of Duties]]: received/inspected by คลัง or หน้างาน (sometimes a
  คณะกรรมการตรวจรับ), distinct from ordering and paying.

## Sources
- [[ADR-019-Procurement-Model]] · [[ADR-020-Inventory-Model]] · [[Purchase To Pay]] · [[boq3D Platform Overview (TH)]]
