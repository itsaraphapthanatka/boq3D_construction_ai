"""Rate-card persistence: ORM models (rate_card, rate_card_item) and the repository."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import Boolean as SABoolean
from sqlalchemy import Enum as SAEnum
from sqlalchemy import (
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from boq.application.pricing import RateCardDraft, RateCardRepository, RateLineDraft
from boq.domain.pricing import RateCard, RateCardItem, RateCardStatus
from boq.infrastructure.db.base import AuditMixin, Base, TimestampMixin, UuidPkMixin, enum_values


class RateCardModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "rate_card"

    org_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[RateCardStatus] = mapped_column(
        SAEnum(RateCardStatus, name="rate_card_status", values_callable=enum_values),
        nullable=False,
        default=RateCardStatus.active,
    )
    is_default: Mapped[bool] = mapped_column(SABoolean, nullable=False, default=False)
    source: Mapped[str | None] = mapped_column(String(255), nullable=True)


class RateCardItemModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "rate_card_item"
    __table_args__ = (
        UniqueConstraint("rate_card_id", "classification_code", "unit", name="uq_rate_card_item"),
    )

    rate_card_id: Mapped[UUID] = mapped_column(
        ForeignKey("rate_card.id", ondelete="CASCADE"), index=True, nullable=False
    )
    classification_code: Mapped[str] = mapped_column(String(32), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    rate: Mapped[float] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=False)
    labor: Mapped[float] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=False, default=0)
    material: Mapped[float] = mapped_column(
        Numeric(18, 4, asdecimal=False), nullable=False, default=0
    )
    equipment: Mapped[float] = mapped_column(
        Numeric(18, 4, asdecimal=False), nullable=False, default=0
    )
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)


def _to_card(model: RateCardModel, *, item_count: int = 0) -> RateCard:
    return RateCard(
        id=model.id,
        org_id=model.org_id,
        name=model.name,
        currency=model.currency,
        version=model.version,
        status=model.status,
        is_default=model.is_default,
        source=model.source,
        item_count=item_count,
    )


def _to_item(model: RateCardItemModel) -> RateCardItem:
    return RateCardItem(
        id=model.id,
        rate_card_id=model.rate_card_id,
        classification_code=model.classification_code,
        unit=model.unit,
        rate=float(model.rate),
        labor=float(model.labor),
        material=float(model.material),
        equipment=float(model.equipment),
        description=model.description,
    )


class SqlAlchemyRateCardRepository(RateCardRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, *, org_id: UUID, draft: RateCardDraft, actor_id: UUID) -> RateCard:
        card = RateCardModel(
            org_id=org_id,
            name=draft.name,
            currency=draft.currency,
            version=draft.version,
            status=RateCardStatus.active,
            source=draft.source,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(card)
        await self._session.flush()
        return _to_card(card, item_count=0)

    async def get_for_org(self, *, org_id: UUID, rate_card_id: UUID) -> RateCard | None:
        model = await self._session.get(RateCardModel, rate_card_id)
        if model is None or model.org_id != org_id:
            return None
        return _to_card(model, item_count=await self._count_items(rate_card_id))

    async def list_for_org(self, *, org_id: UUID) -> list[RateCard]:
        result = await self._session.execute(
            select(RateCardModel)
            .where(RateCardModel.org_id == org_id)
            .order_by(RateCardModel.created_at.desc())
        )
        cards = list(result.scalars().all())
        if not cards:
            return []
        counts_result = await self._session.execute(
            select(RateCardItemModel.rate_card_id, func.count())
            .where(RateCardItemModel.rate_card_id.in_([c.id for c in cards]))
            .group_by(RateCardItemModel.rate_card_id)
        )
        counts = {row[0]: int(row[1]) for row in counts_result.all()}
        return [_to_card(c, item_count=counts.get(c.id, 0)) for c in cards]

    async def _count_items(self, rate_card_id: UUID) -> int:
        result = await self._session.execute(
            select(func.count())
            .select_from(RateCardItemModel)
            .where(RateCardItemModel.rate_card_id == rate_card_id)
        )
        return int(result.scalar_one())

    async def list_items(self, rate_card_id: UUID) -> list[RateCardItem]:
        result = await self._session.execute(
            select(RateCardItemModel)
            .where(RateCardItemModel.rate_card_id == rate_card_id)
            .order_by(RateCardItemModel.classification_code)
        )
        return [_to_item(m) for m in result.scalars().all()]

    async def upsert_items(
        self, *, rate_card_id: UUID, lines: list[RateLineDraft]
    ) -> list[RateCardItem]:
        items: list[RateCardItem] = []
        for line in lines:
            existing = await self._session.execute(
                select(RateCardItemModel).where(
                    RateCardItemModel.rate_card_id == rate_card_id,
                    RateCardItemModel.classification_code == line.classification_code,
                    RateCardItemModel.unit == line.unit,
                )
            )
            model = existing.scalar_one_or_none()
            if model is None:
                model = RateCardItemModel(
                    rate_card_id=rate_card_id,
                    classification_code=line.classification_code,
                    unit=line.unit,
                    rate=line.total,
                    labor=line.labor,
                    material=line.material,
                    equipment=line.equipment,
                    description=line.description,
                )
                self._session.add(model)
            else:
                model.rate = line.total
                model.labor = line.labor
                model.material = line.material
                model.equipment = line.equipment
                if line.description is not None:
                    model.description = line.description
            await self._session.flush()
            items.append(_to_item(model))
        return items

    async def get_item(self, *, rate_card_id: UUID, item_id: UUID) -> RateCardItem | None:
        model = await self._session.get(RateCardItemModel, item_id)
        if model is None or model.rate_card_id != rate_card_id:
            return None
        return _to_item(model)

    async def update_item(self, item: RateCardItem) -> RateCardItem:
        model = await self._session.get(RateCardItemModel, item.id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("rate card item disappeared")
        model.rate = item.rate
        model.labor = item.labor
        model.material = item.material
        model.equipment = item.equipment
        model.description = item.description
        await self._session.flush()
        return _to_item(model)

    async def delete_item(self, *, rate_card_id: UUID, item_id: UUID) -> bool:
        model = await self._session.get(RateCardItemModel, item_id)
        if model is None or model.rate_card_id != rate_card_id:
            return False
        await self._session.delete(model)
        await self._session.flush()
        return True
