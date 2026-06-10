"""Rate-card library endpoints: create/list/get cards; upsert/update/delete rate lines."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from boq.application.pricing import PricingService, RateCardDraft, RateLineDraft
from boq.domain.identity.entities import Role
from boq.domain.pricing import RateCard, RateCardItem, RateCardItemNotFound, RateCardNotFound
from boq.presentation.api.v1.schemas import (
    RateCardCreateRequest,
    RateCardDetailResponse,
    RateCardItemResponse,
    RateCardItemsCreateRequest,
    RateCardItemUpdateRequest,
    RateCardResponse,
)
from boq.presentation.dependencies import (
    CurrentUser,
    get_current_user,
    get_pricing_service,
    require_roles,
)

router = APIRouter(tags=["rate-cards"])

_NOT_FOUND = status.HTTP_404_NOT_FOUND


def _card_response(card: RateCard) -> RateCardResponse:
    return RateCardResponse(
        id=card.id,
        name=card.name,
        currency=card.currency,
        version=card.version,
        status=card.status,
        is_default=card.is_default,
        source=card.source,
        item_count=card.item_count,
    )


def _item_response(item: RateCardItem) -> RateCardItemResponse:
    return RateCardItemResponse(
        id=item.id,
        classification_code=item.classification_code,
        unit=item.unit,
        rate=item.rate,
        labor=item.labor,
        material=item.material,
        equipment=item.equipment,
        description=item.description,
    )


@router.post(
    "/rate-cards",
    response_model=RateCardResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a rate card (reusable rate library)",
)
async def create_rate_card(
    body: RateCardCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: PricingService = Depends(get_pricing_service),
) -> RateCardResponse:
    card = await service.create_card(
        org_id=user.org_id,
        draft=RateCardDraft(
            name=body.name, currency=body.currency, version=body.version, source=body.source
        ),
        actor_id=user.id,
    )
    return _card_response(card)


@router.get("/rate-cards", response_model=list[RateCardResponse])
async def list_rate_cards(
    user: CurrentUser = Depends(get_current_user),
    service: PricingService = Depends(get_pricing_service),
) -> list[RateCardResponse]:
    return [_card_response(c) for c in await service.list_cards(org_id=user.org_id)]


@router.get("/rate-cards/{rate_card_id}", response_model=RateCardDetailResponse)
async def get_rate_card(
    rate_card_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: PricingService = Depends(get_pricing_service),
) -> RateCardDetailResponse:
    try:
        card = await service.get_card(org_id=user.org_id, rate_card_id=rate_card_id)
        items = await service.list_items(org_id=user.org_id, rate_card_id=rate_card_id)
    except RateCardNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Rate card not found") from exc
    return RateCardDetailResponse(
        id=card.id,
        name=card.name,
        currency=card.currency,
        version=card.version,
        status=card.status,
        is_default=card.is_default,
        source=card.source,
        item_count=card.item_count,
        items=[_item_response(i) for i in items],
    )


@router.post("/rate-cards/{rate_card_id}/items", response_model=list[RateCardItemResponse])
async def add_rate_card_items(
    rate_card_id: UUID,
    body: RateCardItemsCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: PricingService = Depends(get_pricing_service),
) -> list[RateCardItemResponse]:
    try:
        items = await service.add_items(
            org_id=user.org_id,
            rate_card_id=rate_card_id,
            lines=[
                RateLineDraft(
                    classification_code=i.classification_code,
                    unit=i.unit,
                    rate=i.rate,
                    labor=i.labor,
                    material=i.material,
                    equipment=i.equipment,
                    description=i.description,
                )
                for i in body.items
            ],
        )
    except RateCardNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Rate card not found") from exc
    return [_item_response(i) for i in items]


@router.patch(
    "/rate-cards/{rate_card_id}/items/{item_id}", response_model=RateCardItemResponse
)
async def update_rate_card_item(
    rate_card_id: UUID,
    item_id: UUID,
    body: RateCardItemUpdateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: PricingService = Depends(get_pricing_service),
) -> RateCardItemResponse:
    try:
        item = await service.update_item(
            org_id=user.org_id,
            rate_card_id=rate_card_id,
            item_id=item_id,
            rate=body.rate,
            labor=body.labor,
            material=body.material,
            equipment=body.equipment,
            description=body.description,
        )
    except (RateCardNotFound, RateCardItemNotFound) as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Rate card or item not found") from exc
    return _item_response(item)


@router.delete(
    "/rate-cards/{rate_card_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_rate_card_item(
    rate_card_id: UUID,
    item_id: UUID,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: PricingService = Depends(get_pricing_service),
) -> None:
    try:
        await service.delete_item(
            org_id=user.org_id, rate_card_id=rate_card_id, item_id=item_id
        )
    except (RateCardNotFound, RateCardItemNotFound) as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Rate card or item not found") from exc
