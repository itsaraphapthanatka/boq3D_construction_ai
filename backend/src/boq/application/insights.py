"""AI agent workforce (M7.1): deterministic agents that build a project's attention feed.

Each agent is a pure function over data fetched from one bounded context; ``InsightService``
orchestrates the fetches and ranks the result. No stored state — computed on demand (see ADR-022).
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from boq.application.cost_control import CostControlService
from boq.application.procurement import SupplierInvoiceService
from boq.application.twin import TwinService
from boq.domain.insights import Insight, InsightCategory, InsightSeverity, rank
from boq.domain.procurement import SupplierInvoiceStatus
from boq.domain.twin import Issue, IssueSeverity, IssueStatus, ZoneStatus, overall_progress

# Heuristics (documented, tunable — see ADR-022).
_OVERRUN_CRITICAL_FRACTION = 0.10  # forecast over revised by > 10% → critical, else warning
_MAX_QUALITY_INSIGHTS = 25  # cap per-issue insights so the feed can't flood


@dataclass(slots=True)
class CostFeedInput:
    name: str
    currency: str
    link: str
    variance: float  # revised − forecast; negative ⇒ overrun
    revised: float


@dataclass(slots=True)
class InvoiceFeedInput:
    code: str
    commitment_code: str
    amount: float
    currency: str
    link: str


def cost_agent(items: list[CostFeedInput]) -> list[Insight]:
    out: list[Insight] = []
    for it in items:
        if it.variance < -1e-6:  # forecast exceeds the revised budget
            over = -it.variance
            critical = it.revised > 0 and over / it.revised > _OVERRUN_CRITICAL_FRACTION
            out.append(
                Insight(
                    category=InsightCategory.cost,
                    severity=InsightSeverity.critical if critical else InsightSeverity.warning,
                    title=f"Cost overrun: {it.name}",
                    detail=f"Forecast exceeds revised budget by {over:,.0f} {it.currency}",
                    link=it.link,
                )
            )
    return out


def quality_agent(issues: list[Issue], link: str) -> list[Insight]:
    out: list[Insight] = []
    for issue in issues:
        if issue.status is IssueStatus.closed:
            continue
        if issue.severity is IssueSeverity.critical:
            severity = InsightSeverity.critical
        elif issue.severity is IssueSeverity.high:
            severity = InsightSeverity.warning
        else:
            continue
        where = f" in {issue.zone_name}" if issue.zone_name else ""
        out.append(
            Insight(
                category=InsightCategory.quality,
                severity=severity,
                title=f"Open QC issue: {issue.title}",
                detail=f"{issue.severity.value} severity{where}",
                link=link,
            )
        )
    return out[:_MAX_QUALITY_INSIGHTS]


def procurement_agent(items: list[InvoiceFeedInput]) -> list[Insight]:
    return [
        Insight(
            category=InsightCategory.procurement,
            severity=InsightSeverity.warning,
            title=f"Invoice {it.code} awaiting approval",
            detail=f"PO {it.commitment_code} · {it.amount:,.0f} {it.currency}",
            link=it.link,
        )
        for it in items
    ]


def schedule_agent(zone_statuses: list[ZoneStatus], overall: float, link: str) -> list[Insight]:
    if not zone_statuses:
        return []
    not_started = sum(1 for s in zone_statuses if s is ZoneStatus.not_started)
    if not_started > 0 and overall < 100:
        return [
            Insight(
                category=InsightCategory.schedule,
                severity=InsightSeverity.info,
                title="Zones not started",
                detail=(
                    f"{not_started} of {len(zone_statuses)} zones at 0% · "
                    f"project {overall:.0f}% complete"
                ),
                link=link,
            )
        ]
    return []


class InsightService:
    """The agent workforce orchestrator: gathers each context's data, runs the agents, ranks."""

    def __init__(
        self,
        *,
        cost_control: CostControlService,
        twin: TwinService,
        invoices: SupplierInvoiceService,
    ) -> None:
        self._cost_control = cost_control
        self._twin = twin
        self._invoices = invoices

    async def attention_feed(self, *, org_id: UUID, project_id: UUID) -> list[Insight]:
        # list_zones validates project ownership (raises ProjectNotFound) — call it first.
        zones = await self._twin.list_zones(org_id=org_id, project_id=project_id)
        issues = await self._twin.list_issues(org_id=org_id, project_id=project_id)
        cost_controls = await self._cost_control.list_for_project(
            org_id=org_id, project_id=project_id
        )

        cost_inputs: list[CostFeedInput] = []
        invoice_inputs: list[InvoiceFeedInput] = []
        for cc in cost_controls:
            link = f"/cost-controls/{cc.id}"
            report = await self._cost_control.report(org_id=org_id, cost_control_id=cc.id)
            cost_inputs.append(
                CostFeedInput(
                    name=cc.name,
                    currency=cc.currency,
                    link=link,
                    variance=report.variance_total,
                    revised=report.revised_budget_total,
                )
            )
            for inv in await self._invoices.list_invoices(org_id=org_id, cost_control_id=cc.id):
                if inv.status is SupplierInvoiceStatus.received:
                    invoice_inputs.append(
                        InvoiceFeedInput(
                            code=inv.code,
                            commitment_code=inv.commitment_code,
                            amount=inv.amount,
                            currency=cc.currency,
                            link=link,
                        )
                    )

        twin_link = f"/projects/{project_id}/twin"
        insights = (
            cost_agent(cost_inputs)
            + quality_agent(issues, twin_link)
            + procurement_agent(invoice_inputs)
            + schedule_agent([z.status for z in zones], overall_progress(zones), twin_link)
        )
        return rank(insights)
