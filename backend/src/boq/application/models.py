"""IFC model upload use case, repository port, storage port, and task-queue port."""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from typing import Protocol
from uuid import UUID, uuid4

from boq.application.projects import ProjectRepository
from boq.domain.models import IfcSchema, InvalidIfcFile, ModelStatus, ModelVersion
from boq.domain.projects import ProjectNotFound

_IFC_SPF_HEADER = b"ISO-10303-21"


class StoragePort(Protocol):
    async def save(self, key: str, data: bytes) -> None: ...

    async def read(self, key: str) -> bytes: ...

    async def delete(self, key: str) -> None: ...

    async def exists(self, key: str) -> bool: ...


class TaskQueuePort(Protocol):
    async def enqueue_parse(self, model_version_id: UUID) -> None: ...


class ModelVersionRepository(ABC):
    @abstractmethod
    async def get_for_org(self, *, org_id: UUID, model_version_id: UUID) -> ModelVersion | None: ...

    @abstractmethod
    async def get_by_id(self, model_version_id: UUID) -> ModelVersion | None: ...

    @abstractmethod
    async def list_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[ModelVersion]: ...

    @abstractmethod
    async def next_version_no(self, project_id: UUID) -> int: ...

    @abstractmethod
    async def add(self, model_version: ModelVersion, *, actor_id: UUID) -> ModelVersion: ...

    @abstractmethod
    async def mark_parsing(self, model_version_id: UUID) -> None: ...

    @abstractmethod
    async def mark_ready(
        self, model_version_id: UUID, *, ifc_schema: str, element_count: int
    ) -> None: ...

    @abstractmethod
    async def mark_failed(self, model_version_id: UUID, *, error: str) -> None: ...


class ModelUploadService:
    """Validates, stores, records, and enqueues an uploaded IFC model."""

    def __init__(
        self,
        *,
        models: ModelVersionRepository,
        projects: ProjectRepository,
        storage: StoragePort,
        queue: TaskQueuePort,
    ) -> None:
        self._models = models
        self._projects = projects
        self._storage = storage
        self._queue = queue

    async def upload(
        self, *, org_id: UUID, project_id: UUID, filename: str, data: bytes, actor_id: UUID
    ) -> ModelVersion:
        if await self._projects.get(org_id=org_id, project_id=project_id) is None:
            raise ProjectNotFound
        if not filename.lower().endswith(".ifc"):
            raise InvalidIfcFile("Only .ifc (IFC-SPF) files are supported")
        if _IFC_SPF_HEADER not in data[:64]:
            raise InvalidIfcFile("Not a valid IFC-SPF file (missing ISO-10303-21 header)")

        version_no = await self._models.next_version_no(project_id)
        storage_key = f"projects/{project_id}/models/{uuid4().hex}.ifc"
        await self._storage.save(storage_key, data)

        model_version = ModelVersion(
            id=uuid4(),
            project_id=project_id,
            version_no=version_no,
            original_filename=filename,
            storage_key=storage_key,
            file_sha256=hashlib.sha256(data).hexdigest(),
            size_bytes=len(data),
            status=ModelStatus.uploaded,
            ifc_schema=IfcSchema.unknown,
        )
        model_version = await self._models.add(model_version, actor_id=actor_id)
        await self._queue.enqueue_parse(model_version.id)
        return model_version
