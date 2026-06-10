"""Digital Twin persistence: ORM models and repositories (zones + QC issues)."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import Date, ForeignKey, Integer, Numeric, String, UniqueConstraint, func, select
from sqlalchemy import Enum as SAEnum
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from boq.application.twin import (
    BaselinePointDraft,
    BaselineRepository,
    ElementZone,
    IssueDraft,
    IssueRepository,
    SnapshotRepository,
    ZoneRepository,
)
from boq.domain.models import ModelStatus
from boq.domain.twin import (
    UNZONED,
    BaselinePoint,
    Issue,
    IssueSeverity,
    IssueStatus,
    ProgressSnapshot,
    Zone,
)
from boq.infrastructure.db.base import AuditMixin, Base, UuidPkMixin, enum_values
from boq.infrastructure.models import ModelVersionModel
from boq.infrastructure.takeoff import ElementModel


class ZoneModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "twin_zone"
    __table_args__ = (UniqueConstraint("project_id", "name", name="uq_twin_zone_project_name"),)

    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    progress_percent: Mapped[float] = mapped_column(
        Numeric(5, 2, asdecimal=False), nullable=False, default=0
    )


class IssueModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "twin_issue"

    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # SET NULL: zones are never hard-deleted in normal use, but if one is, keep the issue.
    zone_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("twin_zone.id", ondelete="SET NULL"), index=True, nullable=True
    )
    element_guid: Mapped[str | None] = mapped_column(String(255), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(2000), nullable=False, default="")
    severity: Mapped[IssueSeverity] = mapped_column(
        SAEnum(IssueSeverity, name="issue_severity", values_callable=enum_values), nullable=False
    )
    status: Mapped[IssueStatus] = mapped_column(
        SAEnum(IssueStatus, name="issue_status", values_callable=enum_values),
        nullable=False,
        default=IssueStatus.open,
    )
    raised_on: Mapped[date | None] = mapped_column(Date, nullable=True)


class SnapshotModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "twin_snapshot"
    __table_args__ = (
        UniqueConstraint("project_id", "captured_on", name="uq_twin_snapshot_project_date"),
    )

    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), index=True, nullable=False
    )
    captured_on: Mapped[date] = mapped_column(Date, nullable=False)
    overall_progress: Mapped[float] = mapped_column(Numeric(5, 2, asdecimal=False), nullable=False)
    zone_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


def _to_zone(model: ZoneModel) -> Zone:
    return Zone(
        id=model.id,
        project_id=model.project_id,
        name=model.name,
        progress_percent=float(model.progress_percent),
    )


def _to_issue(model: IssueModel, *, zone_name: str | None) -> Issue:
    return Issue(
        id=model.id,
        project_id=model.project_id,
        zone_id=model.zone_id,
        zone_name=zone_name,
        element_guid=model.element_guid,
        title=model.title,
        description=model.description,
        severity=model.severity,
        status=model.status,
        raised_on=model.raised_on,
    )


class SqlAlchemyZoneRepository(ZoneRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _latest_ready_model_subquery(self, project_id: UUID):  # type: ignore[no-untyped-def]
        return (
            select(ModelVersionModel.id)
            .where(
                ModelVersionModel.project_id == project_id,
                ModelVersionModel.status == ModelStatus.ready,
            )
            .order_by(ModelVersionModel.version_no.desc())
            .limit(1)
            .scalar_subquery()
        )

    async def distinct_storeys_for_project(self, project_id: UUID) -> list[str]:
        # Storeys of the project's latest READY model version; NULL storeys fold into "Unzoned".
        result = await self._session.execute(
            select(func.coalesce(ElementModel.storey, UNZONED))
            .where(ElementModel.model_version_id == self._latest_ready_model_subquery(project_id))
            .distinct()
        )
        return sorted(str(row) for row in result.scalars().all())

    async def current_model_version_id(self, project_id: UUID) -> UUID | None:
        result = await self._session.execute(
            select(ModelVersionModel.id)
            .where(
                ModelVersionModel.project_id == project_id,
                ModelVersionModel.status == ModelStatus.ready,
            )
            .order_by(ModelVersionModel.version_no.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def element_zones_for_project(self, project_id: UUID) -> list[ElementZone]:
        result = await self._session.execute(
            select(ElementModel.ifc_guid, func.coalesce(ElementModel.storey, UNZONED)).where(
                ElementModel.model_version_id == self._latest_ready_model_subquery(project_id)
            )
        )
        return [ElementZone(guid=guid, zone_name=zone) for guid, zone in result.all()]

    async def upsert_names(self, *, project_id: UUID, names: list[str], actor_id: UUID) -> None:
        result = await self._session.execute(
            select(ZoneModel.name).where(ZoneModel.project_id == project_id)
        )
        existing = set(result.scalars().all())
        for name in names:
            if name not in existing:
                self._session.add(
                    ZoneModel(
                        project_id=project_id,
                        name=name,
                        progress_percent=0,
                        created_by=actor_id,
                        updated_by=actor_id,
                    )
                )
        await self._session.flush()

    async def list_for_project(self, project_id: UUID) -> list[Zone]:
        result = await self._session.execute(
            select(ZoneModel).where(ZoneModel.project_id == project_id).order_by(ZoneModel.name)
        )
        return [_to_zone(m) for m in result.scalars().all()]

    async def get_for_project(self, *, project_id: UUID, zone_id: UUID) -> Zone | None:
        result = await self._session.execute(
            select(ZoneModel).where(ZoneModel.id == zone_id, ZoneModel.project_id == project_id)
        )
        model = result.scalar_one_or_none()
        return _to_zone(model) if model else None

    async def update_progress(self, *, zone: Zone, actor_id: UUID) -> Zone:
        model = await self._session.get(ZoneModel, zone.id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("zone disappeared")
        model.progress_percent = zone.progress_percent
        model.updated_by = actor_id
        await self._session.flush()
        return _to_zone(model)


class SqlAlchemyIssueRepository(IssueRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _load(self, *, project_id: UUID, issue_id: UUID) -> Issue | None:
        result = await self._session.execute(
            select(IssueModel, ZoneModel.name)
            .outerjoin(ZoneModel, ZoneModel.id == IssueModel.zone_id)
            .where(IssueModel.id == issue_id, IssueModel.project_id == project_id)
        )
        row = result.first()
        if row is None:
            return None
        model, zone_name = row
        return _to_issue(model, zone_name=zone_name)

    async def create(self, *, project_id: UUID, draft: IssueDraft, actor_id: UUID) -> Issue:
        issue = IssueModel(
            project_id=project_id,
            zone_id=draft.zone_id,
            element_guid=draft.element_guid,
            title=draft.title,
            description=draft.description,
            severity=draft.severity,
            status=IssueStatus.open,
            raised_on=draft.raised_on,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(issue)
        await self._session.flush()
        loaded = await self._load(project_id=project_id, issue_id=issue.id)
        assert loaded is not None  # just inserted
        return loaded

    async def list_for_project(self, project_id: UUID) -> list[Issue]:
        result = await self._session.execute(
            select(IssueModel, ZoneModel.name)
            .outerjoin(ZoneModel, ZoneModel.id == IssueModel.zone_id)
            .where(IssueModel.project_id == project_id)
            .order_by(IssueModel.created_at.desc())
        )
        return [_to_issue(m, zone_name=name) for m, name in result.all()]

    async def get_for_project(self, *, project_id: UUID, issue_id: UUID) -> Issue | None:
        return await self._load(project_id=project_id, issue_id=issue_id)

    async def update(self, *, issue: Issue, actor_id: UUID) -> Issue:
        model = await self._session.get(IssueModel, issue.id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("issue disappeared")
        model.title = issue.title
        model.description = issue.description
        model.severity = issue.severity
        model.status = issue.status
        model.updated_by = actor_id
        await self._session.flush()
        loaded = await self._load(project_id=issue.project_id, issue_id=issue.id)
        assert loaded is not None
        return loaded


def _to_snapshot(model: SnapshotModel) -> ProgressSnapshot:
    return ProgressSnapshot(
        id=model.id,
        project_id=model.project_id,
        captured_on=model.captured_on,
        overall_progress=float(model.overall_progress),
        zone_count=model.zone_count,
    )


class SqlAlchemySnapshotRepository(SnapshotRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert(
        self,
        *,
        project_id: UUID,
        captured_on: date,
        overall_progress: float,
        zone_count: int,
        actor_id: UUID,
    ) -> ProgressSnapshot:
        result = await self._session.execute(
            select(SnapshotModel).where(
                SnapshotModel.project_id == project_id,
                SnapshotModel.captured_on == captured_on,
            )
        )
        model = result.scalar_one_or_none()
        if model is None:
            model = SnapshotModel(
                project_id=project_id,
                captured_on=captured_on,
                overall_progress=overall_progress,
                zone_count=zone_count,
                created_by=actor_id,
                updated_by=actor_id,
            )
            self._session.add(model)
        else:
            model.overall_progress = overall_progress
            model.zone_count = zone_count
            model.updated_by = actor_id
        await self._session.flush()
        return _to_snapshot(model)

    async def list_for_project(self, project_id: UUID) -> list[ProgressSnapshot]:
        result = await self._session.execute(
            select(SnapshotModel)
            .where(SnapshotModel.project_id == project_id)
            .order_by(SnapshotModel.captured_on)
        )
        return [_to_snapshot(m) for m in result.scalars().all()]


class BaselinePointModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "twin_baseline_point"

    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), index=True, nullable=False
    )
    planned_on: Mapped[date] = mapped_column(Date, nullable=False)
    planned_pct: Mapped[float] = mapped_column(Numeric(7, 4, asdecimal=False), nullable=False)


def _to_baseline_point(model: BaselinePointModel) -> BaselinePoint:
    return BaselinePoint(
        id=model.id,
        project_id=model.project_id,
        planned_on=model.planned_on,
        planned_pct=float(model.planned_pct),
    )


class SqlAlchemyBaselineRepository(BaselineRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_project(self, project_id: UUID) -> list[BaselinePoint]:
        result = await self._session.execute(
            select(BaselinePointModel)
            .where(BaselinePointModel.project_id == project_id)
            .order_by(BaselinePointModel.planned_on)
        )
        return [_to_baseline_point(m) for m in result.scalars().all()]

    async def replace(
        self, *, project_id: UUID, drafts: list[BaselinePointDraft], actor_id: UUID
    ) -> list[BaselinePoint]:
        # Wholesale replace: drop the existing curve, insert the new points.
        existing = await self._session.execute(
            select(BaselinePointModel).where(BaselinePointModel.project_id == project_id)
        )
        for model in existing.scalars().all():
            await self._session.delete(model)
        await self._session.flush()
        for draft in drafts:
            self._session.add(
                BaselinePointModel(
                    project_id=project_id,
                    planned_on=draft.planned_on,
                    planned_pct=draft.planned_pct,
                    created_by=actor_id,
                    updated_by=actor_id,
                )
            )
        await self._session.flush()
        return await self.list_for_project(project_id)
