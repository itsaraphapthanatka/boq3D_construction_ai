"""Classification persistence: ORM models, repository, and the UniFormat seed."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    or_,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from boq.application.classification import ClassificationRepository
from boq.domain.classification import (
    ClassificationCode,
    ClassificationMapping,
    ClassificationSystem,
)
from boq.infrastructure.db.base import Base, TimestampMixin, UuidPkMixin
from boq.infrastructure.db.session import Database


class ClassificationSystemModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "classification_system"

    org_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class ClassificationCodeModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "classification_code"
    __table_args__ = (UniqueConstraint("system_id", "code", name="uq_classification_code"),)

    system_id: Mapped[UUID] = mapped_column(
        ForeignKey("classification_system.id", ondelete="CASCADE"), index=True, nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    parent_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("classification_code.id", ondelete="SET NULL"), nullable=True
    )


class ClassificationMappingModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "classification_mapping"

    system_id: Mapped[UUID] = mapped_column(
        ForeignKey("classification_system.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ifc_type: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    predefined_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    classification_code_id: Mapped[UUID] = mapped_column(
        ForeignKey("classification_code.id", ondelete="CASCADE"), nullable=False
    )
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100)


def _to_system(m: ClassificationSystemModel) -> ClassificationSystem:
    return ClassificationSystem(
        id=m.id, org_id=m.org_id, name=m.name, version=m.version, is_default=m.is_default
    )


class SqlAlchemyClassificationRepository(ClassificationRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_system(
        self, *, system_id: UUID, org_id: UUID
    ) -> ClassificationSystem | None:
        model = await self._session.get(ClassificationSystemModel, system_id)
        if model is None or (model.org_id is not None and model.org_id != org_id):
            return None
        return _to_system(model)

    async def get_default_system(self, *, org_id: UUID) -> ClassificationSystem | None:
        result = await self._session.execute(
            select(ClassificationSystemModel)
            .where(
                ClassificationSystemModel.is_default.is_(True),
                or_(
                    ClassificationSystemModel.org_id.is_(None),
                    ClassificationSystemModel.org_id == org_id,
                ),
            )
            .order_by(ClassificationSystemModel.org_id.is_(None))
        )
        model = result.scalars().first()
        return _to_system(model) if model else None

    async def list_systems(self, *, org_id: UUID) -> list[ClassificationSystem]:
        result = await self._session.execute(
            select(ClassificationSystemModel)
            .where(
                or_(
                    ClassificationSystemModel.org_id.is_(None),
                    ClassificationSystemModel.org_id == org_id,
                )
            )
            .order_by(ClassificationSystemModel.name)
        )
        return [_to_system(m) for m in result.scalars().all()]

    async def list_codes(self, system_id: UUID) -> list[ClassificationCode]:
        result = await self._session.execute(
            select(ClassificationCodeModel)
            .where(ClassificationCodeModel.system_id == system_id)
            .order_by(ClassificationCodeModel.code)
        )
        return [
            ClassificationCode(
                id=m.id, system_id=m.system_id, code=m.code, title=m.title, parent_id=m.parent_id
            )
            for m in result.scalars().all()
        ]

    async def list_mappings(self, system_id: UUID) -> list[ClassificationMapping]:
        result = await self._session.execute(
            select(ClassificationMappingModel).where(
                ClassificationMappingModel.system_id == system_id
            )
        )
        return [
            ClassificationMapping(
                id=m.id,
                system_id=m.system_id,
                ifc_type=m.ifc_type,
                predefined_type=m.predefined_type,
                classification_code_id=m.classification_code_id,
                priority=m.priority,
            )
            for m in result.scalars().all()
        ]


# --- UniFormat seed (a representative subset; extend as needed) ---

_SEED_CODES: list[tuple[str, str, str | None]] = [
    ("A", "Substructure", None),
    ("A10", "Foundations", "A"),
    ("A1010", "Standard Foundations", "A10"),
    ("B", "Shell", None),
    ("B10", "Superstructure", "B"),
    ("B1010", "Floor Construction", "B10"),
    ("B1020", "Roof Construction", "B10"),
    ("B20", "Exterior Enclosure", "B"),
    ("B2010", "Exterior Walls", "B20"),
    ("B2020", "Exterior Windows", "B20"),
    ("B2030", "Exterior Doors", "B20"),
    ("C", "Interiors", None),
    ("C10", "Interior Construction", "C"),
    ("C1010", "Partitions", "C10"),
    ("C1020", "Interior Doors", "C10"),
    ("C30", "Interior Finishes", "C"),
    ("D", "Services", None),
]

_SEED_MAPPINGS: list[tuple[str, str]] = [
    ("IfcWall", "B2010"),
    ("IfcWallStandardCase", "B2010"),
    ("IfcCurtainWall", "B2010"),
    ("IfcSlab", "B1010"),
    ("IfcRoof", "B1020"),
    ("IfcColumn", "B1010"),
    ("IfcBeam", "B1010"),
    ("IfcFooting", "A1010"),
    ("IfcWindow", "B2020"),
    ("IfcDoor", "C1020"),
    ("IfcCovering", "C30"),
    ("IfcStair", "C10"),
    ("IfcMember", "B10"),  # structural members / mullions / framing (approx — refine per project)
    ("IfcRailing", "C10"),  # railings / balustrades (approx — refine per project)
]


async def seed_classification(db: Database) -> None:
    """Ensure the default global UniFormat system, codes, and mappings exist.

    Idempotent **and additive**: the system/codes are created once, and any newly-added entries in
    ``_SEED_CODES`` / ``_SEED_MAPPINGS`` are inserted on later runs (so extending the seed takes
    effect on the next startup, even for an already-seeded database).
    """
    async with db.sessionmaker() as session:
        system = (
            await session.execute(
                select(ClassificationSystemModel).where(
                    ClassificationSystemModel.name == "UniFormat",
                    ClassificationSystemModel.org_id.is_(None),
                )
            )
        ).scalar_one_or_none()
        if system is None:
            system = ClassificationSystemModel(
                org_id=None, name="UniFormat", version="ASTM E1557 (subset)", is_default=True
            )
            session.add(system)
            await session.flush()

        by_code: dict[str, ClassificationCodeModel] = {
            m.code: m
            for m in (
                await session.execute(
                    select(ClassificationCodeModel).where(
                        ClassificationCodeModel.system_id == system.id
                    )
                )
            )
            .scalars()
            .all()
        }
        for code, title, parent_code in _SEED_CODES:
            if code in by_code:
                continue
            parent = by_code[parent_code] if parent_code and parent_code in by_code else None
            model = ClassificationCodeModel(
                system_id=system.id, code=code, title=title, parent_id=parent.id if parent else None
            )
            session.add(model)
            await session.flush()
            by_code[code] = model

        existing_types = set(
            (
                await session.execute(
                    select(ClassificationMappingModel.ifc_type).where(
                        ClassificationMappingModel.system_id == system.id
                    )
                )
            )
            .scalars()
            .all()
        )
        for ifc_type, code in _SEED_MAPPINGS:
            if ifc_type not in existing_types and code in by_code:
                session.add(
                    ClassificationMappingModel(
                        system_id=system.id,
                        ifc_type=ifc_type,
                        predefined_type=None,
                        classification_code_id=by_code[code].id,
                        priority=100,
                    )
                )
        await session.commit()
