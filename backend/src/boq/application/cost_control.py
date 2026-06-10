"""Cost Control use cases: baseline a budget from a BOQ; read the cost report; ports."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from boq.application.boq import AuditLogRepository, BoqItemRepository, BoqRepository
from boq.application.projects import ProjectRepository
from boq.domain.cost_control import (
    BudgetSplit,
    Commitment,
    CommitmentLine,
    CommitmentStatus,
    CostCategory,
    CostControl,
    CostControlLine,
    CostControlLineNotFound,
    CostControlNotFound,
    CostEntry,
    CostReport,
    SourceBoqNotFound,
    Variation,
    VariationLine,
    VariationStatus,
    actuals_split,
    budget_from_line,
    committed_split,
    compute_report,
    variations_split,
)
from boq.domain.projects import ProjectNotFound


@dataclass(slots=True)
class CostControlLineDraft:
    classification_code: str
    description: str
    unit: str
    quantity: float
    budget: BudgetSplit
    sort_order: int = 0


@dataclass(slots=True)
class CostEntryDraft:
    cost_control_line_id: UUID
    category: CostCategory
    description: str
    amount: float
    occurred_on: date | None = None


@dataclass(slots=True)
class CommitmentLineDraft:
    cost_control_line_id: UUID
    category: CostCategory
    description: str
    amount: float


@dataclass(slots=True)
class CommitmentDraft:
    code: str
    vendor: str
    status: CommitmentStatus
    committed_on: date | None
    lines: list[CommitmentLineDraft]


@dataclass(slots=True)
class VariationLineDraft:
    cost_control_line_id: UUID | None
    category: CostCategory
    description: str
    amount: float


@dataclass(slots=True)
class VariationDraft:
    code: str
    description: str
    status: VariationStatus
    approved_on: date | None
    lines: list[VariationLineDraft]


class CostControlRepository(ABC):
    @abstractmethod
    async def create(
        self,
        *,
        project_id: UUID,
        boq_id: UUID,
        name: str,
        currency: str,
        lines: list[CostControlLineDraft],
        actor_id: UUID,
    ) -> CostControl: ...

    @abstractmethod
    async def get_for_org(self, *, org_id: UUID, cost_control_id: UUID) -> CostControl | None: ...

    @abstractmethod
    async def list_for_project(self, *, org_id: UUID, project_id: UUID) -> list[CostControl]: ...

    @abstractmethod
    async def list_lines(self, cost_control_id: UUID) -> list[CostControlLine]: ...

    @abstractmethod
    async def get_line(self, line_id: UUID) -> CostControlLine | None: ...

    @abstractmethod
    async def add_cost_entry(
        self, *, cost_control_id: UUID, draft: CostEntryDraft
    ) -> CostEntry: ...

    @abstractmethod
    async def list_cost_entries(self, cost_control_id: UUID) -> list[CostEntry]: ...

    @abstractmethod
    async def add_commitment(
        self, *, cost_control_id: UUID, draft: CommitmentDraft
    ) -> Commitment: ...

    @abstractmethod
    async def list_commitments(self, cost_control_id: UUID) -> list[Commitment]: ...

    @abstractmethod
    async def list_commitments_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[Commitment]: ...

    @abstractmethod
    async def get_commitment_for_org(
        self, *, org_id: UUID, commitment_id: UUID
    ) -> Commitment | None: ...

    @abstractmethod
    async def list_lines_for_commitment(self, commitment_id: UUID) -> list[CommitmentLine]: ...

    @abstractmethod
    async def list_commitment_lines(self, cost_control_id: UUID) -> list[CommitmentLine]: ...

    @abstractmethod
    async def add_variation(self, *, cost_control_id: UUID, draft: VariationDraft) -> Variation: ...

    @abstractmethod
    async def list_variations(self, cost_control_id: UUID) -> list[Variation]: ...

    @abstractmethod
    async def list_variation_lines(self, cost_control_id: UUID) -> list[VariationLine]: ...


class CostControlService:
    def __init__(
        self,
        *,
        cost_controls: CostControlRepository,
        boqs: BoqRepository,
        items: BoqItemRepository,
        projects: ProjectRepository,
        audit: AuditLogRepository,
    ) -> None:
        self._cost_controls = cost_controls
        self._boqs = boqs
        self._items = items
        self._projects = projects
        self._audit = audit

    async def create_from_boq(
        self, *, org_id: UUID, project_id: UUID, boq_id: UUID, name: str, actor_id: UUID
    ) -> CostControl:
        if await self._projects.get(org_id=org_id, project_id=project_id) is None:
            raise ProjectNotFound
        boq = await self._boqs.get_for_org(org_id=org_id, boq_id=boq_id)
        if boq is None or boq.project_id != project_id:
            raise SourceBoqNotFound
        # Snapshot one budget line per BOQ item: total amount + the L/M/E component amounts
        # (quantity × per-unit component rate). A flat-priced item's amount lands in unallocated.
        line_drafts = [
            CostControlLineDraft(
                classification_code=item.classification_code,
                description=item.description,
                unit=item.unit,
                quantity=item.quantity,
                budget=budget_from_line(
                    amount=item.amount,
                    labor_amount=(
                        None if item.labor_rate is None else item.quantity * item.labor_rate
                    ),
                    material_amount=(
                        None if item.material_rate is None else item.quantity * item.material_rate
                    ),
                    equipment_amount=(
                        None if item.equipment_rate is None else item.quantity * item.equipment_rate
                    ),
                ),
                sort_order=order,
            )
            for order, item in enumerate(await self._items.list_all_for_boq(boq_id))
        ]
        cost_control = await self._cost_controls.create(
            project_id=project_id,
            boq_id=boq_id,
            name=name,
            currency=boq.currency,
            lines=line_drafts,
            actor_id=actor_id,
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="cost_control.create_from_boq",
            entity_type="cost_control",
            entity_id=cost_control.id,
            before={},
            after={"boq_id": str(boq_id), "name": name, "line_count": cost_control.line_count},
        )
        return cost_control

    async def get(self, *, org_id: UUID, cost_control_id: UUID) -> CostControl:
        cost_control = await self._cost_controls.get_for_org(
            org_id=org_id, cost_control_id=cost_control_id
        )
        if cost_control is None:
            raise CostControlNotFound
        return cost_control

    async def list_for_project(self, *, org_id: UUID, project_id: UUID) -> list[CostControl]:
        return await self._cost_controls.list_for_project(org_id=org_id, project_id=project_id)

    async def list_lines(self, *, org_id: UUID, cost_control_id: UUID) -> list[CostControlLine]:
        await self.get(org_id=org_id, cost_control_id=cost_control_id)
        return await self._cost_controls.list_lines(cost_control_id)

    async def report(self, *, org_id: UUID, cost_control_id: UUID) -> CostReport:
        cost_control = await self.get(org_id=org_id, cost_control_id=cost_control_id)
        lines = await self._cost_controls.list_lines(cost_control_id)
        entries = await self._cost_controls.list_cost_entries(cost_control_id)
        commitments = await self._cost_controls.list_commitments(cost_control_id)
        commitment_lines = await self._cost_controls.list_commitment_lines(cost_control_id)
        variations = await self._cost_controls.list_variations(cost_control_id)
        variation_lines = await self._cost_controls.list_variation_lines(cost_control_id)
        return compute_report(
            currency=cost_control.currency,
            lines=lines,
            actuals=actuals_split(entries),
            committed=committed_split(commitments, commitment_lines),
            variations=variations_split(variations, variation_lines),
        )

    async def record_cost_entry(
        self, *, org_id: UUID, cost_control_id: UUID, draft: CostEntryDraft, actor_id: UUID
    ) -> CostEntry:
        await self.get(org_id=org_id, cost_control_id=cost_control_id)
        line = await self._cost_controls.get_line(draft.cost_control_line_id)
        if line is None or line.cost_control_id != cost_control_id:
            raise CostControlLineNotFound
        entry = await self._cost_controls.add_cost_entry(
            cost_control_id=cost_control_id, draft=draft
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="cost_control.record_cost_entry",
            entity_type="cost_entry",
            entity_id=entry.id,
            before={},
            after={
                "cost_control_id": str(cost_control_id),
                "line_id": str(draft.cost_control_line_id),
                "category": draft.category.value,
                "amount": draft.amount,
            },
        )
        return entry

    async def list_cost_entries(
        self, *, org_id: UUID, cost_control_id: UUID
    ) -> list[CostEntry]:
        await self.get(org_id=org_id, cost_control_id=cost_control_id)
        return await self._cost_controls.list_cost_entries(cost_control_id)

    async def record_commitment(
        self, *, org_id: UUID, cost_control_id: UUID, draft: CommitmentDraft, actor_id: UUID
    ) -> Commitment:
        await self.get(org_id=org_id, cost_control_id=cost_control_id)
        valid = {line.id for line in await self._cost_controls.list_lines(cost_control_id)}
        for line in draft.lines:
            if line.cost_control_line_id not in valid:
                raise CostControlLineNotFound
        commitment = await self._cost_controls.add_commitment(
            cost_control_id=cost_control_id, draft=draft
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="cost_control.record_commitment",
            entity_type="commitment",
            entity_id=commitment.id,
            before={},
            after={
                "cost_control_id": str(cost_control_id),
                "code": draft.code,
                "vendor": draft.vendor,
                "status": draft.status.value,
                "total": commitment.total,
            },
        )
        return commitment

    async def list_commitments(
        self, *, org_id: UUID, cost_control_id: UUID
    ) -> list[Commitment]:
        await self.get(org_id=org_id, cost_control_id=cost_control_id)
        return await self._cost_controls.list_commitments(cost_control_id)

    async def list_commitments_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[Commitment]:
        """All POs across the project's cost controls (the project-wide procurement worklist).

        Org-scoped by the repository join; returns an empty list if the project isn't this org's.
        """
        return await self._cost_controls.list_commitments_for_project(
            org_id=org_id, project_id=project_id
        )

    async def record_variation(
        self, *, org_id: UUID, cost_control_id: UUID, draft: VariationDraft, actor_id: UUID
    ) -> Variation:
        await self.get(org_id=org_id, cost_control_id=cost_control_id)
        valid = {line.id for line in await self._cost_controls.list_lines(cost_control_id)}
        for line in draft.lines:
            # A null line id is new scope; a non-null id must belong to this cost control.
            if line.cost_control_line_id is not None and line.cost_control_line_id not in valid:
                raise CostControlLineNotFound
        variation = await self._cost_controls.add_variation(
            cost_control_id=cost_control_id, draft=draft
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="cost_control.record_variation",
            entity_type="variation",
            entity_id=variation.id,
            before={},
            after={
                "cost_control_id": str(cost_control_id),
                "code": draft.code,
                "status": draft.status.value,
                "total": variation.total,
            },
        )
        return variation

    async def list_variations(
        self, *, org_id: UUID, cost_control_id: UUID
    ) -> list[Variation]:
        await self.get(org_id=org_id, cost_control_id=cost_control_id)
        return await self._cost_controls.list_variations(cost_control_id)
