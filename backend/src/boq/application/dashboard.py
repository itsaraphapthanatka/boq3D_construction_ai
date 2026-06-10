"""Portfolio dashboard (ADR-029 / M5 ERP): a read-only org-level rollup that composes existing
read models — cost (budget/committed/actual/variance summed across every cost control), inventory
value, and accounts-payable outstanding. No new persistence; aggregates services on demand."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from boq.application.cost_control import CostControlService
from boq.application.inventory import StockService
from boq.application.procurement import SupplierInvoiceRepository
from boq.application.projects import ProjectRepository
from boq.domain.procurement import SupplierInvoiceStatus


@dataclass(slots=True)
class DashboardSummary:
    project_count: int
    currency: str
    budget_total: float
    committed_total: float
    actual_total: float
    variance_total: float
    inventory_value: float
    ap_outstanding_total: float
    open_invoice_count: int


class DashboardService:
    def __init__(
        self,
        *,
        projects: ProjectRepository,
        cost_control: CostControlService,
        stock: StockService,
        invoices: SupplierInvoiceRepository,
    ) -> None:
        self._projects = projects
        self._cost_control = cost_control
        self._stock = stock
        self._invoices = invoices

    async def summary(self, *, org_id: UUID) -> DashboardSummary:
        projects = await self._projects.list(org_id=org_id, limit=1000, offset=0)
        budget = committed = actual = variance = ap_outstanding = 0.0
        open_invoices = 0
        currency = ""
        for project in projects:
            for cc in await self._cost_control.list_for_project(
                org_id=org_id, project_id=project.id
            ):
                report = await self._cost_control.report(org_id=org_id, cost_control_id=cc.id)
                budget += report.budget_total
                committed += report.committed_total
                actual += report.actual_total
                variance += report.variance_total
                currency = currency or report.currency
            for inv in await self._invoices.list_for_project(org_id=org_id, project_id=project.id):
                if inv.status is SupplierInvoiceStatus.approved:
                    ap_outstanding += inv.outstanding
                    if not inv.fully_paid:
                        open_invoices += 1
        levels = await self._stock.stock_report(org_id=org_id)
        inventory_value = sum(level.value for level in levels)
        return DashboardSummary(
            project_count=len(projects),
            currency=currency,
            budget_total=round(budget, 2),
            committed_total=round(committed, 2),
            actual_total=round(actual, 2),
            variance_total=round(variance, 2),
            inventory_value=round(inventory_value, 2),
            ap_outstanding_total=round(ap_outstanding, 2),
            open_invoice_count=open_invoices,
        )
