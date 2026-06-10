"""Cost Control endpoints: baseline a budget from a BOQ; list; read the cost report."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from boq.application.cost_control import (
    CommitmentDraft,
    CommitmentLineDraft,
    CostControlService,
    CostEntryDraft,
    VariationDraft,
    VariationLineDraft,
)
from boq.application.material_issue import MaterialIssueService
from boq.domain.cost_control import (
    BudgetSplit,
    Commitment,
    CostControl,
    CostControlLine,
    CostControlLineNotFound,
    CostControlNotFound,
    CostEntry,
    CostReport,
    SourceBoqNotFound,
    Variation,
)
from boq.domain.identity.entities import Role
from boq.domain.inventory import InsufficientStock, ItemNotFound, WarehouseNotFound
from boq.domain.projects import ProjectNotFound
from boq.presentation.api.v1.schemas import (
    BudgetSplitResponse,
    CommitmentCreateRequest,
    CommitmentResponse,
    CostControlCreateRequest,
    CostControlDetailResponse,
    CostControlLineResponse,
    CostControlResponse,
    CostEntryCreateRequest,
    CostEntryResponse,
    CostReportResponse,
    MaterialIssueCreateRequest,
    MaterialIssueResponse,
    VariationCreateRequest,
    VariationResponse,
)
from boq.presentation.dependencies import (
    CurrentUser,
    get_cost_control_service,
    get_current_user,
    get_material_issue_service,
    require_roles,
)

router = APIRouter(tags=["cost-control"])

_NOT_FOUND = status.HTTP_404_NOT_FOUND
_CONFLICT = status.HTTP_409_CONFLICT


def _cost_control_response(cost_control: CostControl) -> CostControlResponse:
    return CostControlResponse(
        id=cost_control.id,
        project_id=cost_control.project_id,
        boq_id=cost_control.boq_id,
        name=cost_control.name,
        status=cost_control.status,
        currency=cost_control.currency,
        line_count=cost_control.line_count,
    )


def _budget_response(split: BudgetSplit) -> BudgetSplitResponse:
    return BudgetSplitResponse(
        labor=split.labor,
        material=split.material,
        equipment=split.equipment,
        unallocated=split.unallocated,
        total=split.total,
    )


def _report_response(report: CostReport) -> CostReportResponse:
    return CostReportResponse(
        currency=report.currency,
        budget=_budget_response(report.budget),
        actuals=_budget_response(report.actuals),
        committed=_budget_response(report.committed),
        variations=_budget_response(report.variations),
        budget_total=report.budget_total,
        variation_total=report.variation_total,
        revised_budget_total=report.revised_budget_total,
        committed_total=report.committed_total,
        actual_total=report.actual_total,
        remaining_total=report.remaining_total,
        forecast_total=report.forecast_total,
        variance_total=report.variance_total,
    )


def _line_response(line: CostControlLine) -> CostControlLineResponse:
    return CostControlLineResponse(
        id=line.id,
        classification_code=line.classification_code,
        description=line.description,
        unit=line.unit,
        quantity=line.quantity,
        budget=_budget_response(line.budget),
    )


def _entry_response(entry: CostEntry) -> CostEntryResponse:
    return CostEntryResponse(
        id=entry.id,
        cost_control_line_id=entry.cost_control_line_id,
        category=entry.category,
        description=entry.description,
        amount=entry.amount,
        occurred_on=entry.occurred_on,
    )


def _commitment_response(commitment: Commitment) -> CommitmentResponse:
    return CommitmentResponse(
        id=commitment.id,
        code=commitment.code,
        vendor=commitment.vendor,
        status=commitment.status,
        committed_on=commitment.committed_on,
        line_count=commitment.line_count,
        total=commitment.total,
    )


def _variation_response(variation: Variation) -> VariationResponse:
    return VariationResponse(
        id=variation.id,
        code=variation.code,
        description=variation.description,
        status=variation.status,
        approved_on=variation.approved_on,
        line_count=variation.line_count,
        total=variation.total,
    )


@router.post(
    "/projects/{project_id}/cost-controls",
    response_model=CostControlResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Baseline a cost-control budget from a BOQ",
)
async def create_cost_control(
    project_id: UUID,
    body: CostControlCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: CostControlService = Depends(get_cost_control_service),
) -> CostControlResponse:
    try:
        cost_control = await service.create_from_boq(
            org_id=user.org_id,
            project_id=project_id,
            boq_id=body.boq_id,
            name=body.name,
            actor_id=user.id,
        )
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    except SourceBoqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="BOQ not found in this project") from exc
    return _cost_control_response(cost_control)


@router.get("/projects/{project_id}/cost-controls", response_model=list[CostControlResponse])
async def list_cost_controls(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: CostControlService = Depends(get_cost_control_service),
) -> list[CostControlResponse]:
    items = await service.list_for_project(org_id=user.org_id, project_id=project_id)
    return [_cost_control_response(c) for c in items]


@router.get("/cost-controls/{cost_control_id}", response_model=CostControlDetailResponse)
async def get_cost_control(
    cost_control_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: CostControlService = Depends(get_cost_control_service),
) -> CostControlDetailResponse:
    try:
        cost_control = await service.get(org_id=user.org_id, cost_control_id=cost_control_id)
        report = await service.report(org_id=user.org_id, cost_control_id=cost_control_id)
        lines = await service.list_lines(org_id=user.org_id, cost_control_id=cost_control_id)
    except CostControlNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Cost control not found") from exc
    return CostControlDetailResponse(
        id=cost_control.id,
        project_id=cost_control.project_id,
        boq_id=cost_control.boq_id,
        name=cost_control.name,
        status=cost_control.status,
        currency=cost_control.currency,
        line_count=cost_control.line_count,
        report=_report_response(report),
        lines=[_line_response(line) for line in lines],
    )


@router.post(
    "/cost-controls/{cost_control_id}/cost-entries",
    response_model=CostEntryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record an actual cost against a budget line",
)
async def record_cost_entry(
    cost_control_id: UUID,
    body: CostEntryCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: CostControlService = Depends(get_cost_control_service),
) -> CostEntryResponse:
    try:
        entry = await service.record_cost_entry(
            org_id=user.org_id,
            cost_control_id=cost_control_id,
            draft=CostEntryDraft(
                cost_control_line_id=body.cost_control_line_id,
                category=body.category,
                description=body.description,
                amount=body.amount,
                occurred_on=body.occurred_on,
            ),
            actor_id=user.id,
        )
    except CostControlNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Cost control not found") from exc
    except CostControlLineNotFound as exc:
        raise HTTPException(
            status_code=_NOT_FOUND, detail="Budget line not found in this cost control"
        ) from exc
    return _entry_response(entry)


@router.get(
    "/cost-controls/{cost_control_id}/cost-entries",
    response_model=list[CostEntryResponse],
)
async def list_cost_entries(
    cost_control_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: CostControlService = Depends(get_cost_control_service),
) -> list[CostEntryResponse]:
    try:
        entries = await service.list_cost_entries(
            org_id=user.org_id, cost_control_id=cost_control_id
        )
    except CostControlNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Cost control not found") from exc
    return [_entry_response(e) for e in entries]


@router.post(
    "/cost-controls/{cost_control_id}/material-issues",
    response_model=MaterialIssueResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Issue stock to a budget line → books a material actual at moving-average cost",
)
async def issue_material(
    cost_control_id: UUID,
    body: MaterialIssueCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: MaterialIssueService = Depends(get_material_issue_service),
) -> MaterialIssueResponse:
    try:
        issue = await service.issue_to_cost_control(
            org_id=user.org_id,
            cost_control_id=cost_control_id,
            cost_control_line_id=body.cost_control_line_id,
            item_id=body.item_id,
            warehouse_id=body.warehouse_id,
            quantity=body.quantity,
            occurred_on=body.occurred_on,
            note=body.note,
            actor_id=user.id,
        )
    except CostControlNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Cost control not found") from exc
    except CostControlLineNotFound as exc:
        raise HTTPException(
            status_code=_NOT_FOUND, detail="Budget line not found in this cost control"
        ) from exc
    except (ItemNotFound, WarehouseNotFound) as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Item or warehouse not found") from exc
    except InsufficientStock as exc:
        raise HTTPException(
            status_code=_CONFLICT, detail="Not enough stock on hand to issue this quantity"
        ) from exc
    return MaterialIssueResponse(
        cost_entry=_entry_response(issue.cost_entry),
        item_id=issue.item_id,
        warehouse_id=issue.warehouse_id,
        quantity=issue.quantity,
        unit_cost=issue.unit_cost,
        amount=issue.amount,
    )


@router.post(
    "/cost-controls/{cost_control_id}/commitments",
    response_model=CommitmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a commitment (purchase order / subcontract)",
)
async def record_commitment(
    cost_control_id: UUID,
    body: CommitmentCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: CostControlService = Depends(get_cost_control_service),
) -> CommitmentResponse:
    try:
        commitment = await service.record_commitment(
            org_id=user.org_id,
            cost_control_id=cost_control_id,
            draft=CommitmentDraft(
                code=body.code,
                vendor=body.vendor,
                status=body.status,
                committed_on=body.committed_on,
                lines=[
                    CommitmentLineDraft(
                        cost_control_line_id=line.cost_control_line_id,
                        category=line.category,
                        description=line.description,
                        amount=line.amount,
                    )
                    for line in body.lines
                ],
            ),
            actor_id=user.id,
        )
    except CostControlNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Cost control not found") from exc
    except CostControlLineNotFound as exc:
        raise HTTPException(
            status_code=_NOT_FOUND, detail="Budget line not found in this cost control"
        ) from exc
    return _commitment_response(commitment)


@router.get(
    "/cost-controls/{cost_control_id}/commitments",
    response_model=list[CommitmentResponse],
)
async def list_commitments(
    cost_control_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: CostControlService = Depends(get_cost_control_service),
) -> list[CommitmentResponse]:
    try:
        items = await service.list_commitments(org_id=user.org_id, cost_control_id=cost_control_id)
    except CostControlNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Cost control not found") from exc
    return [_commitment_response(c) for c in items]


@router.get(
    "/projects/{project_id}/commitments",
    response_model=list[CommitmentResponse],
    summary="List all purchase orders / commitments across a project's cost controls",
)
async def list_commitments_for_project(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: CostControlService = Depends(get_cost_control_service),
) -> list[CommitmentResponse]:
    items = await service.list_commitments_for_project(
        org_id=user.org_id, project_id=project_id
    )
    return [_commitment_response(c) for c in items]


@router.post(
    "/cost-controls/{cost_control_id}/variations",
    response_model=VariationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a variation (change order) that revises the budget",
)
async def record_variation(
    cost_control_id: UUID,
    body: VariationCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: CostControlService = Depends(get_cost_control_service),
) -> VariationResponse:
    try:
        variation = await service.record_variation(
            org_id=user.org_id,
            cost_control_id=cost_control_id,
            draft=VariationDraft(
                code=body.code,
                description=body.description,
                status=body.status,
                approved_on=body.approved_on,
                lines=[
                    VariationLineDraft(
                        cost_control_line_id=line.cost_control_line_id,
                        category=line.category,
                        description=line.description,
                        amount=line.amount,
                    )
                    for line in body.lines
                ],
            ),
            actor_id=user.id,
        )
    except CostControlNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Cost control not found") from exc
    except CostControlLineNotFound as exc:
        raise HTTPException(
            status_code=_NOT_FOUND, detail="Budget line not found in this cost control"
        ) from exc
    return _variation_response(variation)


@router.get(
    "/cost-controls/{cost_control_id}/variations",
    response_model=list[VariationResponse],
)
async def list_variations(
    cost_control_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: CostControlService = Depends(get_cost_control_service),
) -> list[VariationResponse]:
    try:
        items = await service.list_variations(org_id=user.org_id, cost_control_id=cost_control_id)
    except CostControlNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Cost control not found") from exc
    return [_variation_response(v) for v in items]
