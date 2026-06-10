"""Takeoff persistence: element + quantity ORM models and repository."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    delete,
    func,
    select,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, relationship

from boq.application.takeoff import ElementRepository
from boq.domain.takeoff import (
    Element,
    ElementQuantity,
    ParsedElement,
    QuantityKind,
    QuantitySource,
)
from boq.infrastructure.db.base import Base, TimestampMixin, UuidPkMixin, enum_values

# JSONB on PostgreSQL, plain JSON on SQLite (tests) — same model, portable.
_JSON = JSON().with_variant(JSONB(), "postgresql")


class ElementModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "element"
    __table_args__ = (
        UniqueConstraint("model_version_id", "ifc_guid", name="uq_element_mv_guid"),
        Index("ix_element_mv_type", "model_version_id", "ifc_type"),
    )

    model_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("model_version.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ifc_guid: Mapped[str] = mapped_column(String(64), nullable=False)
    ifc_type: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str | None] = mapped_column(String(512), nullable=True)
    predefined_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    storey: Mapped[str | None] = mapped_column(String(255), nullable=True)
    material: Mapped[str | None] = mapped_column(String(255), nullable=True)
    properties: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False, default=dict)
    quantities: Mapped[list[ElementQuantityModel]] = relationship(
        "ElementQuantityModel", cascade="all, delete-orphan", lazy="selectin"
    )


class ElementQuantityModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "element_quantity"

    element_id: Mapped[UUID] = mapped_column(
        ForeignKey("element.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kind: Mapped[QuantityKind] = mapped_column(
        SAEnum(QuantityKind, name="quantity_kind", values_callable=enum_values), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    value: Mapped[float] = mapped_column(Numeric(18, 6, asdecimal=False), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    source: Mapped[QuantitySource] = mapped_column(
        SAEnum(QuantitySource, name="quantity_source", values_callable=enum_values), nullable=False
    )


def _to_element(model: ElementModel) -> Element:
    return Element(
        id=model.id,
        model_version_id=model.model_version_id,
        ifc_guid=model.ifc_guid,
        ifc_type=model.ifc_type,
        name=model.name,
        predefined_type=model.predefined_type,
        storey=model.storey,
        material=model.material,
        properties=model.properties,
        quantities=[
            ElementQuantity(
                id=q.id,
                element_id=q.element_id,
                kind=q.kind,
                name=q.name,
                value=float(q.value),
                unit=q.unit,
                source=q.source,
            )
            for q in model.quantities
        ],
    )


class SqlAlchemyElementRepository(ElementRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def delete_for_model_version(self, model_version_id: UUID) -> None:
        # Explicit two-step delete (DB-portable; does not rely on SQLite FK cascade).
        element_ids = select(ElementModel.id).where(
            ElementModel.model_version_id == model_version_id
        )
        await self._session.execute(
            delete(ElementQuantityModel).where(ElementQuantityModel.element_id.in_(element_ids))
        )
        await self._session.execute(
            delete(ElementModel).where(ElementModel.model_version_id == model_version_id)
        )

    async def bulk_add(self, model_version_id: UUID, elements: list[ParsedElement]) -> int:
        count = 0
        for parsed in elements:
            element = ElementModel(
                model_version_id=model_version_id,
                ifc_guid=parsed.ifc_guid,
                ifc_type=parsed.ifc_type,
                name=parsed.name,
                predefined_type=parsed.predefined_type,
                storey=parsed.storey,
                material=parsed.material,
                properties=parsed.properties,
                quantities=[
                    ElementQuantityModel(
                        kind=q.kind, name=q.name, value=q.value, unit=q.unit, source=q.source
                    )
                    for q in parsed.quantities
                ],
            )
            self._session.add(element)
            count += 1
        await self._session.flush()
        return count

    async def list_for_model_version(
        self,
        model_version_id: UUID,
        *,
        ifc_type: str | None = None,
        limit: int,
        offset: int,
    ) -> list[Element]:
        stmt = select(ElementModel).where(ElementModel.model_version_id == model_version_id)
        if ifc_type is not None:
            stmt = stmt.where(ElementModel.ifc_type == ifc_type)
        stmt = (
            stmt.order_by(ElementModel.ifc_type, ElementModel.ifc_guid)
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(stmt)
        return [_to_element(m) for m in result.scalars().all()]

    async def count_for_model_version(
        self, model_version_id: UUID, *, ifc_type: str | None = None
    ) -> int:
        stmt = select(func.count()).select_from(ElementModel).where(
            ElementModel.model_version_id == model_version_id
        )
        if ifc_type is not None:
            stmt = stmt.where(ElementModel.ifc_type == ifc_type)
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    async def list_all_for_model_version(self, model_version_id: UUID) -> list[Element]:
        result = await self._session.execute(
            select(ElementModel).where(ElementModel.model_version_id == model_version_id)
        )
        return [_to_element(m) for m in result.scalars().all()]
