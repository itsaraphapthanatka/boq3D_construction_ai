"""Cost Control bounded context — budget baselined from a BOQ, then (in later increments)
commitments, actuals, and variations tracked against it, producing a cost report.

A cost control is a point-in-time **snapshot** of a BOQ's priced scope: each line copies the BOQ
item's budget amount and its labor/material/equipment split (see [[ADR-017]], [[ADR-018]]). It does
not live-link the BOQ, so deleting or editing the source BOQ never moves a struck budget.
"""

from __future__ import annotations

import enum
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from uuid import UUID


class CostControlStatus(enum.StrEnum):
    open = "open"
    closed = "closed"


class CostCategory(enum.StrEnum):
    """The cost type an actual entry (or, later, a commitment) is booked against. ``other`` folds
    into the report's ``unallocated`` bucket, mirroring a flat-priced budget line."""

    labor = "labor"
    material = "material"
    equipment = "equipment"
    other = "other"


class CommitmentStatus(enum.StrEnum):
    """A purchase order / subcontract lifecycle. Only ``issued``/``closed`` count as committed
    cost; a ``draft`` is being prepared and is not yet committed."""

    draft = "draft"
    issued = "issued"
    closed = "closed"


class VariationStatus(enum.StrEnum):
    """A change-order lifecycle. Only ``approved`` variations adjust the revised budget."""

    draft = "draft"
    approved = "approved"
    rejected = "rejected"


@dataclass(slots=True)
class BudgetSplit:
    """A money amount split by built-up category; the four parts sum to ``total``.

    ``unallocated`` holds the portion of a flat-priced line that has no L/M/E breakdown
    (mirrors ``BoqTotals.unallocated_total``).
    """

    labor: float = 0.0
    material: float = 0.0
    equipment: float = 0.0
    unallocated: float = 0.0

    @property
    def total(self) -> float:
        return self.labor + self.material + self.equipment + self.unallocated

    def __add__(self, other: BudgetSplit) -> BudgetSplit:
        return BudgetSplit(
            labor=self.labor + other.labor,
            material=self.material + other.material,
            equipment=self.equipment + other.equipment,
            unallocated=self.unallocated + other.unallocated,
        )


def budget_from_line(
    *,
    amount: float | None,
    labor_amount: float | None,
    material_amount: float | None,
    equipment_amount: float | None,
) -> BudgetSplit:
    """Build a budget split from a BOQ item's total amount and its component amounts. The
    remainder (a flat-priced line, or rounding) lands in ``unallocated``. An unpriced item
    (``amount is None``) yields an all-zero split."""
    labor = labor_amount or 0.0
    material = material_amount or 0.0
    equipment = equipment_amount or 0.0
    total = amount or 0.0
    return BudgetSplit(
        labor=labor,
        material=material,
        equipment=equipment,
        unallocated=total - labor - material - equipment,
    )


@dataclass(slots=True)
class CostControlLine:
    id: UUID
    cost_control_id: UUID
    classification_code: str
    description: str
    unit: str
    quantity: float
    budget: BudgetSplit
    sort_order: int = 0


@dataclass(slots=True)
class CostEntry:
    """An actual cost incurred (invoice / progress claim) booked against a budget line."""

    id: UUID
    cost_control_id: UUID
    cost_control_line_id: UUID
    category: CostCategory
    description: str
    amount: float
    occurred_on: date | None = None


@dataclass(slots=True)
class CommitmentLine:
    id: UUID
    commitment_id: UUID
    cost_control_line_id: UUID
    category: CostCategory
    description: str
    amount: float


@dataclass(slots=True)
class Commitment:
    """A purchase order / subcontract — committed (not necessarily yet spent) cost."""

    id: UUID
    cost_control_id: UUID
    code: str
    vendor: str
    status: CommitmentStatus
    committed_on: date | None = None
    line_count: int = 0
    total: float = 0.0
    row_version: int = 1


@dataclass(slots=True)
class VariationLine:
    id: UUID
    variation_id: UUID
    cost_control_line_id: UUID | None  # None = new scope, not tied to an existing budget line
    category: CostCategory
    description: str
    amount: float  # may be negative (a credit / omission)


@dataclass(slots=True)
class Variation:
    """A change order that, once approved, revises the budget (positive or negative)."""

    id: UUID
    cost_control_id: UUID
    code: str
    description: str
    status: VariationStatus
    approved_on: date | None = None
    line_count: int = 0
    total: float = 0.0
    row_version: int = 1


def _bucket_sum(items: Iterable[tuple[CostCategory, float]]) -> BudgetSplit:
    """Sum (category, amount) pairs into a split; ``other`` folds into ``unallocated``."""
    split = BudgetSplit()
    for category, amount in items:
        if category is CostCategory.labor:
            split.labor += amount
        elif category is CostCategory.material:
            split.material += amount
        elif category is CostCategory.equipment:
            split.equipment += amount
        else:
            split.unallocated += amount
    return split


def actuals_split(entries: Iterable[CostEntry]) -> BudgetSplit:
    """Sum cost entries into a category split (``other`` → ``unallocated``)."""
    return _bucket_sum((entry.category, entry.amount) for entry in entries)


def committed_split(
    commitments: Iterable[Commitment], lines: Iterable[CommitmentLine]
) -> BudgetSplit:
    """Sum commitment lines into a category split, counting only *issued*/*closed* commitments
    (a draft is not yet committed)."""
    counted = {
        c.id
        for c in commitments
        if c.status in (CommitmentStatus.issued, CommitmentStatus.closed)
    }
    return _bucket_sum(
        (line.category, line.amount) for line in lines if line.commitment_id in counted
    )


def variations_split(
    variations: Iterable[Variation], lines: Iterable[VariationLine]
) -> BudgetSplit:
    """Sum variation lines into a category split, counting only *approved* variations. Amounts
    may be negative (credits / omissions)."""
    counted = {v.id for v in variations if v.status is VariationStatus.approved}
    return _bucket_sum(
        (line.category, line.amount) for line in lines if line.variation_id in counted
    )


@dataclass(slots=True)
class CostControl:
    id: UUID
    project_id: UUID
    boq_id: UUID
    name: str
    status: CostControlStatus
    currency: str
    line_count: int = 0
    row_version: int = 1


@dataclass(slots=True)
class CostReport:
    """Rolled-up cost position (currency-tagged). For Milestone 3.2 only ``budget`` is populated;
    ``variation_total`` / ``committed_total`` / ``actual_total`` arrive in M3.3–M3.5. Derived
    figures follow [[ADR-018]]:

    * ``revised_budget`` = budget + approved variations
    * ``remaining``      = revised budget − actual
    * ``forecast (EAC)`` = max(revised budget, committed, actual)
    * ``variance``       = revised budget − forecast  (negative ⇒ projected overrun)
    """

    currency: str
    budget: BudgetSplit
    actuals: BudgetSplit = field(default_factory=BudgetSplit)
    committed: BudgetSplit = field(default_factory=BudgetSplit)
    variations: BudgetSplit = field(default_factory=BudgetSplit)

    @property
    def budget_total(self) -> float:
        return self.budget.total

    @property
    def actual_total(self) -> float:
        return self.actuals.total

    @property
    def committed_total(self) -> float:
        return self.committed.total

    @property
    def variation_total(self) -> float:
        return self.variations.total

    @property
    def revised_budget_total(self) -> float:
        return self.budget.total + self.variation_total

    @property
    def remaining_total(self) -> float:
        return self.revised_budget_total - self.actual_total

    @property
    def forecast_total(self) -> float:
        return max(self.revised_budget_total, self.committed_total, self.actual_total)

    @property
    def variance_total(self) -> float:
        return self.revised_budget_total - self.forecast_total


def compute_report(
    *,
    currency: str,
    lines: Iterable[CostControlLine],
    actuals: BudgetSplit | None = None,
    committed: BudgetSplit | None = None,
    variations: BudgetSplit | None = None,
) -> CostReport:
    """Roll line budgets up into a report. ``actuals`` (M3.3), ``committed`` (M3.4) and
    ``variations`` (M3.5) are category splits supplied by the caller."""
    budget = BudgetSplit()
    for line in lines:
        budget = budget + line.budget
    return CostReport(
        currency=currency,
        budget=budget,
        actuals=actuals or BudgetSplit(),
        committed=committed or BudgetSplit(),
        variations=variations or BudgetSplit(),
    )


class CostControlError(Exception):
    pass


class CostControlNotFound(CostControlError):
    pass


class SourceBoqNotFound(CostControlError):
    """The BOQ to baseline from does not exist (or is in another project/org)."""


class CostControlLineNotFound(CostControlError):
    """A cost entry references a line that is not part of this cost control."""


class CommitmentNotFound(CostControlError):
    """The commitment (PO) does not exist, or is in another org."""
