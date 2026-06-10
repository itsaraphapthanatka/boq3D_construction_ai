"""Projects use cases and repository port."""

from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID, uuid4

from boq.domain.projects import (
    Project,
    ProjectCodeAlreadyExists,
    ProjectNotFound,
    ProjectStatus,
)


class ProjectRepository(ABC):
    @abstractmethod
    async def get(self, *, org_id: UUID, project_id: UUID) -> Project | None: ...

    @abstractmethod
    async def get_by_code(self, *, org_id: UUID, code: str) -> Project | None: ...

    @abstractmethod
    async def add(self, project: Project, *, actor_id: UUID) -> Project: ...

    @abstractmethod
    async def list(self, *, org_id: UUID, limit: int, offset: int) -> list[Project]: ...

    @abstractmethod
    async def update(self, project: Project, *, actor_id: UUID) -> Project: ...


class ProjectService:
    def __init__(self, *, projects: ProjectRepository) -> None:
        self._projects = projects

    async def create(
        self,
        *,
        org_id: UUID,
        code: str,
        name: str,
        description: str | None,
        currency: str,
        actor_id: UUID,
    ) -> Project:
        if await self._projects.get_by_code(org_id=org_id, code=code) is not None:
            raise ProjectCodeAlreadyExists
        project = Project(
            id=uuid4(),
            org_id=org_id,
            code=code,
            name=name,
            description=description,
            currency=currency,
            status=ProjectStatus.active,
        )
        return await self._projects.add(project, actor_id=actor_id)

    async def get(self, *, org_id: UUID, project_id: UUID) -> Project:
        project = await self._projects.get(org_id=org_id, project_id=project_id)
        if project is None:
            raise ProjectNotFound
        return project

    async def list(self, *, org_id: UUID, limit: int, offset: int) -> list[Project]:
        return await self._projects.list(org_id=org_id, limit=limit, offset=offset)

    async def update(
        self,
        *,
        org_id: UUID,
        project_id: UUID,
        actor_id: UUID,
        name: str | None = None,
        description: str | None = None,
        status: ProjectStatus | None = None,
    ) -> Project:
        project = await self.get(org_id=org_id, project_id=project_id)
        if name is not None:
            project.name = name
        if description is not None:
            project.description = description
        if status is not None:
            project.status = status
        return await self._projects.update(project, actor_id=actor_id)
