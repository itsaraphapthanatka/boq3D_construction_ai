"""Takeoff use case (IFC parse → element/quantity extraction), parser + repo ports."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from boq.application.models import StoragePort
from boq.domain.models import ModelVersion
from boq.domain.takeoff import Element, ParsedElement, ParsedModel


class IfcParserPort(Protocol):
    async def parse(self, data: bytes) -> ParsedModel: ...


class ElementRepository(ABC):
    @abstractmethod
    async def delete_for_model_version(self, model_version_id: UUID) -> None: ...

    @abstractmethod
    async def bulk_add(
        self, model_version_id: UUID, elements: list[ParsedElement]
    ) -> int: ...

    @abstractmethod
    async def list_for_model_version(
        self,
        model_version_id: UUID,
        *,
        ifc_type: str | None = None,
        limit: int,
        offset: int,
    ) -> list[Element]: ...

    @abstractmethod
    async def count_for_model_version(
        self, model_version_id: UUID, *, ifc_type: str | None = None
    ) -> int: ...

    @abstractmethod
    async def list_all_for_model_version(self, model_version_id: UUID) -> list[Element]: ...


@dataclass(slots=True)
class ParseResult:
    ifc_schema: str
    element_count: int


class ParseModelService:
    """Reads a stored IFC, extracts elements + quantities, and persists them.

    Status transitions and the unit-of-work (commit) are owned by the caller (the
    Arq worker), keeping this use case free of session/transaction concerns.
    """

    def __init__(
        self, *, elements: ElementRepository, storage: StoragePort, parser: IfcParserPort
    ) -> None:
        self._elements = elements
        self._storage = storage
        self._parser = parser

    async def parse(self, model_version: ModelVersion) -> ParseResult:
        data = await self._storage.read(model_version.storage_key)
        parsed = await self._parser.parse(data)
        await self._elements.delete_for_model_version(model_version.id)
        count = await self._elements.bulk_add(model_version.id, parsed.elements)
        return ParseResult(ifc_schema=parsed.ifc_schema, element_count=count)
