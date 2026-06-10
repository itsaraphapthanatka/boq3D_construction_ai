"""Digital Twin use cases: zone sync + progress, QC issues, project roll-up; ports."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from boq.application.boq import AuditLogRepository
from boq.application.projects import ProjectRepository
from boq.domain.projects import ProjectNotFound
from boq.domain.twin import (
    BaselinePoint,
    ElementStatus,
    Heatmap,
    Issue,
    IssueNotFound,
    IssueSeverity,
    IssueStatus,
    ProgressSnapshot,
    TwinSummary,
    Zone,
    ZoneNotFound,
    clamp_progress,
    overall_progress,
    summarize,
)


@dataclass(slots=True)
class BaselinePointDraft:
    planned_on: date
    planned_pct: float


@dataclass(slots=True)
class IssueDraft:
    title: str
    description: str
    severity: IssueSeverity
    zone_id: UUID | None = None
    element_guid: str | None = None
    raised_on: date | None = None


@dataclass(slots=True)
class ElementZone:
    """An element's IFC GlobalId paired with its zone name (storey, or "Unzoned")."""

    guid: str
    zone_name: str


class ZoneRepository(ABC):
    @abstractmethod
    async def distinct_storeys_for_project(self, project_id: UUID) -> list[str]: ...

    @abstractmethod
    async def current_model_version_id(self, project_id: UUID) -> UUID | None: ...

    @abstractmethod
    async def element_zones_for_project(self, project_id: UUID) -> list[ElementZone]: ...

    @abstractmethod
    async def upsert_names(
        self, *, project_id: UUID, names: list[str], actor_id: UUID
    ) -> None: ...

    @abstractmethod
    async def list_for_project(self, project_id: UUID) -> list[Zone]: ...

    @abstractmethod
    async def get_for_project(self, *, project_id: UUID, zone_id: UUID) -> Zone | None: ...

    @abstractmethod
    async def update_progress(self, *, zone: Zone, actor_id: UUID) -> Zone: ...


class SnapshotRepository(ABC):
    @abstractmethod
    async def upsert(
        self,
        *,
        project_id: UUID,
        captured_on: date,
        overall_progress: float,
        zone_count: int,
        actor_id: UUID,
    ) -> ProgressSnapshot: ...

    @abstractmethod
    async def list_for_project(self, project_id: UUID) -> list[ProgressSnapshot]: ...


class IssueRepository(ABC):
    @abstractmethod
    async def create(self, *, project_id: UUID, draft: IssueDraft, actor_id: UUID) -> Issue: ...

    @abstractmethod
    async def list_for_project(self, project_id: UUID) -> list[Issue]: ...

    @abstractmethod
    async def get_for_project(self, *, project_id: UUID, issue_id: UUID) -> Issue | None: ...

    @abstractmethod
    async def update(self, *, issue: Issue, actor_id: UUID) -> Issue: ...


class BaselineRepository(ABC):
    @abstractmethod
    async def list_for_project(self, project_id: UUID) -> list[BaselinePoint]: ...

    @abstractmethod
    async def replace(
        self, *, project_id: UUID, drafts: list[BaselinePointDraft], actor_id: UUID
    ) -> list[BaselinePoint]: ...


class TwinService:
    def __init__(
        self,
        *,
        projects: ProjectRepository,
        zones: ZoneRepository,
        issues: IssueRepository,
        snapshots: SnapshotRepository,
        baseline: BaselineRepository,
        audit: AuditLogRepository,
    ) -> None:
        self._projects = projects
        self._zones = zones
        self._issues = issues
        self._snapshots = snapshots
        self._baseline = baseline
        self._audit = audit

    async def list_baseline(self, *, org_id: UUID, project_id: UUID) -> list[BaselinePoint]:
        await self._require_project(org_id=org_id, project_id=project_id)
        return await self._baseline.list_for_project(project_id)

    async def set_baseline(
        self,
        *,
        org_id: UUID,
        project_id: UUID,
        drafts: list[BaselinePointDraft],
        actor_id: UUID,
    ) -> list[BaselinePoint]:
        """Replace the project's planned-progress baseline with the given points (clamped 0–100)."""
        await self._require_project(org_id=org_id, project_id=project_id)
        clamped = [
            BaselinePointDraft(planned_on=d.planned_on, planned_pct=clamp_progress(d.planned_pct))
            for d in drafts
        ]
        points = await self._baseline.replace(
            project_id=project_id, drafts=clamped, actor_id=actor_id
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="twin.set_baseline",
            entity_type="twin_baseline",
            entity_id=project_id,
            before={},
            after={"point_count": len(points)},
        )
        return points

    async def _require_project(self, *, org_id: UUID, project_id: UUID) -> None:
        if await self._projects.get(org_id=org_id, project_id=project_id) is None:
            raise ProjectNotFound

    # --- Zones ---

    async def sync_zones(self, *, org_id: UUID, project_id: UUID, actor_id: UUID) -> list[Zone]:
        """Create a zone for each distinct storey of the project's current model (preserving the
        progress of zones that already exist). Never deletes — storeys are append-only here."""
        await self._require_project(org_id=org_id, project_id=project_id)
        names = await self._zones.distinct_storeys_for_project(project_id)
        await self._zones.upsert_names(project_id=project_id, names=names, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="twin_zone.sync",
            entity_type="project",
            entity_id=project_id,
            before={},
            after={"storeys": len(names)},
        )
        return await self._zones.list_for_project(project_id)

    async def list_zones(self, *, org_id: UUID, project_id: UUID) -> list[Zone]:
        await self._require_project(org_id=org_id, project_id=project_id)
        return await self._zones.list_for_project(project_id)

    async def update_zone_progress(
        self, *, org_id: UUID, project_id: UUID, zone_id: UUID, progress: float, actor_id: UUID
    ) -> Zone:
        await self._require_project(org_id=org_id, project_id=project_id)
        zone = await self._zones.get_for_project(project_id=project_id, zone_id=zone_id)
        if zone is None:
            raise ZoneNotFound
        zone.progress_percent = clamp_progress(progress)
        updated = await self._zones.update_progress(zone=zone, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="twin_zone.progress",
            entity_type="twin_zone",
            entity_id=zone_id,
            before={},
            after={"progress_percent": updated.progress_percent, "status": updated.status.value},
        )
        return updated

    # --- Issues ---

    async def create_issue(
        self, *, org_id: UUID, project_id: UUID, draft: IssueDraft, actor_id: UUID
    ) -> Issue:
        await self._require_project(org_id=org_id, project_id=project_id)
        if draft.zone_id is not None:
            if await self._zones.get_for_project(
                project_id=project_id, zone_id=draft.zone_id
            ) is None:
                raise ZoneNotFound
        issue = await self._issues.create(project_id=project_id, draft=draft, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="twin_issue.create",
            entity_type="twin_issue",
            entity_id=issue.id,
            before={},
            after={"title": issue.title, "severity": issue.severity.value},
        )
        return issue

    async def list_issues(self, *, org_id: UUID, project_id: UUID) -> list[Issue]:
        await self._require_project(org_id=org_id, project_id=project_id)
        return await self._issues.list_for_project(project_id)

    async def update_issue(
        self,
        *,
        org_id: UUID,
        project_id: UUID,
        issue_id: UUID,
        actor_id: UUID,
        title: str | None = None,
        description: str | None = None,
        severity: IssueSeverity | None = None,
        status: IssueStatus | None = None,
    ) -> Issue:
        await self._require_project(org_id=org_id, project_id=project_id)
        issue = await self._issues.get_for_project(project_id=project_id, issue_id=issue_id)
        if issue is None:
            raise IssueNotFound
        if title is not None:
            issue.title = title
        if description is not None:
            issue.description = description
        if severity is not None:
            issue.severity = severity
        if status is not None:
            issue.status = status
        updated = await self._issues.update(issue=issue, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="twin_issue.update",
            entity_type="twin_issue",
            entity_id=issue_id,
            before={},
            after={"status": updated.status.value, "severity": updated.severity.value},
        )
        return updated

    # --- Roll-up ---

    async def summary(self, *, org_id: UUID, project_id: UUID) -> TwinSummary:
        await self._require_project(org_id=org_id, project_id=project_id)
        zones = await self._zones.list_for_project(project_id)
        issues = await self._issues.list_for_project(project_id)
        return summarize(project_id, zones, issues)

    async def heatmap(self, *, org_id: UUID, project_id: UUID) -> Heatmap:
        """Per-element zone status (for coloring the 3D viewer) + the GUIDs with an open issue."""
        await self._require_project(org_id=org_id, project_id=project_id)
        zones_by_name = {z.name: z for z in await self._zones.list_for_project(project_id)}
        element_zones = await self._zones.element_zones_for_project(project_id)
        model_version_id = await self._zones.current_model_version_id(project_id)
        elements: list[ElementStatus] = []
        for ez in element_zones:
            zone = zones_by_name.get(ez.zone_name)
            if zone is not None:
                elements.append(
                    ElementStatus(
                        guid=ez.guid,
                        zone_name=zone.name,
                        status=zone.status,
                        progress=zone.progress_percent,
                    )
                )
        issues = await self._issues.list_for_project(project_id)
        issue_guids = sorted(
            {
                i.element_guid
                for i in issues
                if i.element_guid and i.status is not IssueStatus.closed
            }
        )
        return Heatmap(
            model_version_id=model_version_id, elements=elements, issue_guids=issue_guids
        )

    # --- Progress snapshots / S-curve ---

    async def capture_snapshot(
        self, *, org_id: UUID, project_id: UUID, captured_on: date, actor_id: UUID
    ) -> ProgressSnapshot:
        """Record the project's current overall progress for ``captured_on`` (one/day, upserted)."""
        await self._require_project(org_id=org_id, project_id=project_id)
        zones = await self._zones.list_for_project(project_id)
        snapshot = await self._snapshots.upsert(
            project_id=project_id,
            captured_on=captured_on,
            overall_progress=overall_progress(zones),
            zone_count=len(zones),
            actor_id=actor_id,
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="twin_snapshot.capture",
            entity_type="twin_snapshot",
            entity_id=snapshot.id,
            before={},
            after={
                "captured_on": snapshot.captured_on.isoformat(),
                "overall_progress": snapshot.overall_progress,
            },
        )
        return snapshot

    async def list_snapshots(self, *, org_id: UUID, project_id: UUID) -> list[ProgressSnapshot]:
        await self._require_project(org_id=org_id, project_id=project_id)
        return await self._snapshots.list_for_project(project_id)
