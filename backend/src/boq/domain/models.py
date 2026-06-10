"""IFC models bounded context — model versions, status lifecycle, and errors."""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


class IfcSchema(enum.StrEnum):
    ifc2x3 = "IFC2X3"
    ifc4 = "IFC4"
    ifc4x3 = "IFC4X3"
    unknown = "UNKNOWN"


class ModelStatus(enum.StrEnum):
    uploaded = "uploaded"
    parsing = "parsing"
    ready = "ready"
    failed = "failed"


@dataclass(slots=True)
class ModelVersion:
    id: UUID
    project_id: UUID
    version_no: int
    original_filename: str
    storage_key: str
    file_sha256: str
    size_bytes: int
    status: ModelStatus = ModelStatus.uploaded
    ifc_schema: IfcSchema = IfcSchema.unknown
    element_count: int = 0
    parse_error: str | None = None
    parse_started_at: datetime | None = None
    parse_finished_at: datetime | None = None


class ModelError(Exception):
    pass


class ModelNotFound(ModelError):
    pass


class InvalidIfcFile(ModelError):
    pass
