from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.cost_control import (
    CommitmentDraft,
    CommitmentLineDraft,
    CostControlLineDraft,
)
from boq.application.procurement import ProgressClaimDraft, ProgressClaimService
from boq.domain.cost_control import BudgetSplit, CommitmentStatus, CostCategory
from boq.domain.procurement import InvalidProgress
from boq.infrastructure.boq import SqlAlchemyAuditLogRepository
from boq.infrastructure.cost_control import SqlAlchemyCostControlRepository
from boq.infrastructure.db.session import Database
from boq.infrastructure.procurement import SqlAlchemyProgressClaimRepository
from boq.infrastructure.projects import ProjectModel


def _claim_service(session: AsyncSession) -> ProgressClaimService:
    return ProgressClaimService(
        claims=SqlAlchemyProgressClaimRepository(session),
        cost_controls=SqlAlchemyCostControlRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


async def _commitment(database: Database, org_id: UUID, actor_id: UUID) -> tuple[UUID, UUID]:
    """A cost control + budget line + issued subcontract commitment (PO) of total 1000."""
    async with database.sessionmaker() as session:
        project = ProjectModel(
            id=uuid4(), org_id=org_id, code="P1", name="P", description=None, currency="USD"
        )
        session.add(project)
        await session.commit()
        project_id = project.id
    async with database.sessionmaker() as session:
        cc = await SqlAlchemyCostControlRepository(session).create(
            project_id=project_id,
            boq_id=uuid4(),
            name="CC",
            currency="USD",
            lines=[
                CostControlLineDraft(
                    classification_code="B10",
                    description="d",
                    unit="m3",
                    quantity=10.0,
                    budget=BudgetSplit(labor=1000.0),
                )
            ],
            actor_id=actor_id,
        )
        await session.commit()
        cc_id = cc.id
    async with database.sessionmaker() as session:
        line = (await SqlAlchemyCostControlRepository(session).list_lines(cc_id))[0]
    async with database.sessionmaker() as session:
        commitment = await SqlAlchemyCostControlRepository(session).add_commitment(
            cost_control_id=cc_id,
            draft=CommitmentDraft(
                code="SUB-1",
                vendor="Subcontractor",
                status=CommitmentStatus.issued,
                committed_on=None,
                lines=[
                    CommitmentLineDraft(
                        cost_control_line_id=line.id,
                        category=CostCategory.labor,
                        description="x",
                        amount=1000.0,
                    )
                ],
            ),
        )
        await session.commit()
        return cc_id, commitment.id


async def test_progress_claim_cumulative_and_cost_posting(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id, commitment_id = await _commitment(database, org_id, actor_id)
    # Claim 1: 40% of a 1000 contract → gross 400; retention 5% → 20; net 380.
    async with database.sessionmaker() as session:
        c1 = await _claim_service(session).record_claim(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=ProgressClaimDraft(period="งวด 1", cumulative_pct=40.0, retention_rate=5.0),
            actor_id=actor_id,
        )
        await session.commit()
        c1_id = c1.id
    assert c1.gross_amount == 400.0
    assert c1.retention_amount == 20.0
    assert c1.net_amount == 380.0
    async with database.sessionmaker() as session:
        await _claim_service(session).approve_claim(
            org_id=org_id, claim_id=c1_id, actor_id=actor_id
        )
        await session.commit()
    # Claim 2: cumulative 100% → this period gross = 1000 × (100 − 40)/100 = 600.
    async with database.sessionmaker() as session:
        c2 = await _claim_service(session).record_claim(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=ProgressClaimDraft(period="งวด 2", cumulative_pct=100.0),
            actor_id=actor_id,
        )
        await session.commit()
        c2_id = c2.id
    assert c2.gross_amount == 600.0
    async with database.sessionmaker() as session:
        await _claim_service(session).approve_claim(
            org_id=org_id, claim_id=c2_id, actor_id=actor_id
        )
        await session.commit()
    # Approved claims posted 400 + 600 = 1000 of actual cost.
    async with database.sessionmaker() as session:
        entries = await SqlAlchemyCostControlRepository(session).list_cost_entries(cc_id)
    assert abs(sum(e.amount for e in entries) - 1000.0) < 1e-6


async def test_progress_claim_invalid_percent(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    _, commitment_id = await _commitment(database, org_id, actor_id)
    # Over 100% is refused.
    async with database.sessionmaker() as session:
        with pytest.raises(InvalidProgress):
            await _claim_service(session).record_claim(
                org_id=org_id,
                commitment_id=commitment_id,
                draft=ProgressClaimDraft(period="x", cumulative_pct=150.0),
                actor_id=actor_id,
            )
    async with database.sessionmaker() as session:
        c = await _claim_service(session).record_claim(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=ProgressClaimDraft(period="1", cumulative_pct=40.0),
            actor_id=actor_id,
        )
        await session.commit()
        cid = c.id
    async with database.sessionmaker() as session:
        await _claim_service(session).approve_claim(org_id=org_id, claim_id=cid, actor_id=actor_id)
        await session.commit()
    # A later claim must exceed the last approved cumulative (40%) — 30% is refused.
    async with database.sessionmaker() as session:
        with pytest.raises(InvalidProgress):
            await _claim_service(session).record_claim(
                org_id=org_id,
                commitment_id=commitment_id,
                draft=ProgressClaimDraft(period="2", cumulative_pct=30.0),
                actor_id=actor_id,
            )
