from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.cost_control import CostControlService
from boq.application.insights import (
    CostFeedInput,
    InsightService,
    InvoiceFeedInput,
    cost_agent,
    procurement_agent,
    quality_agent,
    schedule_agent,
)
from boq.application.procurement import SupplierInvoiceService
from boq.application.twin import IssueDraft, TwinService
from boq.domain.insights import Insight, InsightCategory, InsightSeverity, rank
from boq.domain.projects import ProjectNotFound
from boq.domain.twin import Issue, IssueSeverity, IssueStatus, ZoneStatus
from boq.infrastructure.boq import (
    SqlAlchemyAuditLogRepository,
    SqlAlchemyBoqItemRepository,
    SqlAlchemyBoqRepository,
)
from boq.infrastructure.cost_control import SqlAlchemyCostControlRepository
from boq.infrastructure.db.session import Database
from boq.infrastructure.procurement import SqlAlchemySupplierInvoiceRepository
from boq.infrastructure.projects import ProjectModel, SqlAlchemyProjectRepository
from boq.infrastructure.twin import (
    SqlAlchemyBaselineRepository,
    SqlAlchemyIssueRepository,
    SqlAlchemySnapshotRepository,
    SqlAlchemyZoneRepository,
)

# --- Pure agents ---


def test_cost_agent_overrun_severity() -> None:
    items = [
        CostFeedInput("CC-A", "USD", "/cost-controls/a", variance=-200.0, revised=1000.0),  # 20%
        CostFeedInput("CC-B", "USD", "/cost-controls/b", variance=-50.0, revised=1000.0),  # 5%
        CostFeedInput("CC-C", "USD", "/cost-controls/c", variance=300.0, revised=1000.0),  # under
    ]
    out = cost_agent(items)
    assert [i.severity for i in out] == [InsightSeverity.critical, InsightSeverity.warning]
    assert out[0].category is InsightCategory.cost
    assert "exceeds revised budget" in out[0].detail


def _issue(
    severity: IssueSeverity, status: IssueStatus = IssueStatus.open, zone: str | None = "L1"
) -> Issue:
    return Issue(uuid4(), uuid4(), None, zone, None, "Crack", "", severity, status, None)


def test_quality_agent_filters_and_maps() -> None:
    issues = [
        _issue(IssueSeverity.critical),
        _issue(IssueSeverity.high),
        _issue(IssueSeverity.medium),  # below threshold → ignored
        _issue(IssueSeverity.critical, status=IssueStatus.closed),  # closed → ignored
    ]
    out = quality_agent(issues, "/twin")
    assert [i.severity for i in out] == [InsightSeverity.critical, InsightSeverity.warning]
    assert "in L1" in out[0].detail


def test_quality_agent_caps_the_flood() -> None:
    assert len(quality_agent([_issue(IssueSeverity.critical) for _ in range(40)], "/twin")) == 25


def test_procurement_agent() -> None:
    out = procurement_agent([InvoiceFeedInput("INV-1", "PO-1", 5000.0, "USD", "/cost-controls/1")])
    assert out[0].severity is InsightSeverity.warning
    assert out[0].category is InsightCategory.procurement
    assert "INV-1" in out[0].title and "PO-1" in out[0].detail


def test_schedule_agent() -> None:
    assert schedule_agent([], 0.0, "/twin") == []
    out = schedule_agent([ZoneStatus.not_started, ZoneStatus.complete], 50.0, "/twin")
    assert len(out) == 1 and out[0].severity is InsightSeverity.info
    assert "1 of 2 zones" in out[0].detail
    # everything complete → no nudge
    assert schedule_agent([ZoneStatus.complete], 100.0, "/twin") == []


def test_rank_orders_by_severity() -> None:
    info = Insight(InsightCategory.schedule, InsightSeverity.info, "i", "", ".")
    crit = Insight(InsightCategory.cost, InsightSeverity.critical, "c", "", ".")
    warn = Insight(InsightCategory.quality, InsightSeverity.warning, "w", "", ".")
    assert [i.severity for i in rank([info, warn, crit])] == [
        InsightSeverity.critical,
        InsightSeverity.warning,
        InsightSeverity.info,
    ]


# --- Orchestration (real services over the DB) ---


def _insight_service(session: AsyncSession) -> InsightService:
    audit = SqlAlchemyAuditLogRepository(session)
    cost = CostControlService(
        cost_controls=SqlAlchemyCostControlRepository(session),
        boqs=SqlAlchemyBoqRepository(session),
        items=SqlAlchemyBoqItemRepository(session),
        projects=SqlAlchemyProjectRepository(session),
        audit=audit,
    )
    twin = TwinService(
        projects=SqlAlchemyProjectRepository(session),
        zones=SqlAlchemyZoneRepository(session),
        issues=SqlAlchemyIssueRepository(session),
        snapshots=SqlAlchemySnapshotRepository(session),
        baseline=SqlAlchemyBaselineRepository(session),
        audit=audit,
    )
    invoices = SupplierInvoiceService(
        invoices=SqlAlchemySupplierInvoiceRepository(session),
        cost_controls=SqlAlchemyCostControlRepository(session),
        audit=audit,
    )
    return InsightService(cost_control=cost, twin=twin, invoices=invoices)


async def _make_project(database: Database, org_id: UUID) -> UUID:
    async with database.sessionmaker() as session:
        project = ProjectModel(
            id=uuid4(), org_id=org_id, code="P1", name="P", description=None, currency="USD"
        )
        session.add(project)
        await session.commit()
        return project.id


async def test_attention_feed_orchestrates_agents(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _make_project(database, org_id)
    async with database.sessionmaker() as session:
        await _insight_service(session)._twin.create_issue(
            org_id=org_id,
            project_id=project_id,
            draft=IssueDraft(title="Crack", description="", severity=IssueSeverity.critical),
            actor_id=actor,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        feed = await _insight_service(session).attention_feed(org_id=org_id, project_id=project_id)
    # No cost controls → only the open critical QC issue surfaces, as a critical insight.
    assert len(feed) == 1
    assert feed[0].category is InsightCategory.quality
    assert feed[0].severity is InsightSeverity.critical
    assert feed[0].link == f"/projects/{project_id}/twin"


async def test_attention_feed_unknown_project_raises(database: Database) -> None:
    async with database.sessionmaker() as session:
        with pytest.raises(ProjectNotFound):
            await _insight_service(session).attention_feed(org_id=uuid4(), project_id=uuid4())
