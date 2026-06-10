"""User management endpoints (admin-only — demonstrates RBAC)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from boq.application.identity.services import UserService
from boq.domain.identity.entities import Role
from boq.domain.identity.exceptions import UserAlreadyExists
from boq.presentation.api.v1.schemas import UserCreateRequest, UserResponse
from boq.presentation.dependencies import CurrentUser, get_user_service, require_roles

router = APIRouter(prefix="/users", tags=["users"])


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user (admin only)",
)
async def create_user(
    body: UserCreateRequest,
    admin: CurrentUser = Depends(require_roles(Role.admin)),
    service: UserService = Depends(get_user_service),
) -> UserResponse:
    try:
        user = await service.create_user(
            org_id=admin.org_id,
            email=body.email,
            full_name=body.full_name,
            password=body.password,
            role=body.role,
        )
    except UserAlreadyExists as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="User already exists"
        ) from exc
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
    )


@router.get("", response_model=list[UserResponse], summary="List users (admin only)")
async def list_users(
    _admin: CurrentUser = Depends(require_roles(Role.admin)),
    service: UserService = Depends(get_user_service),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[UserResponse]:
    users = await service.list_users(limit=limit, offset=offset)
    return [
        UserResponse(
            id=u.id, email=u.email, full_name=u.full_name, role=u.role, is_active=u.is_active
        )
        for u in users
    ]
