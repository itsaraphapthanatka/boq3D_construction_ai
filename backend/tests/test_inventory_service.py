from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.inventory import (
    InventoryService,
    ItemDraft,
    StockService,
    WarehouseDraft,
)
from boq.domain.inventory import (
    InventoryStatus,
    ItemCodeConflict,
    ItemNotFound,
    SameWarehouseTransfer,
    StockMove,
    StockMoveKind,
    WarehouseCodeConflict,
    WarehouseNotFound,
    stock_levels,
)
from boq.infrastructure.boq import SqlAlchemyAuditLogRepository
from boq.infrastructure.db.session import Database
from boq.infrastructure.inventory import (
    SqlAlchemyInventoryItemRepository,
    SqlAlchemyStockMoveRepository,
    SqlAlchemyWarehouseRepository,
)


def _service(session: AsyncSession) -> InventoryService:
    return InventoryService(
        items=SqlAlchemyInventoryItemRepository(session),
        warehouses=SqlAlchemyWarehouseRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


def _stock_service(session: AsyncSession) -> StockService:
    return StockService(
        stock_moves=SqlAlchemyStockMoveRepository(session),
        items=SqlAlchemyInventoryItemRepository(session),
        warehouses=SqlAlchemyWarehouseRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


async def _seed_item_two_warehouses(
    database: Database, org_id: UUID, actor_id: UUID
) -> tuple[UUID, UUID, UUID]:
    """Create one item + two warehouses; return (item_id, wh1_id, wh2_id)."""
    async with database.sessionmaker() as session:
        service = _service(session)
        item = await service.create_item(
            org_id=org_id,
            draft=ItemDraft(code="CEM", name="Cement OPC", unit="bag"),
            actor_id=actor_id,
        )
        wh1 = await service.create_warehouse(
            org_id=org_id, draft=WarehouseDraft(code="WH1", name="Main Store"), actor_id=actor_id
        )
        wh2 = await service.create_warehouse(
            org_id=org_id, draft=WarehouseDraft(code="WH2", name="Site Store"), actor_id=actor_id
        )
        await session.commit()
        return item.id, wh1.id, wh2.id


async def test_item_create_list_update(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        item = await _service(session).create_item(
            org_id=org_id,
            draft=ItemDraft(code="CEM", name="Cement OPC", unit="bag"),
            actor_id=actor_id,
        )
        await session.commit()
        item_id = item.id
    assert item.code == "CEM"
    assert item.status is InventoryStatus.active

    async with database.sessionmaker() as session:
        service = _service(session)
        items = await service.list_items(org_id=org_id)
        got = await service.get_item(org_id=org_id, item_id=item_id)
    assert len(items) == 1
    assert got.unit == "bag"

    async with database.sessionmaker() as session:
        updated = await _service(session).update_item(
            org_id=org_id,
            item_id=item_id,
            actor_id=actor_id,
            name="Cement",
            status=InventoryStatus.archived,
        )
        await session.commit()
    assert updated.name == "Cement"
    assert updated.status is InventoryStatus.archived


async def test_item_duplicate_code_rejected(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        await _service(session).create_item(
            org_id=org_id, draft=ItemDraft(code="X", name="A", unit="ea"), actor_id=actor_id
        )
        await session.commit()
    async with database.sessionmaker() as session:
        with pytest.raises(ItemCodeConflict):
            await _service(session).create_item(
                org_id=org_id, draft=ItemDraft(code="X", name="B", unit="ea"), actor_id=actor_id
            )


async def test_warehouse_create_list_update(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        wh = await _service(session).create_warehouse(
            org_id=org_id, draft=WarehouseDraft(code="WH1", name="Main Store"), actor_id=actor_id
        )
        await session.commit()
        wh_id = wh.id
    assert wh.code == "WH1"

    async with database.sessionmaker() as session:
        service = _service(session)
        warehouses = await service.list_warehouses(org_id=org_id)
        got = await service.get_warehouse(org_id=org_id, warehouse_id=wh_id)
    assert len(warehouses) == 1
    assert got.name == "Main Store"

    async with database.sessionmaker() as session:
        updated = await _service(session).update_warehouse(
            org_id=org_id, warehouse_id=wh_id, actor_id=actor_id, status=InventoryStatus.archived
        )
        await session.commit()
    assert updated.status is InventoryStatus.archived


async def test_warehouse_duplicate_code_rejected(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        await _service(session).create_warehouse(
            org_id=org_id, draft=WarehouseDraft(code="W", name="A"), actor_id=actor_id
        )
        await session.commit()
    async with database.sessionmaker() as session:
        with pytest.raises(WarehouseCodeConflict):
            await _service(session).create_warehouse(
                org_id=org_id, draft=WarehouseDraft(code="W", name="B"), actor_id=actor_id
            )


async def test_get_missing_item_and_warehouse_raise(database: Database) -> None:
    org_id = uuid4()
    async with database.sessionmaker() as session:
        with pytest.raises(ItemNotFound):
            await _service(session).get_item(org_id=org_id, item_id=uuid4())
    async with database.sessionmaker() as session:
        with pytest.raises(WarehouseNotFound):
            await _service(session).get_warehouse(org_id=org_id, warehouse_id=uuid4())


# --- Stock moves + moving-average valuation (M5.2) ---


def _move(
    item: UUID, wh: UUID, kind: StockMoveKind, qty: float, cost: float | None = None
) -> StockMove:
    return StockMove(
        id=uuid4(), item_id=item, warehouse_id=wh, kind=kind, quantity=qty, unit_cost=cost
    )


def test_stock_levels_moving_average_with_interleaved_issue() -> None:
    # receipt 10@5 → issue 8 (avg unchanged) → receipt 10@11 ⇒ avg (2·5+10·11)/12 = 10.
    item, wh = uuid4(), uuid4()
    moves = [
        _move(item, wh, StockMoveKind.receipt, 10, 5.0),
        _move(item, wh, StockMoveKind.issue, -8),
        _move(item, wh, StockMoveKind.receipt, 10, 11.0),
    ]
    [level] = stock_levels(moves)
    assert level.on_hand == pytest.approx(12.0)
    assert level.avg_cost == pytest.approx(10.0)
    assert level.value == pytest.approx(120.0)


def test_stock_levels_order_matters() -> None:
    # Same moves, both receipts BEFORE the issue ⇒ avg (10·5+10·11)/20 = 8 (≠ 10 above).
    item, wh = uuid4(), uuid4()
    moves = [
        _move(item, wh, StockMoveKind.receipt, 10, 5.0),
        _move(item, wh, StockMoveKind.receipt, 10, 11.0),
        _move(item, wh, StockMoveKind.issue, -8),
    ]
    [level] = stock_levels(moves)
    assert level.avg_cost == pytest.approx(8.0)
    assert level.value == pytest.approx(96.0)


def test_stock_levels_shared_item_average_across_warehouses() -> None:
    # Average is per item (across warehouses); on-hand is per (item, warehouse).
    item, wh1, wh2 = uuid4(), uuid4(), uuid4()
    moves = [
        _move(item, wh1, StockMoveKind.receipt, 10, 5.0),
        _move(item, wh2, StockMoveKind.receipt, 30, 9.0),  # item avg (50+270)/40 = 8
    ]
    levels = {lv.warehouse_id: lv for lv in stock_levels(moves)}
    assert levels[wh1].on_hand == pytest.approx(10.0)
    assert levels[wh2].on_hand == pytest.approx(30.0)
    assert levels[wh1].avg_cost == pytest.approx(8.0)
    assert levels[wh2].avg_cost == pytest.approx(8.0)
    assert levels[wh1].value == pytest.approx(80.0)
    assert levels[wh2].value == pytest.approx(240.0)


def test_stock_levels_excludes_zero_on_hand() -> None:
    item, wh = uuid4(), uuid4()
    moves = [
        _move(item, wh, StockMoveKind.receipt, 5, 2.0),
        _move(item, wh, StockMoveKind.issue, -5),
    ]
    assert stock_levels(moves) == []


async def test_record_moves_and_stock_report(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    item_id, wh1, _wh2 = await _seed_item_two_warehouses(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        stock = _stock_service(session)
        await stock.record_move(
            org_id=org_id,
            item_id=item_id,
            warehouse_id=wh1,
            kind=StockMoveKind.receipt,
            quantity=100,
            unit_cost=50.0,
            occurred_on=None,
            note="opening",
            actor_id=actor_id,
        )
        await stock.record_move(
            org_id=org_id,
            item_id=item_id,
            warehouse_id=wh1,
            kind=StockMoveKind.issue,
            quantity=30,
            unit_cost=None,
            occurred_on=None,
            note="",
            actor_id=actor_id,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        levels = await _stock_service(session).stock_report(org_id=org_id)
    assert len(levels) == 1
    assert levels[0].on_hand == pytest.approx(70.0)
    assert levels[0].avg_cost == pytest.approx(50.0)
    assert levels[0].value == pytest.approx(3500.0)


async def test_transfer_moves_stock_and_preserves_average(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    item_id, wh1, wh2 = await _seed_item_two_warehouses(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        stock = _stock_service(session)
        await stock.record_move(
            org_id=org_id,
            item_id=item_id,
            warehouse_id=wh1,
            kind=StockMoveKind.receipt,
            quantity=100,
            unit_cost=10.0,
            occurred_on=None,
            note="",
            actor_id=actor_id,
        )
        moves = await stock.record_transfer(
            org_id=org_id,
            item_id=item_id,
            from_warehouse_id=wh1,
            to_warehouse_id=wh2,
            quantity=40,
            occurred_on=None,
            note="to site",
            actor_id=actor_id,
        )
        await session.commit()
    assert len(moves) == 2
    async with database.sessionmaker() as session:
        report = await _stock_service(session).stock_report(org_id=org_id)
    levels = {lv.warehouse_id: lv for lv in report}
    assert levels[wh1].on_hand == pytest.approx(60.0)
    assert levels[wh2].on_hand == pytest.approx(40.0)
    # Transfer does not re-weight the moving average.
    assert levels[wh1].avg_cost == pytest.approx(10.0)
    assert levels[wh2].avg_cost == pytest.approx(10.0)
    assert levels[wh1].value == pytest.approx(600.0)
    assert levels[wh2].value == pytest.approx(400.0)


async def test_transfer_same_warehouse_rejected(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    item_id, wh1, _wh2 = await _seed_item_two_warehouses(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        with pytest.raises(SameWarehouseTransfer):
            await _stock_service(session).record_transfer(
                org_id=org_id,
                item_id=item_id,
                from_warehouse_id=wh1,
                to_warehouse_id=wh1,
                quantity=5,
                occurred_on=None,
                note="",
                actor_id=actor_id,
            )


async def test_stock_move_unknown_item_or_warehouse_raise(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    item_id, wh1, _wh2 = await _seed_item_two_warehouses(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        stock = _stock_service(session)
        with pytest.raises(ItemNotFound):
            await stock.record_move(
                org_id=org_id,
                item_id=uuid4(),
                warehouse_id=wh1,
                kind=StockMoveKind.receipt,
                quantity=1,
                unit_cost=1.0,
                occurred_on=None,
                note="",
                actor_id=actor_id,
            )
        with pytest.raises(WarehouseNotFound):
            await stock.record_move(
                org_id=org_id,
                item_id=item_id,
                warehouse_id=uuid4(),
                kind=StockMoveKind.receipt,
                quantity=1,
                unit_cost=1.0,
                occurred_on=None,
                note="",
                actor_id=actor_id,
            )


async def test_list_moves_in_sequence_and_unknown_item(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    item_id, wh1, _wh2 = await _seed_item_two_warehouses(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        stock = _stock_service(session)
        await stock.record_move(
            org_id=org_id,
            item_id=item_id,
            warehouse_id=wh1,
            kind=StockMoveKind.receipt,
            quantity=10,
            unit_cost=5.0,
            occurred_on=None,
            note="",
            actor_id=actor_id,
        )
        await stock.record_move(
            org_id=org_id,
            item_id=item_id,
            warehouse_id=wh1,
            kind=StockMoveKind.issue,
            quantity=4,
            unit_cost=None,
            occurred_on=None,
            note="",
            actor_id=actor_id,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        moves = await _stock_service(session).list_moves(org_id=org_id, item_id=item_id)
    assert [m.kind for m in moves] == [StockMoveKind.receipt, StockMoveKind.issue]
    assert moves[1].quantity == pytest.approx(-4.0)  # issue is signed negative
    async with database.sessionmaker() as session:
        with pytest.raises(ItemNotFound):
            await _stock_service(session).list_moves(org_id=org_id, item_id=uuid4())
