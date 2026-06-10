"""Projects bounded context — domain entities and errors."""

from __future__ import annotations

import enum
from dataclasses import dataclass
from uuid import UUID


class ProjectStatus(enum.StrEnum):
    active = "active"
    archived = "archived"


@dataclass(slots=True)
class Project:
    id: UUID
    org_id: UUID
    code: str
    name: str
    description: str | None
    currency: str
    status: ProjectStatus = ProjectStatus.active


class ProjectError(Exception):
    pass


class ProjectNotFound(ProjectError):
    pass


class ProjectCodeAlreadyExists(ProjectError):
    pass
