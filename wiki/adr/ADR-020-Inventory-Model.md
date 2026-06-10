---
type: adr
status: Accepted
summary: "Milestone 5 (ERP) starts with multi-warehouse Inventory: org-level item + warehouse masters, a stock-move ledger (receipt/issue/adjustment/transfer) per item per warehouse, moving-weighted-average valuation, and goods receipts (M4.4) extended with item/quantity to auto-post a stock-in move."
updated: 2026-06-09
tags: [adr, erp, inventory, stock, valuation, milestone-5]
---

# ADR-020 — Inventory Model (items, warehouses, stock moves, valuation)

## Decision
Milestone 5 (ERP) begins with a **`inventory` bounded context** — multi-warehouse stock control that
consumes the deliveries recorded by Procurement ([[ADR-019-Procurement-Model]]).

**Aggregates / entities:**
- **InventoryItem** — an **org-level material master**: `code`, `name`, `unit`, `status (active|archived)`.
  Unique `(org_id, code)`.
- **Warehouse** — an **org-level location master**: `code`, `name`, `status`. Unique `(org_id, code)`.
- **StockMove** — the stock ledger: `item_id`, `warehouse_id`, `kind (receipt|issue|adjustment|
  transfer_in|transfer_out)`, `quantity`, `unit_cost`, `occurred_on`, `reference`, `note`. On-hand
  and value are **derived by replaying moves** (no denormalized balance to drift). A **transfer** is a
  `transfer_out` from the source warehouse + a `transfer_in` to the destination (equal qty & cost).
- **Valuation** — **moving weighted average** per item: on each inbound move the average unit cost is
  re-weighted `((qty·avg) + (in_qty·in_cost)) / (qty + in_qty)`; issues leave at the current average.
  On-hand quantity is tracked per `(item, warehouse)`; value = warehouse qty × the item's moving avg.

**Procurement → Inventory link (the M4 choice):** `goods_receipt` is extended with optional
`item_id` / `quantity` / `warehouse_id`. When present, recording a GRN **auto-posts a `receipt`
stock move** (`unit_cost = amount / quantity`) — so receiving stock is a byproduct of procurement.

**API** (RBAC: `commercial_lead`/`admin` write, `viewer` read; mutations audited): `/inventory/items`,
`/inventory/warehouses` (CRUD), `/inventory/items/{id}/moves` (record move + per-warehouse on-hand),
`/inventory/stock` (on-hand + valuation report).

## Context
M4 records *that* goods were delivered (a value against a PO). ERP needs *what* is on hand, *where*,
and *what it's worth* — inventory. Deriving balances from an immutable move ledger keeps history
auditable (consistent with [[ADR-013-BOQ-Document-Model]]) and makes moving-average valuation a pure
replay. The user chose multi-warehouse + valuation, and GRN-driven auto stock-in, so receiving feeds
inventory directly rather than via manual entry.

## Alternatives
- **Denormalized on-hand balance** — faster reads, but drifts and hides history; rejected for a
  derive-from-ledger model (cache later if needed).
- **FIFO / standard cost** — FIFO needs layer tracking; standard needs variance accounting. Moving
  weighted average is the pragmatic construction default; revisit per-item if required.
- **Single location** — the user chose multi-warehouse; on-hand is per `(item, warehouse)`.
- **No procurement link (manual moves only)** — the user chose auto stock-in from goods receipts.

## Consequences
- (+) Real stock control feeding off procurement; auditable move ledger; valuation is a pure function.
- (+) New bounded context; the only change to existing contexts is optional `goods_receipt` columns.
- (−) Replay-based on-hand is O(moves) per item — fine at this scale; add a periodic snapshot if needed.
- (−) Larger surface; delivered in increments (M5.1 item+warehouse masters → M5.2 stock moves + on-hand
  + valuation → M5.3 GRN auto stock-in), each shipping runnable (§27).

## Status
Accepted (2026-06-09) — scope confirmed with the user: **multi-warehouse inventory with valuation**, and
**goods receipts extended with item/qty for auto stock-in**. Builds on [[ADR-019-Procurement-Model]].
Implementation staged M5.1–M5.3. **M5.1 (item + warehouse masters)** is delivered + verified: the
`inventory` context with `InventoryItem` + `Warehouse` org masters (active/archived, unique
`(org_id, code)`), an `InventoryService` (create/list/get/update for both), `/inventory/items` +
`/inventory/warehouses` API, and an Inventory page (two master tables + archive). ruff/mypy clean,
**89 tests** (+5 inventory), `0016` up/down on SQLite + PostgreSQL; deployed; browser-verified.
**M5.2 (stock moves + on-hand + moving-average valuation)** is delivered + verified: a `StockMove`
ledger (`receipt`/`issue`/`adjustment`/`transfer_in`/`transfer_out`), a pure `stock_levels()` replay
deriving per-`(item, warehouse)` on-hand and per-item moving-average cost, a `StockService`
(record move / transfer / list moves / stock report), `/inventory/items/{id}/moves`,
`/inventory/transfers`, `/inventory/stock` API, and an Inventory page stock section (on-hand +
valuation table, record-move form, transfer form). Replay order is fixed by an app-assigned
monotonic `stock_move.seq` (a transfer's out/in pair shares one transaction, and the moving average
is order-dependent when issues interleave between receipts). ruff/mypy clean, **98 tests**
(+9 stock, incl. order-dependence + multi-warehouse), `0017` up/down on SQLite + PostgreSQL (enum
`stock_move_kind` dropped/recreated); deployed; API smoke + browser verified (receipt 100 → issue →
transfer 40 ⇒ WH-A 60 @ 50 = 3,000, WH-B 40 @ 50 = 2,000; transfer keeps the average).
**M5.3 (goods-receipt auto stock-in)** is delivered + verified — **Milestone 5 (Inventory) is complete**:
`goods_receipt` gains optional `item_id` / `quantity` / `warehouse_id` (migration `0018`, plain UUID
columns — app-validated, like `cost_control.boq_id`); when all three are present, `GoodsReceiptService`
auto-posts a `receipt` move at `unit_cost = amount / quantity` via `StockService` (reusing its
validation/signing/audit) in the **same session** — so an invalid item/warehouse raises and rolls the
GRN back too (atomic). The Cost Control page's Goods Receipts card gained optional item/warehouse/qty
inputs + a Stock-in column. The all-three-or-none rule is enforced in the request schema (`422`); bad
item/warehouse → `404`. ruff/mypy clean, **102 tests** (+4: auto stock-in math, no-fields posts no
move, unknown-warehouse rollback, unknown-item), `0018` up/down on SQLite + PostgreSQL; deployed
(0018 auto-applied); API smoke (CC→PO→GRN 500/100 ⇒ stock 100 @ 5 = 500; partial→422; bad item→404 +
rollback) + browser e2e (GRN with stock-in on the Cost Control page → Inventory shows 100 @ 5 = 500)
verified; all throwaway data cleaned. **Next: Milestone 6 — Digital Twin (§32).**

### Concurrency note (`stock_move.seq`)
`seq` is assigned `MAX(seq)+1` per insert. At the current single-tenant commercial-lead scale writes
are effectively serial; under true concurrency two inserts could race for the same `seq`. If that
materialises, switch to a PostgreSQL identity/sequence (kept off the dual-DB test path for now) or a
per-write advisory lock. Tracked in [[Open Questions]].

## Related Pages
- [[ADR-019-Procurement-Model]] · [[ADR-018-Cost-Control-Model]] · [[Database Schema]] · [[API Specification]] · [[Overview]]
