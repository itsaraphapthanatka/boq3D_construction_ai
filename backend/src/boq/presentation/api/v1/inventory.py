"""Inventory endpoints: item + warehouse masters (Milestone 5.1)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from boq.application.inventory import (
    InventoryService,
    ItemDraft,
    StockService,
    WarehouseDraft,
)
from boq.domain.identity.entities import Role
from boq.domain.inventory import (
    InventoryItem,
    ItemCodeConflict,
    ItemNotFound,
    SameWarehouseTransfer,
    StockMove,
    StockMoveKind,
    Warehouse,
    WarehouseCodeConflict,
    WarehouseNotFound,
)
from boq.presentation.api.v1.schemas import (
    ItemCreateRequest,
    ItemResponse,
    ItemUpdateRequest,
    StockLevelResponse,
    StockMoveCreateRequest,
    StockMoveResponse,
    StockTransferCreateRequest,
    WarehouseCreateRequest,
    WarehouseResponse,
    WarehouseUpdateRequest,
)
from boq.presentation.dependencies import (
    CurrentUser,
    get_current_user,
    get_inventory_service,
    get_stock_service,
    require_roles,
)

router = APIRouter(tags=["inventory"])

_NOT_FOUND = status.HTTP_404_NOT_FOUND
_CONFLICT = status.HTTP_409_CONFLICT
_BAD_REQUEST = status.HTTP_400_BAD_REQUEST


def _item_response(item: InventoryItem) -> ItemResponse:
    return ItemResponse(
        id=item.id, code=item.code, name=item.name, unit=item.unit, status=item.status
    )


def _warehouse_response(warehouse: Warehouse) -> WarehouseResponse:
    return WarehouseResponse(
        id=warehouse.id, code=warehouse.code, name=warehouse.name, status=warehouse.status
    )


def _move_response(move: StockMove) -> StockMoveResponse:
    return StockMoveResponse(
        id=move.id,
        item_id=move.item_id,
        warehouse_id=move.warehouse_id,
        kind=move.kind,
        quantity=move.quantity,
        unit_cost=move.unit_cost,
        occurred_on=move.occurred_on,
        reference=move.reference,
        note=move.note,
    )


@router.post(
    "/inventory/items",
    response_model=ItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an inventory item (material master)",
)
async def create_item(
    body: ItemCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: InventoryService = Depends(get_inventory_service),
) -> ItemResponse:
    try:
        item = await service.create_item(
            org_id=user.org_id,
            draft=ItemDraft(code=body.code, name=body.name, unit=body.unit),
            actor_id=user.id,
        )
    except ItemCodeConflict as exc:
        raise HTTPException(
            status_code=_CONFLICT, detail="An item with this code already exists"
        ) from exc
    return _item_response(item)


@router.get("/inventory/items", response_model=list[ItemResponse])
async def list_items(
    user: CurrentUser = Depends(get_current_user),
    service: InventoryService = Depends(get_inventory_service),
) -> list[ItemResponse]:
    return [_item_response(i) for i in await service.list_items(org_id=user.org_id)]


@router.patch("/inventory/items/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: UUID,
    body: ItemUpdateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: InventoryService = Depends(get_inventory_service),
) -> ItemResponse:
    try:
        item = await service.update_item(
            org_id=user.org_id,
            item_id=item_id,
            actor_id=user.id,
            name=body.name,
            unit=body.unit,
            status=body.status,
        )
    except ItemNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Item not found") from exc
    return _item_response(item)


@router.post(
    "/inventory/warehouses",
    response_model=WarehouseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a warehouse (stock location)",
)
async def create_warehouse(
    body: WarehouseCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: InventoryService = Depends(get_inventory_service),
) -> WarehouseResponse:
    try:
        warehouse = await service.create_warehouse(
            org_id=user.org_id,
            draft=WarehouseDraft(code=body.code, name=body.name),
            actor_id=user.id,
        )
    except WarehouseCodeConflict as exc:
        raise HTTPException(
            status_code=_CONFLICT, detail="A warehouse with this code already exists"
        ) from exc
    return _warehouse_response(warehouse)


@router.get("/inventory/warehouses", response_model=list[WarehouseResponse])
async def list_warehouses(
    user: CurrentUser = Depends(get_current_user),
    service: InventoryService = Depends(get_inventory_service),
) -> list[WarehouseResponse]:
    return [_warehouse_response(w) for w in await service.list_warehouses(org_id=user.org_id)]


@router.patch("/inventory/warehouses/{warehouse_id}", response_model=WarehouseResponse)
async def update_warehouse(
    warehouse_id: UUID,
    body: WarehouseUpdateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: InventoryService = Depends(get_inventory_service),
) -> WarehouseResponse:
    try:
        warehouse = await service.update_warehouse(
            org_id=user.org_id,
            warehouse_id=warehouse_id,
            actor_id=user.id,
            name=body.name,
            status=body.status,
        )
    except WarehouseNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Warehouse not found") from exc
    return _warehouse_response(warehouse)


# --- Stock moves + valuation (Milestone 5.2) ---


@router.post(
    "/inventory/items/{item_id}/moves",
    response_model=StockMoveResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a stock move (receipt / issue / adjustment) for an item",
)
async def record_stock_move(
    item_id: UUID,
    body: StockMoveCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: StockService = Depends(get_stock_service),
) -> StockMoveResponse:
    try:
        move = await service.record_move(
            org_id=user.org_id,
            item_id=item_id,
            warehouse_id=body.warehouse_id,
            kind=StockMoveKind(body.kind),
            quantity=body.quantity,
            unit_cost=body.unit_cost,
            occurred_on=body.occurred_on,
            note=body.note,
            actor_id=user.id,
        )
    except ItemNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Item not found") from exc
    except WarehouseNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Warehouse not found") from exc
    return _move_response(move)


@router.get("/inventory/items/{item_id}/moves", response_model=list[StockMoveResponse])
async def list_stock_moves(
    item_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: StockService = Depends(get_stock_service),
) -> list[StockMoveResponse]:
    try:
        moves = await service.list_moves(org_id=user.org_id, item_id=item_id)
    except ItemNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Item not found") from exc
    return [_move_response(m) for m in moves]


@router.post(
    "/inventory/transfers",
    response_model=list[StockMoveResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Transfer stock of an item between two warehouses",
)
async def record_transfer(
    body: StockTransferCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: StockService = Depends(get_stock_service),
) -> list[StockMoveResponse]:
    try:
        moves = await service.record_transfer(
            org_id=user.org_id,
            item_id=body.item_id,
            from_warehouse_id=body.from_warehouse_id,
            to_warehouse_id=body.to_warehouse_id,
            quantity=body.quantity,
            occurred_on=body.occurred_on,
            note=body.note,
            actor_id=user.id,
        )
    except ItemNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Item not found") from exc
    except WarehouseNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Warehouse not found") from exc
    except SameWarehouseTransfer as exc:
        raise HTTPException(
            status_code=_BAD_REQUEST, detail="Source and destination warehouses must differ"
        ) from exc
    return [_move_response(m) for m in moves]


@router.get(
    "/inventory/stock",
    response_model=list[StockLevelResponse],
    summary="On-hand quantity + moving-average valuation per item per warehouse",
)
async def stock_report(
    user: CurrentUser = Depends(get_current_user),
    stock: StockService = Depends(get_stock_service),
    inventory: InventoryService = Depends(get_inventory_service),
) -> list[StockLevelResponse]:
    levels = await stock.stock_report(org_id=user.org_id)
    items = {i.id: i for i in await inventory.list_items(org_id=user.org_id)}
    warehouses = {w.id: w for w in await inventory.list_warehouses(org_id=user.org_id)}
    rows: list[StockLevelResponse] = []
    for level in levels:
        item = items.get(level.item_id)
        warehouse = warehouses.get(level.warehouse_id)
        if item is None or warehouse is None:  # pragma: no cover — defensive
            continue
        rows.append(
            StockLevelResponse(
                item_id=level.item_id,
                item_code=item.code,
                item_name=item.name,
                unit=item.unit,
                warehouse_id=level.warehouse_id,
                warehouse_code=warehouse.code,
                warehouse_name=warehouse.name,
                on_hand=level.on_hand,
                avg_cost=level.avg_cost,
                value=level.value,
            )
        )
    rows.sort(key=lambda r: (r.item_code, r.warehouse_code))
    return rows
