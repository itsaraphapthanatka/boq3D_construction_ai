"""Earned Value (ADR-030 / M6): full EVM by joining the Digital Twin's progress with Cost Control's
budget + actuals and a planned-progress baseline.

Cost side:     EV = progress × budget; CV = EV − AC;  CPI = EV / AC.
Schedule side: PV = planned_progress × budget (interpolated from the baseline at the as-of date);
               SV = EV − PV;  SPI = EV / PV.

The baseline is the project's planned S-curve as (date, planned_pct) points; with no baseline PV = 0
and SV/SPI degrade gracefully (SPI = None), leaving the cost side fully usable on existing data."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from boq.application.cost_control import CostControlService
from boq.application.twin import TwinService
from boq.domain.twin import planned_pct_at


@dataclass(slots=True)
class EarnedValue:
    overall_progress: float  # project % complete (Digital Twin roll-up)
    planned_progress: float  # planned % complete now (baseline curve); 0 if no baseline
    budget: float  # revised budget across the project's cost controls (BAC)
    earned_value: float  # EV = progress × budget — value of work done
    planned_value: float  # PV = planned_progress × budget — value of work scheduled
    actual_cost: float  # AC — actual cost incurred
    cost_variance: float  # CV = EV − AC  (negative ⇒ over cost)
    schedule_variance: float  # SV = EV − PV  (negative ⇒ behind schedule)
    cpi: float | None  # CPI = EV / AC  (>1 under cost; None when AC = 0)
    spi: float | None  # SPI = EV / PV  (>1 ahead of schedule; None when PV = 0)
    currency: str


def compute_earned_value(
    *,
    overall_progress: float,
    planned_progress: float,
    budget: float,
    actual: float,
    currency: str,
) -> EarnedValue:
    ev = round(overall_progress / 100.0 * budget, 2)
    pv = round(planned_progress / 100.0 * budget, 2)
    return EarnedValue(
        overall_progress=overall_progress,
        planned_progress=round(planned_progress, 4),
        budget=round(budget, 2),
        earned_value=ev,
        planned_value=pv,
        actual_cost=round(actual, 2),
        cost_variance=round(ev - actual, 2),
        schedule_variance=round(ev - pv, 2),
        cpi=round(ev / actual, 4) if actual > 0 else None,
        spi=round(ev / pv, 4) if pv > 0 else None,
        currency=currency,
    )


class EarnedValueService:
    def __init__(self, *, twin: TwinService, cost_control: CostControlService) -> None:
        self._twin = twin
        self._cost_control = cost_control

    async def for_project(
        self, *, org_id: UUID, project_id: UUID, as_of: date | None = None
    ) -> EarnedValue:
        summary = await self._twin.summary(org_id=org_id, project_id=project_id)
        budget = actual = 0.0
        currency = ""
        for cc in await self._cost_control.list_for_project(org_id=org_id, project_id=project_id):
            report = await self._cost_control.report(org_id=org_id, cost_control_id=cc.id)
            budget += report.revised_budget_total
            actual += report.actual_total
            currency = currency or report.currency
        baseline = await self._twin.list_baseline(org_id=org_id, project_id=project_id)
        planned = planned_pct_at(baseline, as_of or date.today())
        return compute_earned_value(
            overall_progress=summary.overall_progress,
            planned_progress=planned,
            budget=budget,
            actual=actual,
            currency=currency,
        )
