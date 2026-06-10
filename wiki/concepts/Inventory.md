---
type: concept
aliases: [Inventory, Stock, Stock Control, Warehouse Management, คลังวัสดุ, สต็อก, สินค้าคงคลัง]
summary: "Multi-warehouse stock control: org-level item and warehouse masters, a stock-move ledger (receipt/issue/adjustment/transfer) whose on-hand and value are derived by replay, moving weighted-average valuation, and goods receipts that auto-post a stock-in — the first step of the ERP milestone."
keywords: [inventory, stock, warehouse, stock move, valuation, moving average, goods receipt, item master, on-hand, ERP]
domain: construction-ai
importance: high
source_count: 3
updated: 2026-06-10
tags: [concept, inventory, erp, stock, valuation, milestone-5]
---

# Inventory

## Definition
Inventory is multi-warehouse **stock control** — the bounded context (Milestone 5, ERP) that consumes
the deliveries recorded by [[Procurement]] and tracks what material is on hand and what it is worth
(per [[ADR-020-Inventory-Model]]). It is built from:

- **Item master** — an org-level material record (`code`, `name`, `unit`, status active|archived).
- **Warehouse master** — an org-level location (`code`, `name`, status).
- **Stock-move ledger** — every movement is a `StockMove` (`receipt | issue | adjustment |
  transfer_in | transfer_out`) per item per warehouse, with quantity + unit cost. **On-hand and value
  are derived by replaying the moves** — no denormalized balance that can drift. A transfer is a
  `transfer_out` from the source + a `transfer_in` to the destination (equal qty & cost).
- **Valuation** — **moving weighted average** per item: each inbound move re-weights the average
  (`((qty·avg) + (in_qty·in_cost)) / (qty + in_qty)`); issues leave at the current average.

## Why It Matters
- **Derive-from-ledger** makes stock auditable and reconstructable — the same pattern [[Cost Control]]
  uses for its cost report.
- **Goods-receipt auto stock-in** links M4 → M5: when a [[Goods Receipt]] carries item/quantity/
  warehouse, recording it **auto-posts a `receipt` move** (`unit_cost = amount / quantity`), so
  receiving stock is a by-product of [[Purchase To Pay]] rather than a separate task.
- **Moving-average value** is the cost basis a future issue-to-cost flow would charge to [[Cost Control]]
  — connecting what was bought to what it is worth on the books.

## Related Concepts
- [[Procurement]] — supplies deliveries (goods receipts) that become stock-in
- [[Purchase To Pay]] — the chain whose receiving leg feeds inventory
- [[Cost Control]] — consumes valuation as a cost basis
- [[Cost Estimation]] · [[BOQ]] — material quantities originate upstream

## Related Entities
- [[Goods Receipt]] — the procurement event that triggers a stock-in move
- The `inventory` bounded context (InventoryItem, Warehouse, StockMove) — see
  [[ADR-020-Inventory-Model]] and [[boq3D Platform Overview (TH)]].

## Sources
- [[ADR-020-Inventory-Model]] · [[ADR-019-Procurement-Model]] · [[boq3D Platform Overview (TH)]]
