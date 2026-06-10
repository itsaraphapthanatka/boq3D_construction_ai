"""Portfolio dashboard endpoint (ADR-029 / M5 ERP): a read-only org-level rollup."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from boq.application.dashboard import DashboardService
from boq.presentation.api.v1.schemas import DashboardResponse
from boq.presentation.dependencies import CurrentUser, get_current_user, get_dashboard_service

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardResponse, summary="Org-level portfolio rollup")
async def get_dashboard(
    user: CurrentUser = Depends(get_current_user),
    service: DashboardService = Depends(get_dashboard_service),
) -> DashboardResponse:
    s = await service.summary(org_id=user.org_id)
    return DashboardResponse(
        project_count=s.project_count,
        currency=s.currency,
        budget_total=s.budget_total,
        committed_total=s.committed_total,
        actual_total=s.actual_total,
        variance_total=s.variance_total,
        inventory_value=s.inventory_value,
        ap_outstanding_total=s.ap_outstanding_total,
        open_invoice_count=s.open_invoice_count,
    )
