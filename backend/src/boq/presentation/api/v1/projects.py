"""Project management endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from boq.application.projects import ProjectService
from boq.domain.identity.entities import Role
from boq.domain.projects import Project, ProjectCodeAlreadyExists, ProjectNotFound
from boq.presentation.api.v1.schemas import (
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
)
from boq.presentation.dependencies import (
    CurrentUser,
    get_current_user,
    get_project_service,
    require_roles,
)

router = APIRouter(prefix="/projects", tags=["projects"])


def _response(project: Project) -> ProjectResponse:
    return ProjectResponse(
        id=project.id,
        code=project.code,
        name=project.name,
        description=project.description,
        currency=project.currency,
        status=project.status,
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: ProjectCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: ProjectService = Depends(get_project_service),
) -> ProjectResponse:
    try:
        project = await service.create(
            org_id=user.org_id,
            code=body.code,
            name=body.name,
            description=body.description,
            currency=body.currency,
            actor_id=user.id,
        )
    except ProjectCodeAlreadyExists as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Project code already exists"
        ) from exc
    return _response(project)


@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    user: CurrentUser = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[ProjectResponse]:
    projects = await service.list(org_id=user.org_id, limit=limit, offset=offset)
    return [_response(p) for p in projects]


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> ProjectResponse:
    try:
        project = await service.get(org_id=user.org_id, project_id=project_id)
    except ProjectNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        ) from exc
    return _response(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    body: ProjectUpdateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: ProjectService = Depends(get_project_service),
) -> ProjectResponse:
    try:
        project = await service.update(
            org_id=user.org_id,
            project_id=project_id,
            actor_id=user.id,
            name=body.name,
            description=body.description,
            status=body.status,
        )
    except ProjectNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        ) from exc
    return _response(project)
