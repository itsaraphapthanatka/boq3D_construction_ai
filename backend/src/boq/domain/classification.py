"""Classification bounded context — systems, codes, and IFC→code mappings."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


@dataclass(slots=True)
class ClassificationSystem:
    id: UUID
    org_id: UUID | None  # None = global/shared system
    name: str
    version: str
    is_default: bool


@dataclass(slots=True)
class ClassificationCode:
    id: UUID
    system_id: UUID
    code: str
    title: str
    parent_id: UUID | None = None


@dataclass(slots=True)
class ClassificationMapping:
    """Maps an IFC element type (optionally a predefined type) to a classification code."""

    id: UUID
    system_id: UUID
    ifc_type: str
    predefined_type: str | None
    classification_code_id: UUID
    priority: int


class ClassificationError(Exception):
    pass


class ClassificationSystemNotFound(ClassificationError):
    pass
