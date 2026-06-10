"""Classification system + code endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from boq.application.classification import ClassificationService
from boq.domain.classification import ClassificationSystemNotFound
from boq.presentation.api.v1.schemas import (
    ClassificationCodeResponse,
    ClassificationSystemResponse,
)
from boq.presentation.dependencies import (
    CurrentUser,
    get_classification_service,
    get_current_user,
)

router = APIRouter(prefix="/classification-systems", tags=["classification"])


@router.get("", response_model=list[ClassificationSystemResponse])
async def list_systems(
    user: CurrentUser = Depends(get_current_user),
    service: ClassificationService = Depends(get_classification_service),
) -> list[ClassificationSystemResponse]:
    systems = await service.list_systems(org_id=user.org_id)
    return [
        ClassificationSystemResponse(
            id=s.id, name=s.name, version=s.version, is_default=s.is_default
        )
        for s in systems
    ]


@router.get("/{system_id}/codes", response_model=list[ClassificationCodeResponse])
async def list_codes(
    system_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: ClassificationService = Depends(get_classification_service),
) -> list[ClassificationCodeResponse]:
    try:
        codes = await service.list_codes(org_id=user.org_id, system_id=system_id)
    except ClassificationSystemNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Classification system not found"
        ) from exc
    return [
        ClassificationCodeResponse(id=c.id, code=c.code, title=c.title, parent_id=c.parent_id)
        for c in codes
    ]
