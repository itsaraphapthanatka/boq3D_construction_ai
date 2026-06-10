"""Digital Twin endpoints: zones + progress, QC issues, project roll-up (Milestone 6)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from boq.application.earned_value import EarnedValueService
from boq.application.twin import BaselinePointDraft, IssueDraft, TwinService
from boq.domain.identity.entities import Role
from boq.domain.projects import ProjectNotFound
from boq.domain.twin import (
    Heatmap,
    Issue,
    IssueNotFound,
    ProgressSnapshot,
    TwinSummary,
    Zone,
    ZoneNotFound,
)
from boq.presentation.api.v1.schemas import (
    BaselinePointResponse,
    BaselineSetRequest,
    EarnedValueResponse,
    ElementStatusResponse,
    HeatmapResponse,
    IssueCreateRequest,
    IssueResponse,
    IssueUpdateRequest,
    SnapshotCaptureRequest,
    SnapshotResponse,
    TwinSummaryResponse,
    ZoneProgressUpdateRequest,
    ZoneResponse,
)
from boq.presentation.dependencies import (
    CurrentUser,
    get_current_user,
    get_earned_value_service,
    get_twin_service,
    require_roles,
)

router = APIRouter(tags=["twin"])

_NOT_FOUND = status.HTTP_404_NOT_FOUND


def _zone_response(zone: Zone) -> ZoneResponse:
    return ZoneResponse(
        id=zone.id, name=zone.name, progress_percent=zone.progress_percent, status=zone.status
    )


def _issue_response(issue: Issue) -> IssueResponse:
    return IssueResponse(
        id=issue.id,
        zone_id=issue.zone_id,
        zone_name=issue.zone_name,
        element_guid=issue.element_guid,
        title=issue.title,
        description=issue.description,
        severity=issue.severity,
        status=issue.status,
        raised_on=issue.raised_on,
    )


def _snapshot_response(s: ProgressSnapshot) -> SnapshotResponse:
    return SnapshotResponse(
        id=s.id,
        captured_on=s.captured_on,
        overall_progress=s.overall_progress,
        zone_count=s.zone_count,
    )


def _heatmap_response(heatmap: Heatmap) -> HeatmapResponse:
    return HeatmapResponse(
        model_version_id=heatmap.model_version_id,
        elements=[
            ElementStatusResponse(
                guid=e.guid, zone_name=e.zone_name, status=e.status, progress=e.progress
            )
            for e in heatmap.elements
        ],
        issue_guids=heatmap.issue_guids,
    )


def _summary_response(summary: TwinSummary) -> TwinSummaryResponse:
    return TwinSummaryResponse(
        project_id=summary.project_id,
        zone_count=summary.zone_count,
        overall_progress=summary.overall_progress,
        open_issue_count=summary.open_issue_count,
        open_by_severity={sev: n for sev, n in summary.open_by_severity.items()},
    )


# --- Zones ---


@router.post(
    "/projects/{project_id}/twin/zones/sync",
    response_model=list[ZoneResponse],
    summary="Sync zones from the project's IFC storeys (idempotent; preserves progress)",
)
async def sync_zones(
    project_id: UUID,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: TwinService = Depends(get_twin_service),
) -> list[ZoneResponse]:
    try:
        zones = await service.sync_zones(
            org_id=user.org_id, project_id=project_id, actor_id=user.id
        )
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    return [_zone_response(z) for z in zones]


@router.get("/projects/{project_id}/twin/zones", response_model=list[ZoneResponse])
async def list_zones(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: TwinService = Depends(get_twin_service),
) -> list[ZoneResponse]:
    try:
        zones = await service.list_zones(org_id=user.org_id, project_id=project_id)
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    return [_zone_response(z) for z in zones]


@router.patch(
    "/projects/{project_id}/twin/zones/{zone_id}",
    response_model=ZoneResponse,
    summary="Set a zone's percent complete",
)
async def update_zone_progress(
    project_id: UUID,
    zone_id: UUID,
    body: ZoneProgressUpdateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: TwinService = Depends(get_twin_service),
) -> ZoneResponse:
    try:
        zone = await service.update_zone_progress(
            org_id=user.org_id,
            project_id=project_id,
            zone_id=zone_id,
            progress=body.progress_percent,
            actor_id=user.id,
        )
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    except ZoneNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Zone not found") from exc
    return _zone_response(zone)


# --- Issues ---


@router.post(
    "/projects/{project_id}/twin/issues",
    response_model=IssueResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Raise a QC issue (pinned to a zone and/or element)",
)
async def create_issue(
    project_id: UUID,
    body: IssueCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: TwinService = Depends(get_twin_service),
) -> IssueResponse:
    try:
        issue = await service.create_issue(
            org_id=user.org_id,
            project_id=project_id,
            draft=IssueDraft(
                title=body.title,
                description=body.description,
                severity=body.severity,
                zone_id=body.zone_id,
                element_guid=body.element_guid,
                raised_on=body.raised_on,
            ),
            actor_id=user.id,
        )
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    except ZoneNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Zone not found") from exc
    return _issue_response(issue)


@router.get("/projects/{project_id}/twin/issues", response_model=list[IssueResponse])
async def list_issues(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: TwinService = Depends(get_twin_service),
) -> list[IssueResponse]:
    try:
        issues = await service.list_issues(org_id=user.org_id, project_id=project_id)
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    return [_issue_response(i) for i in issues]


@router.patch(
    "/projects/{project_id}/twin/issues/{issue_id}",
    response_model=IssueResponse,
    summary="Update a QC issue (status / severity / text)",
)
async def update_issue(
    project_id: UUID,
    issue_id: UUID,
    body: IssueUpdateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: TwinService = Depends(get_twin_service),
) -> IssueResponse:
    try:
        issue = await service.update_issue(
            org_id=user.org_id,
            project_id=project_id,
            issue_id=issue_id,
            actor_id=user.id,
            title=body.title,
            description=body.description,
            severity=body.severity,
            status=body.status,
        )
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    except IssueNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Issue not found") from exc
    return _issue_response(issue)


# --- Roll-up ---


@router.get(
    "/projects/{project_id}/twin",
    response_model=TwinSummaryResponse,
    summary="Project twin roll-up: overall progress + open-issue counts",
)
async def twin_summary(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: TwinService = Depends(get_twin_service),
) -> TwinSummaryResponse:
    try:
        summary = await service.summary(org_id=user.org_id, project_id=project_id)
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    return _summary_response(summary)


@router.get(
    "/projects/{project_id}/twin/heatmap",
    response_model=HeatmapResponse,
    summary="Per-element zone status + open-issue GUIDs, for coloring the 3D model",
)
async def twin_heatmap(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: TwinService = Depends(get_twin_service),
) -> HeatmapResponse:
    try:
        heatmap = await service.heatmap(org_id=user.org_id, project_id=project_id)
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    return _heatmap_response(heatmap)


# --- Progress snapshots / S-curve (M6.3) ---


@router.post(
    "/projects/{project_id}/twin/snapshots",
    response_model=SnapshotResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Capture the project's current overall progress (one snapshot per day; upserted)",
)
async def capture_snapshot(
    project_id: UUID,
    body: SnapshotCaptureRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: TwinService = Depends(get_twin_service),
) -> SnapshotResponse:
    captured_on = body.captured_on or datetime.now(UTC).date()
    try:
        snapshot = await service.capture_snapshot(
            org_id=user.org_id, project_id=project_id, captured_on=captured_on, actor_id=user.id
        )
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    return _snapshot_response(snapshot)


@router.get(
    "/projects/{project_id}/twin/snapshots",
    response_model=list[SnapshotResponse],
    summary="Progress snapshots over time (the actual S-curve)",
)
async def list_snapshots(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: TwinService = Depends(get_twin_service),
) -> list[SnapshotResponse]:
    try:
        snapshots = await service.list_snapshots(org_id=user.org_id, project_id=project_id)
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    return [_snapshot_response(s) for s in snapshots]


@router.get(
    "/projects/{project_id}/twin/earned-value",
    response_model=EarnedValueResponse,
    summary="Earned Value: Digital Twin progress × budget vs actual cost (CV / CPI)",
)
async def get_earned_value(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: EarnedValueService = Depends(get_earned_value_service),
) -> EarnedValueResponse:
    ev = await service.for_project(org_id=user.org_id, project_id=project_id)
    return EarnedValueResponse(
        overall_progress=ev.overall_progress,
        planned_progress=ev.planned_progress,
        budget=ev.budget,
        earned_value=ev.earned_value,
        planned_value=ev.planned_value,
        actual_cost=ev.actual_cost,
        cost_variance=ev.cost_variance,
        schedule_variance=ev.schedule_variance,
        cpi=ev.cpi,
        spi=ev.spi,
        currency=ev.currency,
    )


@router.get(
    "/projects/{project_id}/twin/baseline",
    response_model=list[BaselinePointResponse],
    summary="The project's planned-progress baseline points (the planned S-curve)",
)
async def list_baseline(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: TwinService = Depends(get_twin_service),
) -> list[BaselinePointResponse]:
    try:
        points = await service.list_baseline(org_id=user.org_id, project_id=project_id)
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    return [
        BaselinePointResponse(id=p.id, planned_on=p.planned_on, planned_pct=p.planned_pct)
        for p in points
    ]


@router.put(
    "/projects/{project_id}/twin/baseline",
    response_model=list[BaselinePointResponse],
    summary="Replace the project's planned-progress baseline (PV for EVM)",
)
async def set_baseline(
    project_id: UUID,
    body: BaselineSetRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: TwinService = Depends(get_twin_service),
) -> list[BaselinePointResponse]:
    try:
        points = await service.set_baseline(
            org_id=user.org_id,
            project_id=project_id,
            drafts=[
                BaselinePointDraft(planned_on=p.planned_on, planned_pct=p.planned_pct)
                for p in body.points
            ],
            actor_id=user.id,
        )
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    return [
        BaselinePointResponse(id=p.id, planned_on=p.planned_on, planned_pct=p.planned_pct)
        for p in points
    ]
