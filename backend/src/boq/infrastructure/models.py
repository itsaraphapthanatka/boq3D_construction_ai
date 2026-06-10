"""IFC model-version persistence: ORM model + repository."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
    select,
    update,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from boq.application.models import ModelVersionRepository
from boq.domain.models import IfcSchema, ModelStatus, ModelVersion
from boq.infrastructure.db.base import AuditMixin, Base, UuidPkMixin, enum_values
from boq.infrastructure.projects import ProjectModel


class ModelVersionModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "model_version"
    __table_args__ = (
        UniqueConstraint("project_id", "version_no", name="uq_model_version_project_no"),
    )

    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[ModelStatus] = mapped_column(
        SAEnum(ModelStatus, name="model_status", values_callable=enum_values),
        nullable=False,
        default=ModelStatus.uploaded,
    )
    ifc_schema: Mapped[IfcSchema] = mapped_column(
        SAEnum(IfcSchema, name="ifc_schema", values_callable=enum_values),
        nullable=False,
        default=IfcSchema.unknown,
    )
    element_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    parse_error: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    parse_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    parse_finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


def _to_model_version(model: ModelVersionModel) -> ModelVersion:
    return ModelVersion(
        id=model.id,
        project_id=model.project_id,
        version_no=model.version_no,
        original_filename=model.original_filename,
        storage_key=model.storage_key,
        file_sha256=model.file_sha256,
        size_bytes=model.size_bytes,
        status=model.status,
        ifc_schema=model.ifc_schema,
        element_count=model.element_count,
        parse_error=model.parse_error,
        parse_started_at=model.parse_started_at,
        parse_finished_at=model.parse_finished_at,
    )


def _map_schema(value: str) -> IfcSchema:
    try:
        return IfcSchema(value)
    except ValueError:
        return IfcSchema.unknown


class SqlAlchemyModelVersionRepository(ModelVersionRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_for_org(self, *, org_id: UUID, model_version_id: UUID) -> ModelVersion | None:
        result = await self._session.execute(
            select(ModelVersionModel)
            .join(ProjectModel, ProjectModel.id == ModelVersionModel.project_id)
            .where(ModelVersionModel.id == model_version_id, ProjectModel.org_id == org_id)
        )
        model = result.scalar_one_or_none()
        return _to_model_version(model) if model else None

    async def get_by_id(self, model_version_id: UUID) -> ModelVersion | None:
        model = await self._session.get(ModelVersionModel, model_version_id)
        return _to_model_version(model) if model else None

    async def list_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[ModelVersion]:
        result = await self._session.execute(
            select(ModelVersionModel)
            .join(ProjectModel, ProjectModel.id == ModelVersionModel.project_id)
            .where(ModelVersionModel.project_id == project_id, ProjectModel.org_id == org_id)
            .order_by(ModelVersionModel.version_no.desc())
        )
        return [_to_model_version(m) for m in result.scalars().all()]

    async def next_version_no(self, project_id: UUID) -> int:
        result = await self._session.execute(
            select(func.max(ModelVersionModel.version_no)).where(
                ModelVersionModel.project_id == project_id
            )
        )
        return (result.scalar_one() or 0) + 1

    async def add(self, model_version: ModelVersion, *, actor_id: UUID) -> ModelVersion:
        model = ModelVersionModel(
            id=model_version.id,
            project_id=model_version.project_id,
            version_no=model_version.version_no,
            original_filename=model_version.original_filename,
            storage_key=model_version.storage_key,
            file_sha256=model_version.file_sha256,
            size_bytes=model_version.size_bytes,
            status=model_version.status,
            ifc_schema=model_version.ifc_schema,
            element_count=model_version.element_count,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_model_version(model)

    async def mark_parsing(self, model_version_id: UUID) -> None:
        await self._session.execute(
            update(ModelVersionModel)
            .where(ModelVersionModel.id == model_version_id)
            .values(
                status=ModelStatus.parsing, parse_started_at=datetime.now(UTC), parse_error=None
            )
        )

    async def mark_ready(
        self, model_version_id: UUID, *, ifc_schema: str, element_count: int
    ) -> None:
        await self._session.execute(
            update(ModelVersionModel)
            .where(ModelVersionModel.id == model_version_id)
            .values(
                status=ModelStatus.ready,
                ifc_schema=_map_schema(ifc_schema),
                element_count=element_count,
                parse_finished_at=datetime.now(UTC),
                parse_error=None,
            )
        )

    async def mark_failed(self, model_version_id: UUID, *, error: str) -> None:
        await self._session.execute(
            update(ModelVersionModel)
            .where(ModelVersionModel.id == model_version_id)
            .values(
                status=ModelStatus.failed,
                parse_error=error[:2000],
                parse_finished_at=datetime.now(UTC),
            )
        )
