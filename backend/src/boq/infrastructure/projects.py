"""Projects persistence: ORM model + repository."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import Enum as SAEnum
from sqlalchemy import String, UniqueConstraint, Uuid, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from boq.application.projects import ProjectRepository
from boq.domain.projects import Project, ProjectStatus
from boq.infrastructure.db.base import AuditMixin, Base, UuidPkMixin, enum_values


class ProjectModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "project"
    __table_args__ = (UniqueConstraint("org_id", "code", name="uq_project_org_code"),)

    org_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    status: Mapped[ProjectStatus] = mapped_column(
        SAEnum(ProjectStatus, name="project_status", values_callable=enum_values),
        nullable=False,
        default=ProjectStatus.active,
    )


def _to_project(model: ProjectModel) -> Project:
    return Project(
        id=model.id,
        org_id=model.org_id,
        code=model.code,
        name=model.name,
        description=model.description,
        currency=model.currency,
        status=model.status,
    )


class SqlAlchemyProjectRepository(ProjectRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, *, org_id: UUID, project_id: UUID) -> Project | None:
        model = await self._session.get(ProjectModel, project_id)
        if model is None or model.org_id != org_id:
            return None
        return _to_project(model)

    async def get_by_code(self, *, org_id: UUID, code: str) -> Project | None:
        result = await self._session.execute(
            select(ProjectModel).where(ProjectModel.org_id == org_id, ProjectModel.code == code)
        )
        model = result.scalar_one_or_none()
        return _to_project(model) if model else None

    async def add(self, project: Project, *, actor_id: UUID) -> Project:
        model = ProjectModel(
            id=project.id,
            org_id=project.org_id,
            code=project.code,
            name=project.name,
            description=project.description,
            currency=project.currency,
            status=project.status,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_project(model)

    async def list(self, *, org_id: UUID, limit: int, offset: int) -> list[Project]:
        result = await self._session.execute(
            select(ProjectModel)
            .where(ProjectModel.org_id == org_id)
            .order_by(ProjectModel.created_at)
            .limit(limit)
            .offset(offset)
        )
        return [_to_project(m) for m in result.scalars().all()]

    async def update(self, project: Project, *, actor_id: UUID) -> Project:
        model = await self._session.get(ProjectModel, project.id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("project disappeared")
        model.name = project.name
        model.description = project.description
        model.status = project.status
        model.updated_by = actor_id
        await self._session.flush()
        return _to_project(model)
