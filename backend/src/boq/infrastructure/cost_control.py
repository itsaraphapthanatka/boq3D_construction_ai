"""Cost Control persistence: ORM models (cost_control, cost_control_line) and repository."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import Date, ForeignKey, Integer, Numeric, String, Uuid, func, select
from sqlalchemy import Enum as SAEnum
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from boq.application.cost_control import (
    CommitmentDraft,
    CostControlLineDraft,
    CostControlRepository,
    CostEntryDraft,
    VariationDraft,
)
from boq.domain.cost_control import (
    BudgetSplit,
    Commitment,
    CommitmentLine,
    CommitmentStatus,
    CostCategory,
    CostControl,
    CostControlLine,
    CostControlStatus,
    CostEntry,
    Variation,
    VariationLine,
    VariationStatus,
)
from boq.infrastructure.db.base import AuditMixin, Base, TimestampMixin, UuidPkMixin, enum_values
from boq.infrastructure.projects import ProjectModel

_NUM = Numeric(18, 4, asdecimal=False)


class CostControlModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "cost_control"

    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # No FK: a cost control is a snapshot, so deleting/editing the source BOQ must not touch it.
    boq_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[CostControlStatus] = mapped_column(
        SAEnum(CostControlStatus, name="cost_control_status", values_callable=enum_values),
        nullable=False,
        default=CostControlStatus.open,
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    line_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class CostControlLineModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "cost_control_line"

    cost_control_id: Mapped[UUID] = mapped_column(
        ForeignKey("cost_control.id", ondelete="CASCADE"), index=True, nullable=False
    )
    classification_code: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity: Mapped[float] = mapped_column(Numeric(18, 6, asdecimal=False), nullable=False)
    budget_labor: Mapped[float] = mapped_column(_NUM, nullable=False, default=0)
    budget_material: Mapped[float] = mapped_column(_NUM, nullable=False, default=0)
    budget_equipment: Mapped[float] = mapped_column(_NUM, nullable=False, default=0)
    budget_unallocated: Mapped[float] = mapped_column(_NUM, nullable=False, default=0)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class CostEntryModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "cost_entry"

    cost_control_id: Mapped[UUID] = mapped_column(
        ForeignKey("cost_control.id", ondelete="CASCADE"), index=True, nullable=False
    )
    cost_control_line_id: Mapped[UUID] = mapped_column(
        ForeignKey("cost_control_line.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category: Mapped[CostCategory] = mapped_column(
        SAEnum(CostCategory, name="cost_category", values_callable=enum_values), nullable=False
    )
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    amount: Mapped[float] = mapped_column(_NUM, nullable=False)
    occurred_on: Mapped[date | None] = mapped_column(Date, nullable=True)


class CommitmentModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "commitment"

    cost_control_id: Mapped[UUID] = mapped_column(
        ForeignKey("cost_control.id", ondelete="CASCADE"), index=True, nullable=False
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    vendor: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[CommitmentStatus] = mapped_column(
        SAEnum(CommitmentStatus, name="commitment_status", values_callable=enum_values),
        nullable=False,
        default=CommitmentStatus.issued,
    )
    committed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    line_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class CommitmentLineModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "commitment_line"

    commitment_id: Mapped[UUID] = mapped_column(
        ForeignKey("commitment.id", ondelete="CASCADE"), index=True, nullable=False
    )
    cost_control_line_id: Mapped[UUID] = mapped_column(
        ForeignKey("cost_control_line.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # Distinct enum type name from cost_entry's (same values) so each table owns its own DB type.
    category: Mapped[CostCategory] = mapped_column(
        SAEnum(CostCategory, name="commitment_category", values_callable=enum_values),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    amount: Mapped[float] = mapped_column(_NUM, nullable=False)


class VariationModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "variation"

    cost_control_id: Mapped[UUID] = mapped_column(
        ForeignKey("cost_control.id", ondelete="CASCADE"), index=True, nullable=False
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    status: Mapped[VariationStatus] = mapped_column(
        SAEnum(VariationStatus, name="variation_status", values_callable=enum_values),
        nullable=False,
        default=VariationStatus.approved,
    )
    approved_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    line_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class VariationLineModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "variation_line"

    variation_id: Mapped[UUID] = mapped_column(
        ForeignKey("variation.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # Nullable: a null line is new scope not tied to an existing budget line.
    cost_control_line_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("cost_control_line.id", ondelete="CASCADE"), index=True, nullable=True
    )
    category: Mapped[CostCategory] = mapped_column(
        SAEnum(CostCategory, name="variation_category", values_callable=enum_values),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    amount: Mapped[float] = mapped_column(_NUM, nullable=False)  # may be negative (a credit)


def _to_cost_control(model: CostControlModel) -> CostControl:
    return CostControl(
        id=model.id,
        project_id=model.project_id,
        boq_id=model.boq_id,
        name=model.name,
        status=model.status,
        currency=model.currency,
        line_count=model.line_count,
        row_version=model.row_version,
    )


def _to_line(model: CostControlLineModel) -> CostControlLine:
    return CostControlLine(
        id=model.id,
        cost_control_id=model.cost_control_id,
        classification_code=model.classification_code,
        description=model.description,
        unit=model.unit,
        quantity=float(model.quantity),
        budget=BudgetSplit(
            labor=float(model.budget_labor),
            material=float(model.budget_material),
            equipment=float(model.budget_equipment),
            unallocated=float(model.budget_unallocated),
        ),
        sort_order=model.sort_order,
    )


def _to_entry(model: CostEntryModel) -> CostEntry:
    return CostEntry(
        id=model.id,
        cost_control_id=model.cost_control_id,
        cost_control_line_id=model.cost_control_line_id,
        category=model.category,
        description=model.description,
        amount=float(model.amount),
        occurred_on=model.occurred_on,
    )


def _to_commitment(model: CommitmentModel, *, total: float) -> Commitment:
    return Commitment(
        id=model.id,
        cost_control_id=model.cost_control_id,
        code=model.code,
        vendor=model.vendor,
        status=model.status,
        committed_on=model.committed_on,
        line_count=model.line_count,
        total=total,
        row_version=model.row_version,
    )


def _to_commitment_line(model: CommitmentLineModel) -> CommitmentLine:
    return CommitmentLine(
        id=model.id,
        commitment_id=model.commitment_id,
        cost_control_line_id=model.cost_control_line_id,
        category=model.category,
        description=model.description,
        amount=float(model.amount),
    )


def _to_variation(model: VariationModel, *, total: float) -> Variation:
    return Variation(
        id=model.id,
        cost_control_id=model.cost_control_id,
        code=model.code,
        description=model.description,
        status=model.status,
        approved_on=model.approved_on,
        line_count=model.line_count,
        total=total,
        row_version=model.row_version,
    )


def _to_variation_line(model: VariationLineModel) -> VariationLine:
    return VariationLine(
        id=model.id,
        variation_id=model.variation_id,
        cost_control_line_id=model.cost_control_line_id,
        category=model.category,
        description=model.description,
        amount=float(model.amount),
    )


class SqlAlchemyCostControlRepository(CostControlRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        project_id: UUID,
        boq_id: UUID,
        name: str,
        currency: str,
        lines: list[CostControlLineDraft],
        actor_id: UUID,
    ) -> CostControl:
        cost_control = CostControlModel(
            project_id=project_id,
            boq_id=boq_id,
            name=name,
            status=CostControlStatus.open,
            currency=currency,
            line_count=len(lines),
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(cost_control)
        await self._session.flush()
        for draft in lines:
            self._session.add(
                CostControlLineModel(
                    cost_control_id=cost_control.id,
                    classification_code=draft.classification_code,
                    description=draft.description,
                    unit=draft.unit,
                    quantity=draft.quantity,
                    budget_labor=draft.budget.labor,
                    budget_material=draft.budget.material,
                    budget_equipment=draft.budget.equipment,
                    budget_unallocated=draft.budget.unallocated,
                    sort_order=draft.sort_order,
                )
            )
        await self._session.flush()
        return _to_cost_control(cost_control)

    async def get_for_org(self, *, org_id: UUID, cost_control_id: UUID) -> CostControl | None:
        result = await self._session.execute(
            select(CostControlModel)
            .join(ProjectModel, ProjectModel.id == CostControlModel.project_id)
            .where(CostControlModel.id == cost_control_id, ProjectModel.org_id == org_id)
        )
        model = result.scalar_one_or_none()
        return _to_cost_control(model) if model else None

    async def list_for_project(self, *, org_id: UUID, project_id: UUID) -> list[CostControl]:
        result = await self._session.execute(
            select(CostControlModel)
            .join(ProjectModel, ProjectModel.id == CostControlModel.project_id)
            .where(CostControlModel.project_id == project_id, ProjectModel.org_id == org_id)
            .order_by(CostControlModel.created_at.desc())
        )
        return [_to_cost_control(m) for m in result.scalars().all()]

    async def list_lines(self, cost_control_id: UUID) -> list[CostControlLine]:
        result = await self._session.execute(
            select(CostControlLineModel)
            .where(CostControlLineModel.cost_control_id == cost_control_id)
            .order_by(CostControlLineModel.sort_order)
        )
        return [_to_line(m) for m in result.scalars().all()]

    async def get_line(self, line_id: UUID) -> CostControlLine | None:
        model = await self._session.get(CostControlLineModel, line_id)
        return _to_line(model) if model else None

    async def add_cost_entry(self, *, cost_control_id: UUID, draft: CostEntryDraft) -> CostEntry:
        entry = CostEntryModel(
            cost_control_id=cost_control_id,
            cost_control_line_id=draft.cost_control_line_id,
            category=draft.category,
            description=draft.description,
            amount=draft.amount,
            occurred_on=draft.occurred_on,
        )
        self._session.add(entry)
        await self._session.flush()
        return _to_entry(entry)

    async def list_cost_entries(self, cost_control_id: UUID) -> list[CostEntry]:
        result = await self._session.execute(
            select(CostEntryModel)
            .where(CostEntryModel.cost_control_id == cost_control_id)
            .order_by(CostEntryModel.created_at)
        )
        return [_to_entry(m) for m in result.scalars().all()]

    async def add_commitment(self, *, cost_control_id: UUID, draft: CommitmentDraft) -> Commitment:
        commitment = CommitmentModel(
            cost_control_id=cost_control_id,
            code=draft.code,
            vendor=draft.vendor,
            status=draft.status,
            committed_on=draft.committed_on,
            line_count=len(draft.lines),
        )
        self._session.add(commitment)
        await self._session.flush()
        total = 0.0
        for line in draft.lines:
            self._session.add(
                CommitmentLineModel(
                    commitment_id=commitment.id,
                    cost_control_line_id=line.cost_control_line_id,
                    category=line.category,
                    description=line.description,
                    amount=line.amount,
                )
            )
            total += line.amount
        await self._session.flush()
        return _to_commitment(commitment, total=total)

    async def list_commitments(self, cost_control_id: UUID) -> list[Commitment]:
        result = await self._session.execute(
            select(CommitmentModel)
            .where(CommitmentModel.cost_control_id == cost_control_id)
            .order_by(CommitmentModel.created_at.desc())
        )
        commitments = list(result.scalars().all())
        if not commitments:
            return []
        totals_result = await self._session.execute(
            select(
                CommitmentLineModel.commitment_id,
                func.coalesce(func.sum(CommitmentLineModel.amount), 0),
            )
            .where(CommitmentLineModel.commitment_id.in_([c.id for c in commitments]))
            .group_by(CommitmentLineModel.commitment_id)
        )
        totals = {cid: float(total) for cid, total in totals_result.all()}
        return [_to_commitment(c, total=totals.get(c.id, 0.0)) for c in commitments]

    async def list_commitments_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[Commitment]:
        result = await self._session.execute(
            select(CommitmentModel)
            .join(CostControlModel, CostControlModel.id == CommitmentModel.cost_control_id)
            .join(ProjectModel, ProjectModel.id == CostControlModel.project_id)
            .where(CostControlModel.project_id == project_id, ProjectModel.org_id == org_id)
            .order_by(CommitmentModel.created_at.desc())
        )
        commitments = list(result.scalars().all())
        if not commitments:
            return []
        totals_result = await self._session.execute(
            select(
                CommitmentLineModel.commitment_id,
                func.coalesce(func.sum(CommitmentLineModel.amount), 0),
            )
            .where(CommitmentLineModel.commitment_id.in_([c.id for c in commitments]))
            .group_by(CommitmentLineModel.commitment_id)
        )
        totals = {cid: float(total) for cid, total in totals_result.all()}
        return [_to_commitment(c, total=totals.get(c.id, 0.0)) for c in commitments]

    async def get_commitment_for_org(
        self, *, org_id: UUID, commitment_id: UUID
    ) -> Commitment | None:
        result = await self._session.execute(
            select(CommitmentModel)
            .join(CostControlModel, CostControlModel.id == CommitmentModel.cost_control_id)
            .join(ProjectModel, ProjectModel.id == CostControlModel.project_id)
            .where(CommitmentModel.id == commitment_id, ProjectModel.org_id == org_id)
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        totals = await self._session.execute(
            select(func.coalesce(func.sum(CommitmentLineModel.amount), 0)).where(
                CommitmentLineModel.commitment_id == commitment_id
            )
        )
        return _to_commitment(model, total=float(totals.scalar_one()))

    async def list_lines_for_commitment(self, commitment_id: UUID) -> list[CommitmentLine]:
        result = await self._session.execute(
            select(CommitmentLineModel).where(CommitmentLineModel.commitment_id == commitment_id)
        )
        return [_to_commitment_line(m) for m in result.scalars().all()]

    async def list_commitment_lines(self, cost_control_id: UUID) -> list[CommitmentLine]:
        result = await self._session.execute(
            select(CommitmentLineModel)
            .join(CommitmentModel, CommitmentModel.id == CommitmentLineModel.commitment_id)
            .where(CommitmentModel.cost_control_id == cost_control_id)
        )
        return [_to_commitment_line(m) for m in result.scalars().all()]

    async def add_variation(self, *, cost_control_id: UUID, draft: VariationDraft) -> Variation:
        variation = VariationModel(
            cost_control_id=cost_control_id,
            code=draft.code,
            description=draft.description,
            status=draft.status,
            approved_on=draft.approved_on,
            line_count=len(draft.lines),
        )
        self._session.add(variation)
        await self._session.flush()
        total = 0.0
        for line in draft.lines:
            self._session.add(
                VariationLineModel(
                    variation_id=variation.id,
                    cost_control_line_id=line.cost_control_line_id,
                    category=line.category,
                    description=line.description,
                    amount=line.amount,
                )
            )
            total += line.amount
        await self._session.flush()
        return _to_variation(variation, total=total)

    async def list_variations(self, cost_control_id: UUID) -> list[Variation]:
        result = await self._session.execute(
            select(VariationModel)
            .where(VariationModel.cost_control_id == cost_control_id)
            .order_by(VariationModel.created_at.desc())
        )
        variations = list(result.scalars().all())
        if not variations:
            return []
        totals_result = await self._session.execute(
            select(
                VariationLineModel.variation_id,
                func.coalesce(func.sum(VariationLineModel.amount), 0),
            )
            .where(VariationLineModel.variation_id.in_([v.id for v in variations]))
            .group_by(VariationLineModel.variation_id)
        )
        totals = {vid: float(total) for vid, total in totals_result.all()}
        return [_to_variation(v, total=totals.get(v.id, 0.0)) for v in variations]

    async def list_variation_lines(self, cost_control_id: UUID) -> list[VariationLine]:
        result = await self._session.execute(
            select(VariationLineModel)
            .join(VariationModel, VariationModel.id == VariationLineModel.variation_id)
            .where(VariationModel.cost_control_id == cost_control_id)
        )
        return [_to_variation_line(m) for m in result.scalars().all()]
