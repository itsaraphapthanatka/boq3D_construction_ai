"""IFC model upload, status, and element listing endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status

from boq.application.models import (
    ModelUploadService,
    ModelVersionRepository,
    StoragePort,
    TaskQueuePort,
)
from boq.application.takeoff import ElementRepository
from boq.core.config import Settings
from boq.domain.identity.entities import Role
from boq.domain.models import InvalidIfcFile, ModelVersion
from boq.domain.projects import ProjectNotFound
from boq.domain.takeoff import Element
from boq.presentation.api.v1.schemas import (
    ElementPage,
    ElementResponse,
    ModelVersionResponse,
    QuantityResponse,
)
from boq.presentation.dependencies import (
    CurrentUser,
    get_current_user,
    get_element_repository,
    get_model_repository,
    get_model_upload_service,
    get_settings_dep,
    get_storage,
    get_task_queue,
    require_roles,
)

router = APIRouter(tags=["models"])


def _model_response(model: ModelVersion) -> ModelVersionResponse:
    return ModelVersionResponse(
        id=model.id,
        project_id=model.project_id,
        version_no=model.version_no,
        original_filename=model.original_filename,
        status=model.status,
        ifc_schema=model.ifc_schema,
        size_bytes=model.size_bytes,
        element_count=model.element_count,
        parse_error=model.parse_error,
        parse_started_at=model.parse_started_at,
        parse_finished_at=model.parse_finished_at,
    )


def _element_response(element: Element) -> ElementResponse:
    return ElementResponse(
        id=element.id,
        ifc_guid=element.ifc_guid,
        ifc_type=element.ifc_type,
        name=element.name,
        predefined_type=element.predefined_type,
        storey=element.storey,
        material=element.material,
        quantities=[
            QuantityResponse(kind=q.kind, name=q.name, value=q.value, unit=q.unit, source=q.source)
            for q in element.quantities
        ],
    )


@router.post(
    "/projects/{project_id}/models",
    response_model=ModelVersionResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload an IFC model (enqueues async parsing)",
)
async def upload_model(
    project_id: UUID,
    file: UploadFile = File(...),
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: ModelUploadService = Depends(get_model_upload_service),
    settings: Settings = Depends(get_settings_dep),
) -> ModelVersionResponse:
    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="IFC file too large"
        )
    try:
        model = await service.upload(
            org_id=user.org_id,
            project_id=project_id,
            filename=file.filename or "model.ifc",
            data=data,
            actor_id=user.id,
        )
    except ProjectNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        ) from exc
    except InvalidIfcFile as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return _model_response(model)


@router.get("/projects/{project_id}/models", response_model=list[ModelVersionResponse])
async def list_models(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    models: ModelVersionRepository = Depends(get_model_repository),
) -> list[ModelVersionResponse]:
    versions = await models.list_for_project(org_id=user.org_id, project_id=project_id)
    return [_model_response(m) for m in versions]


@router.get("/models/{model_version_id}", response_model=ModelVersionResponse)
async def get_model(
    model_version_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    models: ModelVersionRepository = Depends(get_model_repository),
) -> ModelVersionResponse:
    model = await models.get_for_org(org_id=user.org_id, model_version_id=model_version_id)
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    return _model_response(model)


@router.get(
    "/models/{model_version_id}/file",
    summary="Download the raw IFC file (for the in-browser 3D viewer)",
)
async def download_model_file(
    model_version_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    models: ModelVersionRepository = Depends(get_model_repository),
    storage: StoragePort = Depends(get_storage),
) -> Response:
    model = await models.get_for_org(org_id=user.org_id, model_version_id=model_version_id)
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    data = await storage.read(model.storage_key)
    return Response(
        content=data,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{model.original_filename}"'},
    )


@router.get("/models/{model_version_id}/elements", response_model=ElementPage)
async def list_elements(
    model_version_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    models: ModelVersionRepository = Depends(get_model_repository),
    elements: ElementRepository = Depends(get_element_repository),
    ifc_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> ElementPage:
    if await models.get_for_org(org_id=user.org_id, model_version_id=model_version_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    items = await elements.list_for_model_version(
        model_version_id, ifc_type=ifc_type, limit=limit, offset=offset
    )
    total = await elements.count_for_model_version(model_version_id, ifc_type=ifc_type)
    return ElementPage(
        items=[_element_response(e) for e in items], total=total, limit=limit, offset=offset
    )


@router.post(
    "/models/{model_version_id}/reparse",
    response_model=ModelVersionResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Re-enqueue parsing for a model version",
)
async def reparse_model(
    model_version_id: UUID,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    models: ModelVersionRepository = Depends(get_model_repository),
    queue: TaskQueuePort = Depends(get_task_queue),
) -> ModelVersionResponse:
    model = await models.get_for_org(org_id=user.org_id, model_version_id=model_version_id)
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    await queue.enqueue_parse(model.id)
    return _model_response(model)
