"""Inventory persistence: ORM models and repositories (item + warehouse masters, stock moves)."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Date,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
    select,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from boq.application.inventory import (
    InventoryItemRepository,
    ItemDraft,
    StockMoveDraft,
    StockMoveRepository,
    WarehouseDraft,
    WarehouseRepository,
)
from boq.domain.inventory import (
    InventoryItem,
    InventoryStatus,
    StockMove,
    StockMoveKind,
    Warehouse,
)
from boq.infrastructure.db.base import AuditMixin, Base, UuidPkMixin, enum_values


class InventoryItemModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "inventory_item"
    __table_args__ = (UniqueConstraint("org_id", "code", name="uq_inventory_item_org_code"),)

    org_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[InventoryStatus] = mapped_column(
        SAEnum(InventoryStatus, name="inventory_status", values_callable=enum_values),
        nullable=False,
        default=InventoryStatus.active,
    )


class WarehouseModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "warehouse"
    __table_args__ = (UniqueConstraint("org_id", "code", name="uq_warehouse_org_code"),)

    org_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    # Distinct enum type name from inventory_item's (same values) so each table owns its own type.
    status: Mapped[InventoryStatus] = mapped_column(
        SAEnum(InventoryStatus, name="warehouse_status", values_callable=enum_values),
        nullable=False,
        default=InventoryStatus.active,
    )


class StockMoveModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "stock_move"

    # App-assigned global monotonic order. Replay (moving-average valuation) is order-dependent
    # when issues interleave between receipts, so a stable sequence is required; created_at is
    # ambiguous for moves written in one transaction (e.g. a transfer's out/in pair).
    seq: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    item_id: Mapped[UUID] = mapped_column(
        ForeignKey("inventory_item.id", ondelete="CASCADE"), index=True, nullable=False
    )
    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouse.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kind: Mapped[StockMoveKind] = mapped_column(
        SAEnum(StockMoveKind, name="stock_move_kind", values_callable=enum_values), nullable=False
    )
    quantity: Mapped[float] = mapped_column(Numeric(18, 6, asdecimal=False), nullable=False)
    unit_cost: Mapped[float | None] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=True)
    occurred_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    reference: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    note: Mapped[str] = mapped_column(String(1000), nullable=False, default="")


def _to_item(model: InventoryItemModel) -> InventoryItem:
    return InventoryItem(
        id=model.id, code=model.code, name=model.name, unit=model.unit, status=model.status
    )


def _to_warehouse(model: WarehouseModel) -> Warehouse:
    return Warehouse(id=model.id, code=model.code, name=model.name, status=model.status)


def _to_move(model: StockMoveModel) -> StockMove:
    return StockMove(
        id=model.id,
        item_id=model.item_id,
        warehouse_id=model.warehouse_id,
        kind=model.kind,
        quantity=model.quantity,
        unit_cost=model.unit_cost,
        occurred_on=model.occurred_on,
        reference=model.reference,
        note=model.note,
    )


class SqlAlchemyInventoryItemRepository(InventoryItemRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, *, org_id: UUID, draft: ItemDraft, actor_id: UUID) -> InventoryItem:
        item = InventoryItemModel(
            org_id=org_id,
            code=draft.code,
            name=draft.name,
            unit=draft.unit,
            status=InventoryStatus.active,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(item)
        await self._session.flush()
        return _to_item(item)

    async def get_for_org(self, *, org_id: UUID, item_id: UUID) -> InventoryItem | None:
        result = await self._session.execute(
            select(InventoryItemModel).where(
                InventoryItemModel.id == item_id, InventoryItemModel.org_id == org_id
            )
        )
        model = result.scalar_one_or_none()
        return _to_item(model) if model else None

    async def list_for_org(self, *, org_id: UUID) -> list[InventoryItem]:
        result = await self._session.execute(
            select(InventoryItemModel)
            .where(InventoryItemModel.org_id == org_id)
            .order_by(InventoryItemModel.code)
        )
        return [_to_item(m) for m in result.scalars().all()]

    async def code_exists(self, *, org_id: UUID, code: str) -> bool:
        result = await self._session.execute(
            select(func.count())
            .select_from(InventoryItemModel)
            .where(InventoryItemModel.org_id == org_id, InventoryItemModel.code == code)
        )
        return int(result.scalar_one()) > 0

    async def update(self, *, item: InventoryItem, actor_id: UUID) -> InventoryItem:
        model = await self._session.get(InventoryItemModel, item.id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("inventory item disappeared")
        model.name = item.name
        model.unit = item.unit
        model.status = item.status
        model.updated_by = actor_id
        await self._session.flush()
        return _to_item(model)


class SqlAlchemyWarehouseRepository(WarehouseRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, *, org_id: UUID, draft: WarehouseDraft, actor_id: UUID) -> Warehouse:
        warehouse = WarehouseModel(
            org_id=org_id,
            code=draft.code,
            name=draft.name,
            status=InventoryStatus.active,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(warehouse)
        await self._session.flush()
        return _to_warehouse(warehouse)

    async def get_for_org(self, *, org_id: UUID, warehouse_id: UUID) -> Warehouse | None:
        result = await self._session.execute(
            select(WarehouseModel).where(
                WarehouseModel.id == warehouse_id, WarehouseModel.org_id == org_id
            )
        )
        model = result.scalar_one_or_none()
        return _to_warehouse(model) if model else None

    async def list_for_org(self, *, org_id: UUID) -> list[Warehouse]:
        result = await self._session.execute(
            select(WarehouseModel)
            .where(WarehouseModel.org_id == org_id)
            .order_by(WarehouseModel.code)
        )
        return [_to_warehouse(m) for m in result.scalars().all()]

    async def code_exists(self, *, org_id: UUID, code: str) -> bool:
        result = await self._session.execute(
            select(func.count())
            .select_from(WarehouseModel)
            .where(WarehouseModel.org_id == org_id, WarehouseModel.code == code)
        )
        return int(result.scalar_one()) > 0

    async def update(self, *, warehouse: Warehouse, actor_id: UUID) -> Warehouse:
        model = await self._session.get(WarehouseModel, warehouse.id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("warehouse disappeared")
        model.name = warehouse.name
        model.status = warehouse.status
        model.updated_by = actor_id
        await self._session.flush()
        return _to_warehouse(model)


class SqlAlchemyStockMoveRepository(StockMoveRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, *, draft: StockMoveDraft, actor_id: UUID) -> StockMove:
        result = await self._session.execute(
            select(func.coalesce(func.max(StockMoveModel.seq), 0))
        )
        next_seq = int(result.scalar_one()) + 1
        move = StockMoveModel(
            seq=next_seq,
            item_id=draft.item_id,
            warehouse_id=draft.warehouse_id,
            kind=draft.kind,
            quantity=draft.quantity,
            unit_cost=draft.unit_cost,
            occurred_on=draft.occurred_on,
            reference=draft.reference,
            note=draft.note,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(move)
        await self._session.flush()
        return _to_move(move)

    async def list_for_item(self, item_id: UUID) -> list[StockMove]:
        result = await self._session.execute(
            select(StockMoveModel)
            .where(StockMoveModel.item_id == item_id)
            .order_by(StockMoveModel.seq)
        )
        return [_to_move(m) for m in result.scalars().all()]

    async def list_for_org(self, *, org_id: UUID) -> list[StockMove]:
        result = await self._session.execute(
            select(StockMoveModel)
            .join(InventoryItemModel, InventoryItemModel.id == StockMoveModel.item_id)
            .where(InventoryItemModel.org_id == org_id)
            .order_by(StockMoveModel.seq)
        )
        return [_to_move(m) for m in result.scalars().all()]
