"""BOQ persistence: ORM models (boq, items, traceability, audit log) and repositories."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Uuid,
    delete,
    func,
    select,
    update,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from boq.application.boq import AuditLogRepository, BoqDraft, BoqItemRepository, BoqRepository
from boq.domain.boq import Boq, BoqItem, BoqStatus
from boq.domain.takeoff import QuantityKind
from boq.infrastructure.db.base import AuditMixin, Base, TimestampMixin, UuidPkMixin, enum_values
from boq.infrastructure.projects import ProjectModel

_JSON = JSON().with_variant(JSONB(), "postgresql")


class BoqModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "boq"

    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), index=True, nullable=False
    )
    model_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("model_version.id", ondelete="CASCADE"), nullable=False
    )
    classification_system_id: Mapped[UUID] = mapped_column(
        ForeignKey("classification_system.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[BoqStatus] = mapped_column(
        SAEnum(BoqStatus, name="boq_status", values_callable=enum_values),
        nullable=False,
        default=BoqStatus.draft,
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    item_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finalized_by: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    overhead_pct: Mapped[float] = mapped_column(
        Numeric(7, 4, asdecimal=False), nullable=False, default=0
    )
    profit_pct: Mapped[float] = mapped_column(
        Numeric(7, 4, asdecimal=False), nullable=False, default=0
    )
    contingency_pct: Mapped[float] = mapped_column(
        Numeric(7, 4, asdecimal=False), nullable=False, default=0
    )
    rate_card_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class BoqItemModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "boq_item"

    boq_id: Mapped[UUID] = mapped_column(
        ForeignKey("boq.id", ondelete="CASCADE"), index=True, nullable=False
    )
    classification_code: Mapped[str] = mapped_column(String(32), nullable=False)
    classification_title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    source_quantity: Mapped[float] = mapped_column(Numeric(18, 6, asdecimal=False), nullable=False)
    quantity: Mapped[float] = mapped_column(Numeric(18, 6, asdecimal=False), nullable=False)
    is_overridden: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    override_reason: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    rate: Mapped[float | None] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=True)
    amount: Mapped[float | None] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=True)
    # Built-up rate split snapshotted on apply (per-unit); NULL = priced with a flat rate (ADR-017).
    labor_rate: Mapped[float | None] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=True)
    material_rate: Mapped[float | None] = mapped_column(
        Numeric(18, 4, asdecimal=False), nullable=True
    )
    equipment_rate: Mapped[float | None] = mapped_column(
        Numeric(18, 4, asdecimal=False), nullable=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class BoqItemElementModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "boq_item_element"

    boq_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("boq_item.id", ondelete="CASCADE"), index=True, nullable=False
    )
    element_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    quantity_contribution: Mapped[float] = mapped_column(
        Numeric(18, 6, asdecimal=False), nullable=False
    )


class AuditLogModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "audit_log"

    org_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    actor_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    before: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False, default=dict)
    after: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False, default=dict)


def _to_boq(model: BoqModel) -> Boq:
    return Boq(
        id=model.id,
        project_id=model.project_id,
        model_version_id=model.model_version_id,
        classification_system_id=model.classification_system_id,
        name=model.name,
        status=model.status,
        currency=model.currency,
        item_count=model.item_count,
        overhead_pct=float(model.overhead_pct),
        profit_pct=float(model.profit_pct),
        contingency_pct=float(model.contingency_pct),
        rate_card_id=model.rate_card_id,
    )


def _to_item(model: BoqItemModel) -> BoqItem:
    return BoqItem(
        id=model.id,
        boq_id=model.boq_id,
        classification_code=model.classification_code,
        classification_title=model.classification_title,
        description=model.description,
        unit=model.unit,
        quantity_kind=QuantityKind(model.quantity_kind),
        source_quantity=float(model.source_quantity),
        quantity=float(model.quantity),
        is_overridden=model.is_overridden,
        override_reason=model.override_reason,
        rate=None if model.rate is None else float(model.rate),
        amount=None if model.amount is None else float(model.amount),
        row_version=model.row_version,
        labor_rate=None if model.labor_rate is None else float(model.labor_rate),
        material_rate=None if model.material_rate is None else float(model.material_rate),
        equipment_rate=None if model.equipment_rate is None else float(model.equipment_rate),
    )


class SqlAlchemyBoqRepository(BoqRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, draft: BoqDraft, *, actor_id: UUID) -> Boq:
        boq = BoqModel(
            project_id=draft.project_id,
            model_version_id=draft.model_version_id,
            classification_system_id=draft.classification_system_id,
            name=draft.name,
            status=BoqStatus.draft,
            currency=draft.currency,
            item_count=len(draft.items),
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(boq)
        await self._session.flush()
        for order, item in enumerate(draft.items):
            item_model = BoqItemModel(
                boq_id=boq.id,
                classification_code=item.classification_code,
                classification_title=item.classification_title,
                description=item.description,
                unit=item.unit,
                quantity_kind=item.quantity_kind.value,
                source_quantity=item.quantity,
                quantity=item.quantity,
                is_overridden=False,
                sort_order=order,
                row_version=1,
            )
            self._session.add(item_model)
            await self._session.flush()
            for element_id, contribution in item.contributions:
                self._session.add(
                    BoqItemElementModel(
                        boq_item_id=item_model.id,
                        element_id=element_id,
                        quantity_contribution=contribution,
                    )
                )
        await self._session.flush()
        return _to_boq(boq)

    async def get_for_org(self, *, org_id: UUID, boq_id: UUID) -> Boq | None:
        result = await self._session.execute(
            select(BoqModel)
            .join(ProjectModel, ProjectModel.id == BoqModel.project_id)
            .where(BoqModel.id == boq_id, ProjectModel.org_id == org_id)
        )
        model = result.scalar_one_or_none()
        return _to_boq(model) if model else None

    async def list_for_project(self, *, org_id: UUID, project_id: UUID) -> list[Boq]:
        result = await self._session.execute(
            select(BoqModel)
            .join(ProjectModel, ProjectModel.id == BoqModel.project_id)
            .where(BoqModel.project_id == project_id, ProjectModel.org_id == org_id)
            .order_by(BoqModel.created_at.desc())
        )
        return [_to_boq(m) for m in result.scalars().all()]

    async def finalize(self, *, boq_id: UUID, actor_id: UUID) -> None:
        await self._session.execute(
            update(BoqModel)
            .where(BoqModel.id == boq_id)
            .values(
                status=BoqStatus.final,
                finalized_at=datetime.now(UTC),
                finalized_by=actor_id,
                updated_by=actor_id,
            )
        )

    async def update_markup(
        self,
        *,
        boq_id: UUID,
        overhead_pct: float,
        profit_pct: float,
        contingency_pct: float,
        actor_id: UUID,
    ) -> None:
        await self._session.execute(
            update(BoqModel)
            .where(BoqModel.id == boq_id)
            .values(
                overhead_pct=overhead_pct,
                profit_pct=profit_pct,
                contingency_pct=contingency_pct,
                updated_by=actor_id,
            )
        )

    async def set_rate_card(self, *, boq_id: UUID, rate_card_id: UUID, actor_id: UUID) -> None:
        await self._session.execute(
            update(BoqModel)
            .where(BoqModel.id == boq_id)
            .values(rate_card_id=rate_card_id, updated_by=actor_id)
        )

    async def delete(self, *, boq_id: UUID) -> None:
        # Explicit child deletes so it is portable (does not rely on DB FK cascade being enforced,
        # which SQLite leaves off by default). Audit rows are kept (no FK to boq).
        item_ids = list(
            (
                await self._session.execute(
                    select(BoqItemModel.id).where(BoqItemModel.boq_id == boq_id)
                )
            )
            .scalars()
            .all()
        )
        if item_ids:
            await self._session.execute(
                delete(BoqItemElementModel).where(BoqItemElementModel.boq_item_id.in_(item_ids))
            )
        await self._session.execute(delete(BoqItemModel).where(BoqItemModel.boq_id == boq_id))
        await self._session.execute(delete(BoqModel).where(BoqModel.id == boq_id))


class SqlAlchemyBoqItemRepository(BoqItemRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_boq(self, boq_id: UUID, *, limit: int, offset: int) -> list[BoqItem]:
        result = await self._session.execute(
            select(BoqItemModel)
            .where(BoqItemModel.boq_id == boq_id)
            .order_by(BoqItemModel.sort_order)
            .limit(limit)
            .offset(offset)
        )
        return [_to_item(m) for m in result.scalars().all()]

    async def list_all_for_boq(self, boq_id: UUID) -> list[BoqItem]:
        result = await self._session.execute(
            select(BoqItemModel)
            .where(BoqItemModel.boq_id == boq_id)
            .order_by(BoqItemModel.sort_order)
        )
        return [_to_item(m) for m in result.scalars().all()]

    async def count_for_boq(self, boq_id: UUID) -> int:
        result = await self._session.execute(
            select(func.count()).select_from(BoqItemModel).where(BoqItemModel.boq_id == boq_id)
        )
        return int(result.scalar_one())

    async def pricing_summary(self, boq_id: UUID) -> tuple[float, float, float, float, int, int]:
        # Component sums = quantity x per-unit split; a NULL component (flat-priced line) drops
        # out of its sum, so labor + material + equipment <= direct_total (rest = unallocated).
        result = await self._session.execute(
            select(
                func.coalesce(func.sum(BoqItemModel.amount), 0),
                func.coalesce(func.sum(BoqItemModel.quantity * BoqItemModel.labor_rate), 0),
                func.coalesce(func.sum(BoqItemModel.quantity * BoqItemModel.material_rate), 0),
                func.coalesce(func.sum(BoqItemModel.quantity * BoqItemModel.equipment_rate), 0),
                func.count(BoqItemModel.amount),
                func.count(),
            ).where(BoqItemModel.boq_id == boq_id)
        )
        direct_total, labor, material, equipment, priced, total = result.one()
        return (
            float(direct_total),
            float(labor),
            float(material),
            float(equipment),
            int(priced),
            int(total),
        )

    async def get(self, item_id: UUID) -> BoqItem | None:
        model = await self._session.get(BoqItemModel, item_id)
        return _to_item(model) if model else None

    async def update_override(self, item: BoqItem) -> BoqItem:
        model = await self._session.get(BoqItemModel, item.id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("boq item disappeared")
        model.quantity = item.quantity
        model.description = item.description
        model.rate = item.rate
        model.amount = item.amount
        model.labor_rate = item.labor_rate
        model.material_rate = item.material_rate
        model.equipment_rate = item.equipment_rate
        model.is_overridden = item.is_overridden
        model.override_reason = item.override_reason
        model.row_version = item.row_version
        await self._session.flush()
        return _to_item(model)

    async def set_pricing(self, item: BoqItem) -> None:
        model = await self._session.get(BoqItemModel, item.id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("boq item disappeared")
        model.rate = item.rate
        model.amount = item.amount
        model.labor_rate = item.labor_rate
        model.material_rate = item.material_rate
        model.equipment_rate = item.equipment_rate
        model.row_version = item.row_version
        await self._session.flush()

    async def list_element_ids(self, item_id: UUID) -> list[UUID]:
        result = await self._session.execute(
            select(BoqItemElementModel.element_id).where(
                BoqItemElementModel.boq_item_id == item_id
            )
        )
        return list(result.scalars().all())


class SqlAlchemyAuditLogRepository(AuditLogRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(
        self,
        *,
        org_id: UUID,
        actor_id: UUID | None,
        action: str,
        entity_type: str,
        entity_id: UUID,
        before: dict[str, Any],
        after: dict[str, Any],
    ) -> None:
        self._session.add(
            AuditLogModel(
                org_id=org_id,
                actor_id=actor_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                before=before,
                after=after,
            )
        )
        await self._session.flush()
