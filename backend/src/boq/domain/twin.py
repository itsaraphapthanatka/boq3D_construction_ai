"""Digital Twin bounded context — zones (from IFC storeys), progress, QC issues, roll-up.

Milestone 6 (see [[ADR-021]]) overlays live status on the IFC model. Zones are derived from the
``storey`` captured per element at parse time; each carries a manual ``progress_percent``. QC issues
are pinned to a zone and/or a specific element (the IFC ``GlobalId`` the viewer can highlight). The
twin summary rolls progress + open-issue counts up to the project. Progress + quality only — earned
value is intentionally out of scope here.
"""

from __future__ import annotations

import enum
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from uuid import UUID

UNZONED = "Unzoned"  # bucket name for elements parsed without a storey


class ZoneStatus(enum.StrEnum):
    not_started = "not_started"
    in_progress = "in_progress"
    complete = "complete"


def status_for_progress(progress: float) -> ZoneStatus:
    """Derive a zone's status from its percent complete (no separate stored column)."""
    if progress <= 0:
        return ZoneStatus.not_started
    if progress >= 100:
        return ZoneStatus.complete
    return ZoneStatus.in_progress


def clamp_progress(progress: float) -> float:
    """Percent complete is bounded to [0, 100]."""
    return max(0.0, min(100.0, progress))


class IssueSeverity(enum.StrEnum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class IssueStatus(enum.StrEnum):
    open = "open"
    in_progress = "in_progress"
    closed = "closed"


@dataclass(slots=True)
class Zone:
    """A project-level twin unit derived from an IFC storey, carrying percent complete."""

    id: UUID
    project_id: UUID
    name: str
    progress_percent: float

    @property
    def status(self) -> ZoneStatus:
        return status_for_progress(self.progress_percent)


@dataclass(slots=True)
class Issue:
    """A QC observation / defect pinned to a zone and/or a specific element (IFC GlobalId)."""

    id: UUID
    project_id: UUID
    zone_id: UUID | None
    zone_name: str | None
    element_guid: str | None
    title: str
    description: str
    severity: IssueSeverity
    status: IssueStatus
    raised_on: date | None


@dataclass(slots=True)
class TwinSummary:
    """Project roll-up: overall percent complete + open-issue counts by severity."""

    project_id: UUID
    zone_count: int
    overall_progress: float
    open_issue_count: int
    open_by_severity: dict[IssueSeverity, int]


@dataclass(slots=True)
class ProgressSnapshot:
    """A point-in-time capture of a project's overall percent complete — one per day (upserted),
    plotted as the actual S-curve over time (per [[ADR-021]])."""

    id: UUID
    project_id: UUID
    captured_on: date
    overall_progress: float
    zone_count: int


@dataclass(slots=True)
class BaselinePoint:
    """One point on the project's *planned* progress curve (the baseline S-curve): a target percent
    complete by a date. The ordered points define Planned Value over time (per [[ADR-030]])."""

    id: UUID
    project_id: UUID
    planned_on: date
    planned_pct: float


def planned_pct_at(points: list[BaselinePoint], on: date) -> float:
    """The planned cumulative percent at ``on``, linearly interpolated between baseline points and
    clamped to the first/last point. Returns 0 if there is no baseline."""
    if not points:
        return 0.0
    pts = sorted(points, key=lambda p: p.planned_on)
    if on <= pts[0].planned_on:
        return pts[0].planned_pct
    if on >= pts[-1].planned_on:
        return pts[-1].planned_pct
    for earlier, later in zip(pts, pts[1:], strict=False):
        if earlier.planned_on <= on <= later.planned_on:
            span = (later.planned_on - earlier.planned_on).days
            if span == 0:
                return later.planned_pct
            frac = (on - earlier.planned_on).days / span
            return earlier.planned_pct + frac * (later.planned_pct - earlier.planned_pct)
    return pts[-1].planned_pct


@dataclass(slots=True)
class ElementStatus:
    """One model element's twin status, for the 3D heatmap: its zone's progress + derived status."""

    guid: str
    zone_name: str
    status: ZoneStatus
    progress: float


@dataclass(slots=True)
class Heatmap:
    """3D heatmap payload: per-element zone status + the GUIDs carrying an open issue. ``elements``
    are keyed by IFC ``GlobalId`` so the viewer can color each mesh; only elements whose storey has
    a zone are included (others render neutral)."""

    model_version_id: UUID | None
    elements: list[ElementStatus]
    issue_guids: list[str]


def overall_progress(zones: Iterable[Zone]) -> float:
    """Project percent complete = mean of zone progress (element-weighted later). 0 if no zones."""
    values = [z.progress_percent for z in zones]
    return sum(values) / len(values) if values else 0.0


def summarize(project_id: UUID, zones: list[Zone], issues: list[Issue]) -> TwinSummary:
    open_issues = [i for i in issues if i.status is not IssueStatus.closed]
    by_severity: dict[IssueSeverity, int] = {}
    for issue in open_issues:
        by_severity[issue.severity] = by_severity.get(issue.severity, 0) + 1
    return TwinSummary(
        project_id=project_id,
        zone_count=len(zones),
        overall_progress=overall_progress(zones),
        open_issue_count=len(open_issues),
        open_by_severity=by_severity,
    )


class TwinError(Exception):
    pass


class ZoneNotFound(TwinError):
    pass


class IssueNotFound(TwinError):
    pass
