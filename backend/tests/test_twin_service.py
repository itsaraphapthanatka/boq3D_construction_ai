from __future__ import annotations

from datetime import date
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.twin import BaselinePointDraft, IssueDraft, TwinService
from boq.domain.models import IfcSchema, ModelStatus
from boq.domain.projects import ProjectNotFound
from boq.domain.twin import (
    Issue,
    IssueSeverity,
    IssueStatus,
    Zone,
    ZoneNotFound,
    ZoneStatus,
    overall_progress,
    status_for_progress,
    summarize,
)
from boq.infrastructure.boq import SqlAlchemyAuditLogRepository
from boq.infrastructure.db.session import Database
from boq.infrastructure.models import ModelVersionModel
from boq.infrastructure.projects import ProjectModel, SqlAlchemyProjectRepository
from boq.infrastructure.takeoff import ElementModel
from boq.infrastructure.twin import (
    SqlAlchemyBaselineRepository,
    SqlAlchemyIssueRepository,
    SqlAlchemySnapshotRepository,
    SqlAlchemyZoneRepository,
)


def _twin(session: AsyncSession) -> TwinService:
    return TwinService(
        projects=SqlAlchemyProjectRepository(session),
        zones=SqlAlchemyZoneRepository(session),
        issues=SqlAlchemyIssueRepository(session),
        snapshots=SqlAlchemySnapshotRepository(session),
        baseline=SqlAlchemyBaselineRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


async def _project_with_storeys(
    database: Database, org_id: UUID, storeys: list[str | None]
) -> UUID:
    """Project + a READY model version + one element per storey (None → folds into Unzoned)."""
    async with database.sessionmaker() as session:
        project = ProjectModel(
            id=uuid4(), org_id=org_id, code="P1", name="P", description=None, currency="USD"
        )
        session.add(project)
        mv = ModelVersionModel(
            id=uuid4(),
            project_id=project.id,
            version_no=1,
            original_filename="m.ifc",
            storage_key="k",
            file_sha256="x" * 64,
            size_bytes=1,
            status=ModelStatus.ready,
            ifc_schema=IfcSchema.ifc4,
            element_count=len(storeys),
        )
        session.add(mv)
        for i, st in enumerate(storeys):
            session.add(
                ElementModel(
                    id=uuid4(),
                    model_version_id=mv.id,
                    ifc_guid=f"g{i}",
                    ifc_type="IfcWall",
                    name=None,
                    predefined_type=None,
                    storey=st,
                    material=None,
                    properties={},
                )
            )
        await session.commit()
        return project.id


# --- Pure domain ---


def test_status_for_progress() -> None:
    assert status_for_progress(0) is ZoneStatus.not_started
    assert status_for_progress(0.1) is ZoneStatus.in_progress
    assert status_for_progress(99.9) is ZoneStatus.in_progress
    assert status_for_progress(100) is ZoneStatus.complete


def test_overall_progress_is_mean() -> None:
    zones = [Zone(uuid4(), uuid4(), "A", 100.0), Zone(uuid4(), uuid4(), "B", 0.0)]
    assert overall_progress(zones) == 50.0
    assert overall_progress([]) == 0.0


def test_summarize_counts_open_by_severity() -> None:
    pid = uuid4()
    zones = [Zone(uuid4(), pid, "A", 40.0)]
    issues = [
        Issue(uuid4(), pid, None, None, None, "t1", "", IssueSeverity.high, IssueStatus.open, None),
        Issue(
            uuid4(), pid, None, None, None, "t2", "", IssueSeverity.high, IssueStatus.closed, None
        ),
        Issue(
            uuid4(), pid, None, None, None, "t3", "", IssueSeverity.low, IssueStatus.in_progress,
            None,
        ),
    ]
    summary = summarize(pid, zones, issues)
    assert summary.zone_count == 1
    assert summary.overall_progress == 40.0
    assert summary.open_issue_count == 2  # closed excluded
    assert summary.open_by_severity == {IssueSeverity.high: 1, IssueSeverity.low: 1}


# --- Service ---


async def test_sync_zones_from_storeys(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["Level 2", "Level 1", None])
    async with database.sessionmaker() as session:
        zones = await _twin(session).sync_zones(
            org_id=org_id, project_id=project_id, actor_id=actor
        )
        await session.commit()
    assert sorted(z.name for z in zones) == ["Level 1", "Level 2", "Unzoned"]
    assert all(z.progress_percent == 0 for z in zones)
    # idempotent — re-sync creates no duplicates
    async with database.sessionmaker() as session:
        again = await _twin(session).sync_zones(
            org_id=org_id, project_id=project_id, actor_id=actor
        )
        await session.commit()
    assert len(again) == 3


async def test_update_zone_progress_and_clamp(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["L1"])
    async with database.sessionmaker() as session:
        (zone,) = await _twin(session).sync_zones(
            org_id=org_id, project_id=project_id, actor_id=actor
        )
        await session.commit()
        zone_id = zone.id
    async with database.sessionmaker() as session:
        updated = await _twin(session).update_zone_progress(
            org_id=org_id, project_id=project_id, zone_id=zone_id, progress=150, actor_id=actor
        )
        await session.commit()
    assert updated.progress_percent == 100.0  # clamped to [0, 100]
    assert updated.status is ZoneStatus.complete


async def test_update_zone_progress_unknown_raises(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["L1"])
    async with database.sessionmaker() as session:
        with pytest.raises(ZoneNotFound):
            await _twin(session).update_zone_progress(
                org_id=org_id, project_id=project_id, zone_id=uuid4(), progress=10, actor_id=actor
            )


async def test_create_and_list_issue(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["L1"])
    async with database.sessionmaker() as session:
        (zone,) = await _twin(session).sync_zones(
            org_id=org_id, project_id=project_id, actor_id=actor
        )
        await session.commit()
        zone_id = zone.id
    async with database.sessionmaker() as session:
        issue = await _twin(session).create_issue(
            org_id=org_id,
            project_id=project_id,
            draft=IssueDraft(
                title="Crack",
                description="in slab",
                severity=IssueSeverity.high,
                zone_id=zone_id,
                element_guid="GUID123",
            ),
            actor_id=actor,
        )
        await session.commit()
    assert issue.zone_name == "L1"  # resolved from zone_id
    assert issue.element_guid == "GUID123"
    assert issue.status is IssueStatus.open
    async with database.sessionmaker() as session:
        issues = await _twin(session).list_issues(org_id=org_id, project_id=project_id)
    assert [i.title for i in issues] == ["Crack"]


async def test_create_issue_unknown_zone_raises(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["L1"])
    async with database.sessionmaker() as session:
        with pytest.raises(ZoneNotFound):
            await _twin(session).create_issue(
                org_id=org_id,
                project_id=project_id,
                draft=IssueDraft(title="x", description="", severity=IssueSeverity.low,
                                 zone_id=uuid4()),
                actor_id=actor,
            )


async def test_update_issue_close(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["L1"])
    async with database.sessionmaker() as session:
        issue = await _twin(session).create_issue(
            org_id=org_id,
            project_id=project_id,
            draft=IssueDraft(title="x", description="", severity=IssueSeverity.low),
            actor_id=actor,
        )
        await session.commit()
        issue_id = issue.id
    async with database.sessionmaker() as session:
        updated = await _twin(session).update_issue(
            org_id=org_id,
            project_id=project_id,
            issue_id=issue_id,
            actor_id=actor,
            status=IssueStatus.closed,
        )
        await session.commit()
    assert updated.status is IssueStatus.closed


async def test_summary_rollup(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["L1", "L2"])
    async with database.sessionmaker() as session:
        twin = _twin(session)
        zones = await twin.sync_zones(org_id=org_id, project_id=project_id, actor_id=actor)
        await session.commit()
        by_name = {z.name: z.id for z in zones}
    async with database.sessionmaker() as session:
        twin = _twin(session)
        await twin.update_zone_progress(
            org_id=org_id, project_id=project_id, zone_id=by_name["L1"], progress=100,
            actor_id=actor,
        )
        await twin.update_zone_progress(
            org_id=org_id, project_id=project_id, zone_id=by_name["L2"], progress=0, actor_id=actor
        )
        await twin.create_issue(
            org_id=org_id,
            project_id=project_id,
            draft=IssueDraft(
                title="open one", description="", severity=IssueSeverity.critical,
                zone_id=by_name["L1"],
            ),
            actor_id=actor,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        summary = await _twin(session).summary(org_id=org_id, project_id=project_id)
    assert summary.zone_count == 2
    assert summary.overall_progress == 50.0
    assert summary.open_issue_count == 1
    assert summary.open_by_severity == {IssueSeverity.critical: 1}


async def test_heatmap_colors_elements_by_zone_and_flags_issues(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    # g0,g1 in L1; g2 in L2 (the helper assigns ifc_guid f"g{i}").
    project_id = await _project_with_storeys(database, org_id, ["L1", "L1", "L2"])
    async with database.sessionmaker() as session:
        twin = _twin(session)
        zones = await twin.sync_zones(org_id=org_id, project_id=project_id, actor_id=actor)
        await session.commit()
        by_name = {z.name: z.id for z in zones}
    async with database.sessionmaker() as session:
        twin = _twin(session)
        await twin.update_zone_progress(
            org_id=org_id, project_id=project_id, zone_id=by_name["L1"], progress=100,
            actor_id=actor,
        )
        await twin.create_issue(
            org_id=org_id,
            project_id=project_id,
            draft=IssueDraft(
                title="defect", description="", severity=IssueSeverity.high,
                zone_id=by_name["L1"], element_guid="g0",
            ),
            actor_id=actor,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        heatmap = await _twin(session).heatmap(org_id=org_id, project_id=project_id)
    assert heatmap.model_version_id is not None
    by_guid = {e.guid: e for e in heatmap.elements}
    assert set(by_guid) == {"g0", "g1", "g2"}
    assert by_guid["g0"].status is ZoneStatus.complete and by_guid["g0"].progress == 100.0
    assert by_guid["g1"].status is ZoneStatus.complete  # same zone as g0
    assert by_guid["g2"].status is ZoneStatus.not_started
    assert heatmap.issue_guids == ["g0"]


async def test_heatmap_empty_without_model(database: Database) -> None:
    org_id = uuid4()
    async with database.sessionmaker() as session:
        project = ProjectModel(
            id=uuid4(), org_id=org_id, code="NOMDL", name="P", description=None, currency="USD"
        )
        session.add(project)
        await session.commit()
        project_id = project.id
    async with database.sessionmaker() as session:
        heatmap = await _twin(session).heatmap(org_id=org_id, project_id=project_id)
    assert heatmap.model_version_id is None
    assert heatmap.elements == []
    assert heatmap.issue_guids == []


async def test_capture_and_list_snapshots(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["L1", "L2"])
    async with database.sessionmaker() as session:
        twin = _twin(session)
        zones = await twin.sync_zones(org_id=org_id, project_id=project_id, actor_id=actor)
        await session.commit()
        l1 = next(z.id for z in zones if z.name == "L1")
    # Day 1: L1 at 50%, both zones → overall 25.
    async with database.sessionmaker() as session:
        twin = _twin(session)
        await twin.update_zone_progress(
            org_id=org_id, project_id=project_id, zone_id=l1, progress=50, actor_id=actor
        )
        snap1 = await twin.capture_snapshot(
            org_id=org_id, project_id=project_id, captured_on=date(2026, 6, 1), actor_id=actor
        )
        await session.commit()
    assert snap1.overall_progress == 25.0
    assert snap1.zone_count == 2
    # Day 2: L1 to 100 → overall 50.
    async with database.sessionmaker() as session:
        twin = _twin(session)
        await twin.update_zone_progress(
            org_id=org_id, project_id=project_id, zone_id=l1, progress=100, actor_id=actor
        )
        await twin.capture_snapshot(
            org_id=org_id, project_id=project_id, captured_on=date(2026, 6, 2), actor_id=actor
        )
        await session.commit()
    async with database.sessionmaker() as session:
        snaps = await _twin(session).list_snapshots(org_id=org_id, project_id=project_id)
    assert [(s.captured_on, s.overall_progress) for s in snaps] == [
        (date(2026, 6, 1), 25.0),
        (date(2026, 6, 2), 50.0),
    ]


async def test_snapshot_upsert_same_day(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["L1"])
    async with database.sessionmaker() as session:
        twin = _twin(session)
        (zone,) = await twin.sync_zones(org_id=org_id, project_id=project_id, actor_id=actor)
        await session.commit()
        zone_id = zone.id
    day = date(2026, 6, 5)
    async with database.sessionmaker() as session:
        twin = _twin(session)
        await twin.capture_snapshot(
            org_id=org_id, project_id=project_id, captured_on=day, actor_id=actor
        )  # 0%
        await twin.update_zone_progress(
            org_id=org_id, project_id=project_id, zone_id=zone_id, progress=80, actor_id=actor
        )
        await twin.capture_snapshot(
            org_id=org_id, project_id=project_id, captured_on=day, actor_id=actor
        )  # re-capture same day → upsert
        await session.commit()
    async with database.sessionmaker() as session:
        snaps = await _twin(session).list_snapshots(org_id=org_id, project_id=project_id)
    assert len(snaps) == 1  # one row per day
    assert snaps[0].overall_progress == 80.0  # updated to the latest value


async def test_project_ownership_enforced(database: Database) -> None:
    org_id, other_org, actor = uuid4(), uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["L1"])
    async with database.sessionmaker() as session:
        await _twin(session).sync_zones(org_id=org_id, project_id=project_id, actor_id=actor)
        await session.commit()
    async with database.sessionmaker() as session:
        with pytest.raises(ProjectNotFound):
            await _twin(session).list_zones(org_id=other_org, project_id=project_id)


async def test_set_and_list_baseline_round_trip(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["L1"])
    drafts = [
        BaselinePointDraft(planned_on=date(2026, 1, 1), planned_pct=0.0),
        BaselinePointDraft(planned_on=date(2026, 6, 1), planned_pct=50.0),
        BaselinePointDraft(planned_on=date(2026, 12, 1), planned_pct=120.0),  # clamped → 100
    ]
    async with database.sessionmaker() as session:
        saved = await _twin(session).set_baseline(
            org_id=org_id, project_id=project_id, drafts=drafts, actor_id=actor
        )
        await session.commit()
    assert [p.planned_pct for p in saved] == [0.0, 50.0, 100.0]  # ordered + clamped
    async with database.sessionmaker() as session:
        listed = await _twin(session).list_baseline(org_id=org_id, project_id=project_id)
    assert [(p.planned_on, p.planned_pct) for p in listed] == [
        (date(2026, 1, 1), 0.0),
        (date(2026, 6, 1), 50.0),
        (date(2026, 12, 1), 100.0),
    ]
    # replace() is a full swap, not an append
    async with database.sessionmaker() as session:
        await _twin(session).set_baseline(
            org_id=org_id,
            project_id=project_id,
            drafts=[BaselinePointDraft(planned_on=date(2026, 3, 1), planned_pct=25.0)],
            actor_id=actor,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        after = await _twin(session).list_baseline(org_id=org_id, project_id=project_id)
    assert [(p.planned_on, p.planned_pct) for p in after] == [(date(2026, 3, 1), 25.0)]


async def test_baseline_project_ownership_enforced(database: Database) -> None:
    org_id, other_org = uuid4(), uuid4()
    project_id = await _project_with_storeys(database, org_id, ["L1"])
    async with database.sessionmaker() as session:
        with pytest.raises(ProjectNotFound):
            await _twin(session).list_baseline(org_id=other_org, project_id=project_id)
