"""Inventory bounded context — item + warehouse masters, stock moves, valuation.

Milestone 5 (ERP) implements multi-warehouse stock control (see [[ADR-020]]). On-hand and value are
derived by replaying an immutable stock-move ledger; valuation is a moving weighted average. This
module starts with the org-level item + warehouse masters (M5.1); stock moves follow in M5.2.
"""

from __future__ import annotations

import enum
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from uuid import UUID


class InventoryStatus(enum.StrEnum):
    active = "active"
    archived = "archived"


class StockMoveKind(enum.StrEnum):
    """A stock-ledger entry. ``receipt``/``transfer_in`` add quantity; ``issue``/``transfer_out``
    remove it; ``adjustment`` is a signed correction. Only ``receipt`` and positive ``adjustment``
    (with a unit cost) re-weight the item's moving-average cost."""

    receipt = "receipt"
    issue = "issue"
    adjustment = "adjustment"
    transfer_in = "transfer_in"
    transfer_out = "transfer_out"


@dataclass(slots=True)
class InventoryItem:
    """An org-level material master record tracked in stock."""

    id: UUID
    code: str
    name: str
    unit: str
    status: InventoryStatus


@dataclass(slots=True)
class Warehouse:
    """An org-level stock location."""

    id: UUID
    code: str
    name: str
    status: InventoryStatus


@dataclass(slots=True)
class StockMove:
    """One entry in the immutable stock ledger. ``quantity`` is signed: positive moves stock into
    the warehouse, negative out of it."""

    id: UUID
    item_id: UUID
    warehouse_id: UUID
    kind: StockMoveKind
    quantity: float
    unit_cost: float | None
    occurred_on: date | None = None
    reference: str = ""
    note: str = ""


@dataclass(slots=True)
class StockLevel:
    """Derived on-hand position for one (item, warehouse): quantity, moving-avg cost, and value."""

    item_id: UUID
    warehouse_id: UUID
    on_hand: float
    avg_cost: float
    value: float


def stock_levels(moves: Iterable[StockMove]) -> list[StockLevel]:
    """Replay the stock ledger (in the given order) to derive per (item, warehouse) the on-hand
    quantity and value. Cost is a per-item **moving weighted average**: each receipt / positive
    adjustment carrying a unit cost re-weights it; issues and transfers leave it unchanged (a
    transfer of the same item nets to zero on the item's total quantity, so the average holds)."""
    avg: dict[UUID, float] = {}
    qty_total: dict[UUID, float] = {}
    on_hand: dict[tuple[UUID, UUID], float] = {}
    for move in moves:
        key = (move.item_id, move.warehouse_id)
        on_hand[key] = on_hand.get(key, 0.0) + move.quantity
        prev_qty = qty_total.get(move.item_id, 0.0)
        new_qty = prev_qty + move.quantity
        if (
            move.quantity > 0
            and move.unit_cost is not None
            and move.kind in (StockMoveKind.receipt, StockMoveKind.adjustment)
            and new_qty > 0
        ):
            prev_avg = avg.get(move.item_id, 0.0)
            avg[move.item_id] = (prev_qty * prev_avg + move.quantity * move.unit_cost) / new_qty
        qty_total[move.item_id] = new_qty
    levels: list[StockLevel] = []
    for (item_id, warehouse_id), qty in on_hand.items():
        if abs(qty) < 1e-9:
            continue
        cost = avg.get(item_id, 0.0)
        levels.append(
            StockLevel(
                item_id=item_id,
                warehouse_id=warehouse_id,
                on_hand=qty,
                avg_cost=cost,
                value=qty * cost,
            )
        )
    return levels


class InventoryError(Exception):
    pass


class ItemNotFound(InventoryError):
    pass


class ItemCodeConflict(InventoryError):
    """Another item in the org already uses this code (codes are unique per org)."""


class WarehouseNotFound(InventoryError):
    pass


class WarehouseCodeConflict(InventoryError):
    """Another warehouse in the org already uses this code (codes are unique per org)."""


class SameWarehouseTransfer(InventoryError):
    """A stock transfer's source and destination warehouse must differ."""


class InsufficientStock(InventoryError):
    """Not enough on-hand at the warehouse to issue the requested quantity."""
