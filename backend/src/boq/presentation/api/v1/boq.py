"""BOQ endpoints: generate, list, items, override, apply rate card, markup, finalize, export."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from boq.application.boq import BoqService
from boq.domain.boq import (
    Boq,
    BoqAlreadyFinalized,
    BoqItem,
    BoqItemNotFound,
    BoqNotFound,
    BoqTotals,
    StaleBoqItem,
)
from boq.domain.classification import ClassificationSystemNotFound
from boq.domain.identity.entities import Role
from boq.domain.models import ModelNotFound
from boq.domain.pricing import RateCardNotFound, RateCurrencyMismatch
from boq.domain.projects import ProjectNotFound
from boq.infrastructure.export import BoqExporter
from boq.presentation.api.v1.schemas import (
    ApplyRateCardRequest,
    BoqApplyResultResponse,
    BoqDetailResponse,
    BoqGenerateRequest,
    BoqItemOverrideRequest,
    BoqItemPage,
    BoqItemResponse,
    BoqMarkupRequest,
    BoqResponse,
    BoqTotalsResponse,
    ElementIdsResponse,
)
from boq.presentation.dependencies import (
    CurrentUser,
    get_boq_exporter,
    get_boq_service,
    get_current_user,
    require_roles,
)

router = APIRouter(tags=["boq"])

_NOT_FOUND = status.HTTP_404_NOT_FOUND
_CONFLICT = status.HTTP_409_CONFLICT
_UNPROCESSABLE = status.HTTP_422_UNPROCESSABLE_ENTITY


def _boq_response(boq: Boq) -> BoqResponse:
    return BoqResponse(
        id=boq.id,
        project_id=boq.project_id,
        model_version_id=boq.model_version_id,
        classification_system_id=boq.classification_system_id,
        name=boq.name,
        status=boq.status,
        currency=boq.currency,
        item_count=boq.item_count,
        overhead_pct=boq.overhead_pct,
        profit_pct=boq.profit_pct,
        contingency_pct=boq.contingency_pct,
        rate_card_id=boq.rate_card_id,
    )


def _totals_response(totals: BoqTotals) -> BoqTotalsResponse:
    return BoqTotalsResponse(
        currency=totals.currency,
        direct_total=totals.direct_total,
        contingency_amount=totals.contingency_amount,
        overhead_amount=totals.overhead_amount,
        profit_amount=totals.profit_amount,
        grand_total=totals.grand_total,
        priced_item_count=totals.priced_item_count,
        unpriced_item_count=totals.unpriced_item_count,
        labor_total=totals.labor_total,
        material_total=totals.material_total,
        equipment_total=totals.equipment_total,
        unallocated_total=totals.unallocated_total,
    )


def _boq_detail_response(boq: Boq, totals: BoqTotals) -> BoqDetailResponse:
    return BoqDetailResponse(
        id=boq.id,
        project_id=boq.project_id,
        model_version_id=boq.model_version_id,
        classification_system_id=boq.classification_system_id,
        name=boq.name,
        status=boq.status,
        currency=boq.currency,
        item_count=boq.item_count,
        overhead_pct=boq.overhead_pct,
        profit_pct=boq.profit_pct,
        contingency_pct=boq.contingency_pct,
        rate_card_id=boq.rate_card_id,
        totals=_totals_response(totals),
    )


def _item_response(item: BoqItem) -> BoqItemResponse:
    return BoqItemResponse(
        id=item.id,
        classification_code=item.classification_code,
        classification_title=item.classification_title,
        description=item.description,
        unit=item.unit,
        quantity_kind=item.quantity_kind,
        source_quantity=item.source_quantity,
        quantity=item.quantity,
        is_overridden=item.is_overridden,
        override_reason=item.override_reason,
        rate=item.rate,
        amount=item.amount,
        labor_rate=item.labor_rate,
        material_rate=item.material_rate,
        equipment_rate=item.equipment_rate,
        row_version=item.row_version,
    )


@router.post(
    "/projects/{project_id}/boqs",
    response_model=BoqResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a BOQ from a model version + classification system",
)
async def generate_boq(
    project_id: UUID,
    body: BoqGenerateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: BoqService = Depends(get_boq_service),
) -> BoqResponse:
    try:
        boq = await service.generate(
            org_id=user.org_id,
            project_id=project_id,
            model_version_id=body.model_version_id,
            classification_system_id=body.classification_system_id,
            name=body.name,
            actor_id=user.id,
        )
    except (ProjectNotFound, ModelNotFound, ClassificationSystemNotFound) as exc:
        raise HTTPException(
            status_code=_NOT_FOUND, detail="Project, model, or classification system not found"
        ) from exc
    return _boq_response(boq)


@router.get("/projects/{project_id}/boqs", response_model=list[BoqResponse])
async def list_boqs(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: BoqService = Depends(get_boq_service),
) -> list[BoqResponse]:
    boqs = await service.list_boqs(org_id=user.org_id, project_id=project_id)
    return [_boq_response(b) for b in boqs]


@router.get("/boqs/{boq_id}", response_model=BoqDetailResponse)
async def get_boq(
    boq_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: BoqService = Depends(get_boq_service),
) -> BoqDetailResponse:
    try:
        boq = await service.get(org_id=user.org_id, boq_id=boq_id)
        totals = await service.totals(org_id=user.org_id, boq_id=boq_id)
    except BoqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="BOQ not found") from exc
    return _boq_detail_response(boq, totals)


@router.get("/boqs/{boq_id}/items", response_model=BoqItemPage)
async def list_items(
    boq_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: BoqService = Depends(get_boq_service),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> BoqItemPage:
    try:
        items = await service.list_items(
            org_id=user.org_id, boq_id=boq_id, limit=limit, offset=offset
        )
        total = await service.count_items(org_id=user.org_id, boq_id=boq_id)
    except BoqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="BOQ not found") from exc
    return BoqItemPage(
        items=[_item_response(i) for i in items], total=total, limit=limit, offset=offset
    )


@router.patch("/boqs/{boq_id}/items/{item_id}", response_model=BoqItemResponse)
async def override_item(
    boq_id: UUID,
    item_id: UUID,
    body: BoqItemOverrideRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: BoqService = Depends(get_boq_service),
) -> BoqItemResponse:
    try:
        item = await service.override_item(
            org_id=user.org_id,
            boq_id=boq_id,
            item_id=item_id,
            actor_id=user.id,
            row_version=body.row_version,
            override_reason=body.override_reason,
            quantity=body.quantity,
            description=body.description,
            rate=body.rate,
        )
    except (BoqNotFound, BoqItemNotFound) as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="BOQ or item not found") from exc
    except BoqAlreadyFinalized as exc:
        raise HTTPException(status_code=_CONFLICT, detail="BOQ is finalized") from exc
    except StaleBoqItem as exc:
        raise HTTPException(
            status_code=_CONFLICT, detail="Stale row_version; reload the item"
        ) from exc
    return _item_response(item)


@router.post("/boqs/{boq_id}/apply-rate-card", response_model=BoqApplyResultResponse)
async def apply_rate_card(
    boq_id: UUID,
    body: ApplyRateCardRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: BoqService = Depends(get_boq_service),
) -> BoqApplyResultResponse:
    try:
        result = await service.apply_rate_card(
            org_id=user.org_id, boq_id=boq_id, rate_card_id=body.rate_card_id, actor_id=user.id
        )
        boq = await service.get(org_id=user.org_id, boq_id=boq_id)
        totals = await service.totals(org_id=user.org_id, boq_id=boq_id)
    except (BoqNotFound, RateCardNotFound) as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="BOQ or rate card not found") from exc
    except BoqAlreadyFinalized as exc:
        raise HTTPException(status_code=_CONFLICT, detail="BOQ is finalized") from exc
    except RateCurrencyMismatch as exc:
        raise HTTPException(
            status_code=_UNPROCESSABLE, detail="Rate card currency does not match the BOQ"
        ) from exc
    return BoqApplyResultResponse(
        matched_items=result.matched_items,
        total_items=result.total_items,
        boq=_boq_detail_response(boq, totals),
    )


@router.patch("/boqs/{boq_id}/markup", response_model=BoqDetailResponse)
async def set_markup(
    boq_id: UUID,
    body: BoqMarkupRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: BoqService = Depends(get_boq_service),
) -> BoqDetailResponse:
    try:
        boq = await service.set_markup(
            org_id=user.org_id,
            boq_id=boq_id,
            actor_id=user.id,
            overhead_pct=body.overhead_pct,
            profit_pct=body.profit_pct,
            contingency_pct=body.contingency_pct,
        )
        totals = await service.totals(org_id=user.org_id, boq_id=boq_id)
    except BoqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="BOQ not found") from exc
    except BoqAlreadyFinalized as exc:
        raise HTTPException(status_code=_CONFLICT, detail="BOQ is finalized") from exc
    return _boq_detail_response(boq, totals)


@router.get("/boqs/{boq_id}/items/{item_id}/elements", response_model=ElementIdsResponse)
async def item_elements(
    boq_id: UUID,
    item_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: BoqService = Depends(get_boq_service),
) -> ElementIdsResponse:
    try:
        ids = await service.item_element_ids(org_id=user.org_id, boq_id=boq_id, item_id=item_id)
    except (BoqNotFound, BoqItemNotFound) as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="BOQ or item not found") from exc
    return ElementIdsResponse(element_ids=ids)


@router.post("/boqs/{boq_id}/finalize", response_model=BoqResponse)
async def finalize_boq(
    boq_id: UUID,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: BoqService = Depends(get_boq_service),
) -> BoqResponse:
    try:
        boq = await service.finalize(org_id=user.org_id, boq_id=boq_id, actor_id=user.id)
    except BoqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="BOQ not found") from exc
    except BoqAlreadyFinalized as exc:
        raise HTTPException(status_code=_CONFLICT, detail="BOQ is already finalized") from exc
    return _boq_response(boq)


@router.delete(
    "/boqs/{boq_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a BOQ (and its items); allowed for draft or final, audited",
)
async def delete_boq(
    boq_id: UUID,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: BoqService = Depends(get_boq_service),
) -> None:
    try:
        await service.delete_boq(org_id=user.org_id, boq_id=boq_id, actor_id=user.id)
    except BoqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="BOQ not found") from exc


@router.get("/boqs/{boq_id}/export", summary="Export a BOQ as XLSX or CSV")
async def export_boq(
    boq_id: UUID,
    fmt: str = Query(default="xlsx", alias="format"),
    user: CurrentUser = Depends(get_current_user),
    service: BoqService = Depends(get_boq_service),
    exporter: BoqExporter = Depends(get_boq_exporter),
) -> Response:
    try:
        boq = await service.get(org_id=user.org_id, boq_id=boq_id)
        items = await service.list_items(org_id=user.org_id, boq_id=boq_id, limit=100_000, offset=0)
    except BoqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="BOQ not found") from exc
    if fmt == "csv":
        data = exporter.to_csv(boq, items)
        media_type = "text/csv"
    elif fmt == "xlsx":
        data = exporter.to_xlsx(boq, items)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        raise HTTPException(status_code=_UNPROCESSABLE, detail="format must be xlsx or csv")
    headers = {"Content-Disposition": f'attachment; filename="boq-{boq_id}.{fmt}"'}
    return Response(content=data, media_type=media_type, headers=headers)
