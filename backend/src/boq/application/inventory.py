"""Inventory use cases: item + warehouse masters (create / list / get / update); ports."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from boq.application.boq import AuditLogRepository
from boq.domain.inventory import (
    InventoryItem,
    InventoryStatus,
    ItemCodeConflict,
    ItemNotFound,
    SameWarehouseTransfer,
    StockLevel,
    StockMove,
    StockMoveKind,
    Warehouse,
    WarehouseCodeConflict,
    WarehouseNotFound,
    stock_levels,
)


@dataclass(slots=True)
class ItemDraft:
    code: str
    name: str
    unit: str


@dataclass(slots=True)
class WarehouseDraft:
    code: str
    name: str


class InventoryItemRepository(ABC):
    @abstractmethod
    async def create(self, *, org_id: UUID, draft: ItemDraft, actor_id: UUID) -> InventoryItem: ...

    @abstractmethod
    async def get_for_org(self, *, org_id: UUID, item_id: UUID) -> InventoryItem | None: ...

    @abstractmethod
    async def list_for_org(self, *, org_id: UUID) -> list[InventoryItem]: ...

    @abstractmethod
    async def code_exists(self, *, org_id: UUID, code: str) -> bool: ...

    @abstractmethod
    async def update(self, *, item: InventoryItem, actor_id: UUID) -> InventoryItem: ...


class WarehouseRepository(ABC):
    @abstractmethod
    async def create(self, *, org_id: UUID, draft: WarehouseDraft, actor_id: UUID) -> Warehouse: ...

    @abstractmethod
    async def get_for_org(self, *, org_id: UUID, warehouse_id: UUID) -> Warehouse | None: ...

    @abstractmethod
    async def list_for_org(self, *, org_id: UUID) -> list[Warehouse]: ...

    @abstractmethod
    async def code_exists(self, *, org_id: UUID, code: str) -> bool: ...

    @abstractmethod
    async def update(self, *, warehouse: Warehouse, actor_id: UUID) -> Warehouse: ...


class InventoryService:
    def __init__(
        self,
        *,
        items: InventoryItemRepository,
        warehouses: WarehouseRepository,
        audit: AuditLogRepository,
    ) -> None:
        self._items = items
        self._warehouses = warehouses
        self._audit = audit

    # --- Items ---

    async def create_item(self, *, org_id: UUID, draft: ItemDraft, actor_id: UUID) -> InventoryItem:
        if await self._items.code_exists(org_id=org_id, code=draft.code):
            raise ItemCodeConflict
        item = await self._items.create(org_id=org_id, draft=draft, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="inventory_item.create",
            entity_type="inventory_item",
            entity_id=item.id,
            before={},
            after={"code": item.code, "name": item.name, "unit": item.unit},
        )
        return item

    async def list_items(self, *, org_id: UUID) -> list[InventoryItem]:
        return await self._items.list_for_org(org_id=org_id)

    async def get_item(self, *, org_id: UUID, item_id: UUID) -> InventoryItem:
        item = await self._items.get_for_org(org_id=org_id, item_id=item_id)
        if item is None:
            raise ItemNotFound
        return item

    async def update_item(
        self,
        *,
        org_id: UUID,
        item_id: UUID,
        actor_id: UUID,
        name: str | None = None,
        unit: str | None = None,
        status: InventoryStatus | None = None,
    ) -> InventoryItem:
        item = await self.get_item(org_id=org_id, item_id=item_id)
        if name is not None:
            item.name = name
        if unit is not None:
            item.unit = unit
        if status is not None:
            item.status = status
        updated = await self._items.update(item=item, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="inventory_item.update",
            entity_type="inventory_item",
            entity_id=item_id,
            before={},
            after={"name": updated.name, "status": updated.status.value},
        )
        return updated

    # --- Warehouses ---

    async def create_warehouse(
        self, *, org_id: UUID, draft: WarehouseDraft, actor_id: UUID
    ) -> Warehouse:
        if await self._warehouses.code_exists(org_id=org_id, code=draft.code):
            raise WarehouseCodeConflict
        warehouse = await self._warehouses.create(org_id=org_id, draft=draft, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="warehouse.create",
            entity_type="warehouse",
            entity_id=warehouse.id,
            before={},
            after={"code": warehouse.code, "name": warehouse.name},
        )
        return warehouse

    async def list_warehouses(self, *, org_id: UUID) -> list[Warehouse]:
        return await self._warehouses.list_for_org(org_id=org_id)

    async def get_warehouse(self, *, org_id: UUID, warehouse_id: UUID) -> Warehouse:
        warehouse = await self._warehouses.get_for_org(org_id=org_id, warehouse_id=warehouse_id)
        if warehouse is None:
            raise WarehouseNotFound
        return warehouse

    async def update_warehouse(
        self,
        *,
        org_id: UUID,
        warehouse_id: UUID,
        actor_id: UUID,
        name: str | None = None,
        status: InventoryStatus | None = None,
    ) -> Warehouse:
        warehouse = await self.get_warehouse(org_id=org_id, warehouse_id=warehouse_id)
        if name is not None:
            warehouse.name = name
        if status is not None:
            warehouse.status = status
        updated = await self._warehouses.update(warehouse=warehouse, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="warehouse.update",
            entity_type="warehouse",
            entity_id=warehouse_id,
            before={},
            after={"name": updated.name, "status": updated.status.value},
        )
        return updated


@dataclass(slots=True)
class StockMoveDraft:
    item_id: UUID
    warehouse_id: UUID
    kind: StockMoveKind
    quantity: float  # signed: + into the warehouse, − out
    unit_cost: float | None = None
    occurred_on: date | None = None
    reference: str = ""
    note: str = ""


class StockMoveRepository(ABC):
    @abstractmethod
    async def add(self, *, draft: StockMoveDraft, actor_id: UUID) -> StockMove: ...

    @abstractmethod
    async def list_for_item(self, item_id: UUID) -> list[StockMove]: ...

    @abstractmethod
    async def list_for_org(self, *, org_id: UUID) -> list[StockMove]: ...


class StockService:
    def __init__(
        self,
        *,
        stock_moves: StockMoveRepository,
        items: InventoryItemRepository,
        warehouses: WarehouseRepository,
        audit: AuditLogRepository,
    ) -> None:
        self._stock_moves = stock_moves
        self._items = items
        self._warehouses = warehouses
        self._audit = audit

    async def _require_item(self, *, org_id: UUID, item_id: UUID) -> None:
        if await self._items.get_for_org(org_id=org_id, item_id=item_id) is None:
            raise ItemNotFound

    async def _require_warehouse(self, *, org_id: UUID, warehouse_id: UUID) -> None:
        if await self._warehouses.get_for_org(org_id=org_id, warehouse_id=warehouse_id) is None:
            raise WarehouseNotFound

    async def record_move(
        self,
        *,
        org_id: UUID,
        item_id: UUID,
        warehouse_id: UUID,
        kind: StockMoveKind,
        quantity: float,
        unit_cost: float | None,
        occurred_on: date | None,
        note: str,
        actor_id: UUID,
        reference: str = "manual",
    ) -> StockMove:
        await self._require_item(org_id=org_id, item_id=item_id)
        await self._require_warehouse(org_id=org_id, warehouse_id=warehouse_id)
        if kind is StockMoveKind.receipt:
            signed = abs(quantity)
        elif kind is StockMoveKind.issue:
            signed = -abs(quantity)
        else:  # adjustment — signed as given
            signed = quantity
        cost = unit_cost if kind in (StockMoveKind.receipt, StockMoveKind.adjustment) else None
        move = await self._stock_moves.add(
            draft=StockMoveDraft(
                item_id=item_id,
                warehouse_id=warehouse_id,
                kind=kind,
                quantity=signed,
                unit_cost=cost,
                occurred_on=occurred_on,
                reference=reference,
                note=note,
            ),
            actor_id=actor_id,
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="stock_move.record",
            entity_type="stock_move",
            entity_id=move.id,
            before={},
            after={"item_id": str(item_id), "kind": kind.value, "quantity": signed},
        )
        return move

    async def record_transfer(
        self,
        *,
        org_id: UUID,
        item_id: UUID,
        from_warehouse_id: UUID,
        to_warehouse_id: UUID,
        quantity: float,
        occurred_on: date | None,
        note: str,
        actor_id: UUID,
    ) -> list[StockMove]:
        await self._require_item(org_id=org_id, item_id=item_id)
        await self._require_warehouse(org_id=org_id, warehouse_id=from_warehouse_id)
        await self._require_warehouse(org_id=org_id, warehouse_id=to_warehouse_id)
        if from_warehouse_id == to_warehouse_id:
            raise SameWarehouseTransfer
        qty = abs(quantity)
        out_move = await self._stock_moves.add(
            draft=StockMoveDraft(
                item_id=item_id,
                warehouse_id=from_warehouse_id,
                kind=StockMoveKind.transfer_out,
                quantity=-qty,
                occurred_on=occurred_on,
                reference="transfer",
                note=note,
            ),
            actor_id=actor_id,
        )
        in_move = await self._stock_moves.add(
            draft=StockMoveDraft(
                item_id=item_id,
                warehouse_id=to_warehouse_id,
                kind=StockMoveKind.transfer_in,
                quantity=qty,
                occurred_on=occurred_on,
                reference="transfer",
                note=note,
            ),
            actor_id=actor_id,
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="stock_move.transfer",
            entity_type="inventory_item",
            entity_id=item_id,
            before={},
            after={
                "from": str(from_warehouse_id),
                "to": str(to_warehouse_id),
                "quantity": qty,
            },
        )
        return [out_move, in_move]

    async def list_moves(self, *, org_id: UUID, item_id: UUID) -> list[StockMove]:
        await self._require_item(org_id=org_id, item_id=item_id)
        return await self._stock_moves.list_for_item(item_id)

    async def stock_report(self, *, org_id: UUID) -> list[StockLevel]:
        return stock_levels(await self._stock_moves.list_for_org(org_id=org_id))
