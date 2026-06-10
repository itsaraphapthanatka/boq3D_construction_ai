"""BOQ bounded context — bills of quantities, items, status, cost roll-up, and errors.

A BOQ is a point-in-time document: classification code/title and unit are denormalized
onto each item so the bill is self-contained and immune to later code-table edits. Rates
applied from a rate card are likewise snapshotted onto items (see [[ADR-013]], ADR-015).
"""

from __future__ import annotations

import enum
from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID

from boq.domain.takeoff import QuantityKind


class BoqStatus(enum.StrEnum):
    draft = "draft"
    final = "final"


@dataclass(slots=True)
class BoqItem:
    id: UUID
    boq_id: UUID
    classification_code: str
    classification_title: str
    description: str
    unit: str
    quantity_kind: QuantityKind
    source_quantity: float
    quantity: float
    is_overridden: bool
    override_reason: str | None
    rate: float | None
    amount: float | None
    row_version: int
    # Built-up rate split snapshotted from the rate card (per-unit). None = priced with a flat rate
    # (the line's amount is then "unallocated" — counted in the total but in no L/M/E bucket).
    labor_rate: float | None = None
    material_rate: float | None = None
    equipment_rate: float | None = None


@dataclass(slots=True)
class BoqMarkup:
    """BOQ-level cost uplift, as percentages applied above the direct (line-item) cost."""

    overhead_pct: float = 0.0
    profit_pct: float = 0.0
    contingency_pct: float = 0.0


@dataclass(slots=True)
class Boq:
    id: UUID
    project_id: UUID
    model_version_id: UUID
    classification_system_id: UUID
    name: str
    status: BoqStatus
    currency: str
    item_count: int = 0
    overhead_pct: float = 0.0
    profit_pct: float = 0.0
    contingency_pct: float = 0.0
    rate_card_id: UUID | None = None

    @property
    def markup(self) -> BoqMarkup:
        return BoqMarkup(
            overhead_pct=self.overhead_pct,
            profit_pct=self.profit_pct,
            contingency_pct=self.contingency_pct,
        )


@dataclass(slots=True)
class BoqTotals:
    """A rolled-up cost summary for a BOQ (currency-tagged).

    The direct cost is also split by built-up component: ``labor_total + material_total +
    equipment_total + unallocated_total == direct_total`` (``unallocated`` = priced lines that
    carried a flat rate with no L/M/E breakdown). The split feeds Cost Control budgeting (ADR-017).
    """

    currency: str
    direct_total: float
    contingency_amount: float
    overhead_amount: float
    profit_amount: float
    grand_total: float
    priced_item_count: int
    unpriced_item_count: int
    labor_total: float = 0.0
    material_total: float = 0.0
    equipment_total: float = 0.0
    unallocated_total: float = 0.0


def compute_totals(
    *,
    currency: str,
    direct_total: float,
    priced_item_count: int,
    unpriced_item_count: int,
    markup: BoqMarkup,
    labor_total: float = 0.0,
    material_total: float = 0.0,
    equipment_total: float = 0.0,
) -> BoqTotals:
    """Roll up a BOQ's cost. Markups compound in a fixed order — direct → contingency →
    overhead → profit — each applied to the running subtotal (see ADR-015). The L/M/E component
    subtotals pass through; the rest of the direct cost is reported as ``unallocated``."""
    contingency_amount = direct_total * markup.contingency_pct / 100.0
    after_contingency = direct_total + contingency_amount
    overhead_amount = after_contingency * markup.overhead_pct / 100.0
    after_overhead = after_contingency + overhead_amount
    profit_amount = after_overhead * markup.profit_pct / 100.0
    return BoqTotals(
        currency=currency,
        direct_total=direct_total,
        contingency_amount=contingency_amount,
        overhead_amount=overhead_amount,
        profit_amount=profit_amount,
        grand_total=after_overhead + profit_amount,
        priced_item_count=priced_item_count,
        unpriced_item_count=unpriced_item_count,
        labor_total=labor_total,
        material_total=material_total,
        equipment_total=equipment_total,
        unallocated_total=direct_total - labor_total - material_total - equipment_total,
    )


def sum_line_amounts(items: Iterable[BoqItem]) -> tuple[float, int, int]:
    """Sum priced line amounts. Returns (direct_total, priced_count, unpriced_count)."""
    direct_total = 0.0
    priced = 0
    unpriced = 0
    for item in items:
        if item.amount is None:
            unpriced += 1
        else:
            direct_total += item.amount
            priced += 1
    return direct_total, priced, unpriced


class BoqError(Exception):
    pass


class BoqNotFound(BoqError):
    pass


class BoqItemNotFound(BoqError):
    pass


class BoqAlreadyFinalized(BoqError):
    pass


class StaleBoqItem(BoqError):
    """Optimistic-lock conflict: the item was modified since it was read."""
