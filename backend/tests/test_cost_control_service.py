from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.boq import BoqDraft, BoqItemDraft
from boq.application.cost_control import (
    CommitmentDraft,
    CommitmentLineDraft,
    CostControlService,
    CostEntryDraft,
    VariationDraft,
    VariationLineDraft,
)
from boq.domain.cost_control import (
    CommitmentStatus,
    CostCategory,
    CostControlLineNotFound,
    CostControlNotFound,
    SourceBoqNotFound,
    VariationStatus,
)
from boq.domain.takeoff import QuantityKind
from boq.infrastructure.boq import (
    SqlAlchemyAuditLogRepository,
    SqlAlchemyBoqItemRepository,
    SqlAlchemyBoqRepository,
)
from boq.infrastructure.cost_control import SqlAlchemyCostControlRepository
from boq.infrastructure.db.session import Database
from boq.infrastructure.projects import ProjectModel, SqlAlchemyProjectRepository


def _service(session: AsyncSession) -> CostControlService:
    return CostControlService(
        cost_controls=SqlAlchemyCostControlRepository(session),
        boqs=SqlAlchemyBoqRepository(session),
        items=SqlAlchemyBoqItemRepository(session),
        projects=SqlAlchemyProjectRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


async def _seed_priced_boq(
    database: Database, org_id: UUID, actor_id: UUID
) -> tuple[UUID, UUID]:
    """A 2-line USD BOQ: built-up B2010 (qty 2 @ L40/M50/E30) + flat B1010 (qty 5 @ 80)."""
    async with database.sessionmaker() as session:
        project = ProjectModel(
            id=uuid4(), org_id=org_id, code="P1", name="P", description=None, currency="USD"
        )
        session.add(project)
        await session.commit()
        project_id = project.id
    async with database.sessionmaker() as session:
        boq = await SqlAlchemyBoqRepository(session).create(
            BoqDraft(
                project_id=project_id,
                model_version_id=uuid4(),
                classification_system_id=uuid4(),
                name="B",
                currency="USD",
                items=[
                    BoqItemDraft(
                        classification_code="B2010",
                        classification_title="Walls",
                        description="walls",
                        unit="m3",
                        quantity_kind=QuantityKind.volume,
                        quantity=2.0,
                        contributions=[],
                    ),
                    BoqItemDraft(
                        classification_code="B1010",
                        classification_title="Foundations",
                        description="foundations",
                        unit="m2",
                        quantity_kind=QuantityKind.area,
                        quantity=5.0,
                        contributions=[],
                    ),
                ],
            ),
            actor_id=actor_id,
        )
        await session.commit()
        boq_id = boq.id
    async with database.sessionmaker() as session:
        repo = SqlAlchemyBoqItemRepository(session)
        for item in await repo.list_all_for_boq(boq_id):
            if item.classification_code == "B2010":  # built-up
                item.rate, item.amount = 120.0, item.quantity * 120.0
                item.labor_rate, item.material_rate, item.equipment_rate = 40.0, 50.0, 30.0
            else:  # flat
                item.rate, item.amount = 80.0, item.quantity * 80.0
            await repo.set_pricing(item)
        await session.commit()
    return project_id, boq_id


async def test_cost_control_baselines_lme_budget_from_boq(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    project_id, boq_id = await _seed_priced_boq(database, org_id, actor_id)

    async with database.sessionmaker() as session:
        cost_control = await _service(session).create_from_boq(
            org_id=org_id, project_id=project_id, boq_id=boq_id, name="CC-1", actor_id=actor_id
        )
        await session.commit()
        cc_id = cost_control.id
    assert cost_control.line_count == 2
    assert cost_control.currency == "USD"

    async with database.sessionmaker() as session:
        service = _service(session)
        report = await service.report(org_id=org_id, cost_control_id=cc_id)
        lines = await service.list_lines(org_id=org_id, cost_control_id=cc_id)

    # B2010 qty2 -> L80 / M100 / E60 (built-up); B1010 qty5*80=400 -> unallocated (flat).
    assert abs(report.budget.labor - 80.0) < 1e-6
    assert abs(report.budget.material - 100.0) < 1e-6
    assert abs(report.budget.equipment - 60.0) < 1e-6
    assert abs(report.budget.unallocated - 400.0) < 1e-6
    assert abs(report.budget_total - 640.0) < 1e-6  # 240 built-up + 400 flat
    # No commitments/actuals/variations yet → revised == budget, forecast == budget, variance 0.
    assert abs(report.revised_budget_total - 640.0) < 1e-6
    assert abs(report.forecast_total - 640.0) < 1e-6
    assert abs(report.variance_total - 0.0) < 1e-6
    # Per-line snapshot: the built-up line carries its split, the flat line is all unallocated.
    by_code = {line.classification_code: line for line in lines}
    assert abs(by_code["B2010"].budget.equipment - 60.0) < 1e-6
    assert abs(by_code["B1010"].budget.unallocated - 400.0) < 1e-6
    assert abs(by_code["B1010"].budget.labor - 0.0) < 1e-6


async def test_cost_control_survives_source_boq_deletion(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    project_id, boq_id = await _seed_priced_boq(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        cost_control = await _service(session).create_from_boq(
            org_id=org_id, project_id=project_id, boq_id=boq_id, name="CC-1", actor_id=actor_id
        )
        await session.commit()
        cc_id = cost_control.id
    # Delete the source BOQ — the cost control is a snapshot (no FK) and must remain.
    async with database.sessionmaker() as session:
        await SqlAlchemyBoqRepository(session).delete(boq_id=boq_id)
        await session.commit()
    async with database.sessionmaker() as session:
        service = _service(session)
        still_there = await service.get(org_id=org_id, cost_control_id=cc_id)
        report = await service.report(org_id=org_id, cost_control_id=cc_id)
    assert still_there.boq_id == boq_id
    assert abs(report.budget_total - 640.0) < 1e-6


async def test_create_from_missing_boq_raises(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        project = ProjectModel(
            id=uuid4(), org_id=org_id, code="P2", name="P2", description=None, currency="USD"
        )
        session.add(project)
        await session.commit()
        project_id = project.id
    async with database.sessionmaker() as session:
        with pytest.raises(SourceBoqNotFound):
            await _service(session).create_from_boq(
                org_id=org_id,
                project_id=project_id,
                boq_id=uuid4(),
                name="CC",
                actor_id=actor_id,
            )


async def test_get_missing_cost_control_raises(database: Database) -> None:
    org_id = uuid4()
    async with database.sessionmaker() as session:
        with pytest.raises(CostControlNotFound):
            await _service(session).get(org_id=org_id, cost_control_id=uuid4())


async def _baseline(database: Database, org_id: UUID, actor_id: UUID) -> UUID:
    project_id, boq_id = await _seed_priced_boq(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        cc = await _service(session).create_from_boq(
            org_id=org_id, project_id=project_id, boq_id=boq_id, name="CC", actor_id=actor_id
        )
        await session.commit()
        return cc.id


async def test_record_cost_entries_rolls_up_actuals_and_variance(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id = await _baseline(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        line = (await _service(session).list_lines(org_id=org_id, cost_control_id=cc_id))[0]
    # Book actuals against that line: labor 100, material 50, other 25 ('other' → unallocated).
    async with database.sessionmaker() as session:
        service = _service(session)
        for category, amount in (
            (CostCategory.labor, 100.0),
            (CostCategory.material, 50.0),
            (CostCategory.other, 25.0),
        ):
            await service.record_cost_entry(
                org_id=org_id,
                cost_control_id=cc_id,
                draft=CostEntryDraft(
                    cost_control_line_id=line.id,
                    category=category,
                    description="invoice",
                    amount=amount,
                ),
                actor_id=actor_id,
            )
        await session.commit()
    async with database.sessionmaker() as session:
        service = _service(session)
        report = await service.report(org_id=org_id, cost_control_id=cc_id)
        entries = await service.list_cost_entries(org_id=org_id, cost_control_id=cc_id)
    assert len(entries) == 3
    assert abs(report.actuals.labor - 100.0) < 1e-6
    assert abs(report.actuals.material - 50.0) < 1e-6
    assert abs(report.actuals.unallocated - 25.0) < 1e-6  # 'other' folds into unallocated
    assert abs(report.actual_total - 175.0) < 1e-6
    # budget 640; no variations so revised == budget; actuals < budget so forecast == budget.
    assert abs(report.remaining_total - (report.budget_total - 175.0)) < 1e-6
    assert abs(report.forecast_total - report.budget_total) < 1e-6
    assert abs(report.variance_total - 0.0) < 1e-6


async def test_actual_overrun_drives_negative_variance(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id = await _baseline(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        line = (await _service(session).list_lines(org_id=org_id, cost_control_id=cc_id))[0]
    async with database.sessionmaker() as session:
        await _service(session).record_cost_entry(
            org_id=org_id,
            cost_control_id=cc_id,
            draft=CostEntryDraft(
                cost_control_line_id=line.id,
                category=CostCategory.labor,
                description="big invoice",
                amount=1000.0,
            ),
            actor_id=actor_id,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        report = await _service(session).report(org_id=org_id, cost_control_id=cc_id)
    # actual 1000 > budget 640 → forecast = actual, variance = budget − forecast < 0.
    assert abs(report.forecast_total - 1000.0) < 1e-6
    assert report.variance_total < 0


async def test_record_cost_entry_on_foreign_line_raises(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id = await _baseline(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        with pytest.raises(CostControlLineNotFound):
            await _service(session).record_cost_entry(
                org_id=org_id,
                cost_control_id=cc_id,
                draft=CostEntryDraft(
                    cost_control_line_id=uuid4(),
                    category=CostCategory.labor,
                    description="x",
                    amount=10.0,
                ),
                actor_id=actor_id,
            )


async def _record_commitment(
    database: Database,
    org_id: UUID,
    actor_id: UUID,
    cc_id: UUID,
    line_id: UUID,
    *,
    status: CommitmentStatus,
    lines: list[tuple[CostCategory, float]],
) -> None:
    async with database.sessionmaker() as session:
        await _service(session).record_commitment(
            org_id=org_id,
            cost_control_id=cc_id,
            draft=CommitmentDraft(
                code="PO-1",
                vendor="Acme",
                status=status,
                committed_on=None,
                lines=[
                    CommitmentLineDraft(
                        cost_control_line_id=line_id, category=cat, description="po", amount=amt
                    )
                    for cat, amt in lines
                ],
            ),
            actor_id=actor_id,
        )
        await session.commit()


async def test_record_commitment_rolls_up_committed(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id = await _baseline(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        line = (await _service(session).list_lines(org_id=org_id, cost_control_id=cc_id))[0]
    await _record_commitment(
        database,
        org_id,
        actor_id,
        cc_id,
        line.id,
        status=CommitmentStatus.issued,
        lines=[(CostCategory.labor, 200.0), (CostCategory.equipment, 100.0)],
    )
    async with database.sessionmaker() as session:
        service = _service(session)
        report = await service.report(org_id=org_id, cost_control_id=cc_id)
        commitments = await service.list_commitments(org_id=org_id, cost_control_id=cc_id)
    assert len(commitments) == 1
    assert commitments[0].total == 300.0
    assert commitments[0].line_count == 2
    assert abs(report.committed.labor - 200.0) < 1e-6
    assert abs(report.committed.equipment - 100.0) < 1e-6
    assert abs(report.committed_total - 300.0) < 1e-6
    # committed 300 < budget 640 → forecast == budget, variance 0.
    assert abs(report.forecast_total - report.budget_total) < 1e-6


async def test_draft_commitment_not_counted(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id = await _baseline(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        line = (await _service(session).list_lines(org_id=org_id, cost_control_id=cc_id))[0]
    await _record_commitment(
        database,
        org_id,
        actor_id,
        cc_id,
        line.id,
        status=CommitmentStatus.draft,
        lines=[(CostCategory.labor, 5000.0)],
    )
    async with database.sessionmaker() as session:
        report = await _service(session).report(org_id=org_id, cost_control_id=cc_id)
    assert abs(report.committed_total - 0.0) < 1e-6  # a draft is not committed


async def test_committed_overrun_drives_forecast(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id = await _baseline(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        line = (await _service(session).list_lines(org_id=org_id, cost_control_id=cc_id))[0]
    await _record_commitment(
        database,
        org_id,
        actor_id,
        cc_id,
        line.id,
        status=CommitmentStatus.issued,
        lines=[(CostCategory.material, 5000.0)],
    )
    async with database.sessionmaker() as session:
        report = await _service(session).report(org_id=org_id, cost_control_id=cc_id)
    # committed 5000 > budget 640 → forecast = committed, variance < 0.
    assert abs(report.forecast_total - 5000.0) < 1e-6
    assert report.variance_total < 0


async def test_record_commitment_foreign_line_raises(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id = await _baseline(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        with pytest.raises(CostControlLineNotFound):
            await _service(session).record_commitment(
                org_id=org_id,
                cost_control_id=cc_id,
                draft=CommitmentDraft(
                    code="PO-X",
                    vendor="Acme",
                    status=CommitmentStatus.issued,
                    committed_on=None,
                    lines=[
                        CommitmentLineDraft(
                            cost_control_line_id=uuid4(),
                            category=CostCategory.labor,
                            description="x",
                            amount=10.0,
                        )
                    ],
                ),
                actor_id=actor_id,
            )


async def test_approved_variation_revises_budget(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id = await _baseline(database, org_id, actor_id)  # budget 640
    async with database.sessionmaker() as session:
        line = (await _service(session).list_lines(org_id=org_id, cost_control_id=cc_id))[0]
    # Approved VO: +300 labor on an existing line, +100 material as new scope (no line), -50 credit.
    async with database.sessionmaker() as session:
        await _service(session).record_variation(
            org_id=org_id,
            cost_control_id=cc_id,
            draft=VariationDraft(
                code="VO-1",
                description="extra works",
                status=VariationStatus.approved,
                approved_on=None,
                lines=[
                    VariationLineDraft(line.id, CostCategory.labor, "add", 300.0),
                    VariationLineDraft(None, CostCategory.material, "new scope", 100.0),
                    VariationLineDraft(line.id, CostCategory.equipment, "credit", -50.0),
                ],
            ),
            actor_id=actor_id,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        service = _service(session)
        report = await service.report(org_id=org_id, cost_control_id=cc_id)
        variations = await service.list_variations(org_id=org_id, cost_control_id=cc_id)
    assert len(variations) == 1
    assert abs(variations[0].total - 350.0) < 1e-6  # 300 + 100 − 50
    assert abs(report.variation_total - 350.0) < 1e-6
    assert abs(report.variations.labor - 300.0) < 1e-6
    assert abs(report.variations.material - 100.0) < 1e-6
    assert abs(report.variations.equipment - (-50.0)) < 1e-6
    assert abs(report.revised_budget_total - (report.budget_total + 350.0)) < 1e-6


async def test_draft_variation_not_counted(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id = await _baseline(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        line = (await _service(session).list_lines(org_id=org_id, cost_control_id=cc_id))[0]
    async with database.sessionmaker() as session:
        await _service(session).record_variation(
            org_id=org_id,
            cost_control_id=cc_id,
            draft=VariationDraft(
                code="VO-DRAFT",
                description="pending",
                status=VariationStatus.draft,
                approved_on=None,
                lines=[VariationLineDraft(line.id, CostCategory.labor, "x", 5000.0)],
            ),
            actor_id=actor_id,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        report = await _service(session).report(org_id=org_id, cost_control_id=cc_id)
    assert abs(report.variation_total - 0.0) < 1e-6  # only approved variations revise the budget
    assert abs(report.revised_budget_total - report.budget_total) < 1e-6


async def test_record_variation_foreign_line_raises(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id = await _baseline(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        with pytest.raises(CostControlLineNotFound):
            await _service(session).record_variation(
                org_id=org_id,
                cost_control_id=cc_id,
                draft=VariationDraft(
                    code="VO-X",
                    description="bad",
                    status=VariationStatus.approved,
                    approved_on=None,
                    lines=[VariationLineDraft(uuid4(), CostCategory.labor, "x", 10.0)],
                ),
                actor_id=actor_id,
            )
