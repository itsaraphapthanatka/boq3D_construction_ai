"""Classification use cases and repository port."""

from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from boq.domain.classification import (
    ClassificationCode,
    ClassificationMapping,
    ClassificationSystem,
    ClassificationSystemNotFound,
)


class ClassificationRepository(ABC):
    @abstractmethod
    async def get_system(
        self, *, system_id: UUID, org_id: UUID
    ) -> ClassificationSystem | None: ...

    @abstractmethod
    async def get_default_system(self, *, org_id: UUID) -> ClassificationSystem | None: ...

    @abstractmethod
    async def list_systems(self, *, org_id: UUID) -> list[ClassificationSystem]: ...

    @abstractmethod
    async def list_codes(self, system_id: UUID) -> list[ClassificationCode]: ...

    @abstractmethod
    async def list_mappings(self, system_id: UUID) -> list[ClassificationMapping]: ...


class ClassificationService:
    def __init__(self, *, classification: ClassificationRepository) -> None:
        self._repo = classification

    async def list_systems(self, *, org_id: UUID) -> list[ClassificationSystem]:
        return await self._repo.list_systems(org_id=org_id)

    async def list_codes(self, *, org_id: UUID, system_id: UUID) -> list[ClassificationCode]:
        if await self._repo.get_system(system_id=system_id, org_id=org_id) is None:
            raise ClassificationSystemNotFound
        return await self._repo.list_codes(system_id)
