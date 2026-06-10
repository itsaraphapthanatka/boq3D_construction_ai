"""Pricing use cases: rate-card library CRUD (create, list, items upsert/update/delete).

Applying a rate card to a BOQ lives in ``BoqService`` (it mutates the BOQ document and must
respect the finalize/optimistic-lock/audit rules); this service owns the library itself.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from boq.domain.pricing import RateCard, RateCardItem, RateCardItemNotFound, RateCardNotFound


@dataclass(slots=True)
class RateCardDraft:
    name: str
    currency: str
    version: str
    source: str | None = None


@dataclass(slots=True)
class RateLineDraft:
    classification_code: str
    unit: str | None = None
    rate: float = 0.0
    labor: float = 0.0
    material: float = 0.0
    equipment: float = 0.0
    description: str | None = None

    @property
    def total(self) -> float:
        """Built-up total when any L/M/E component is given; otherwise the flat ``rate``."""
        components = self.labor + self.material + self.equipment
        return components if components > 0 else self.rate


class RateCardRepository(ABC):
    @abstractmethod
    async def create(self, *, org_id: UUID, draft: RateCardDraft, actor_id: UUID) -> RateCard: ...

    @abstractmethod
    async def get_for_org(self, *, org_id: UUID, rate_card_id: UUID) -> RateCard | None: ...

    @abstractmethod
    async def list_for_org(self, *, org_id: UUID) -> list[RateCard]: ...

    @abstractmethod
    async def list_items(self, rate_card_id: UUID) -> list[RateCardItem]: ...

    @abstractmethod
    async def upsert_items(
        self, *, rate_card_id: UUID, lines: list[RateLineDraft]
    ) -> list[RateCardItem]:
        """Insert each line, or update the rate/description of an existing (code, unit)."""

    @abstractmethod
    async def get_item(self, *, rate_card_id: UUID, item_id: UUID) -> RateCardItem | None: ...

    @abstractmethod
    async def update_item(self, item: RateCardItem) -> RateCardItem: ...

    @abstractmethod
    async def delete_item(self, *, rate_card_id: UUID, item_id: UUID) -> bool: ...


class PricingService:
    def __init__(self, *, rate_cards: RateCardRepository) -> None:
        self._rate_cards = rate_cards

    async def create_card(
        self, *, org_id: UUID, draft: RateCardDraft, actor_id: UUID
    ) -> RateCard:
        return await self._rate_cards.create(org_id=org_id, draft=draft, actor_id=actor_id)

    async def list_cards(self, *, org_id: UUID) -> list[RateCard]:
        return await self._rate_cards.list_for_org(org_id=org_id)

    async def get_card(self, *, org_id: UUID, rate_card_id: UUID) -> RateCard:
        card = await self._rate_cards.get_for_org(org_id=org_id, rate_card_id=rate_card_id)
        if card is None:
            raise RateCardNotFound
        return card

    async def list_items(self, *, org_id: UUID, rate_card_id: UUID) -> list[RateCardItem]:
        await self.get_card(org_id=org_id, rate_card_id=rate_card_id)
        return await self._rate_cards.list_items(rate_card_id)

    async def add_items(
        self, *, org_id: UUID, rate_card_id: UUID, lines: list[RateLineDraft]
    ) -> list[RateCardItem]:
        await self.get_card(org_id=org_id, rate_card_id=rate_card_id)
        return await self._rate_cards.upsert_items(rate_card_id=rate_card_id, lines=lines)

    async def update_item(
        self,
        *,
        org_id: UUID,
        rate_card_id: UUID,
        item_id: UUID,
        rate: float | None = None,
        labor: float | None = None,
        material: float | None = None,
        equipment: float | None = None,
        description: str | None = None,
    ) -> RateCardItem:
        await self.get_card(org_id=org_id, rate_card_id=rate_card_id)
        item = await self._rate_cards.get_item(rate_card_id=rate_card_id, item_id=item_id)
        if item is None:
            raise RateCardItemNotFound
        if labor is not None:
            item.labor = labor
        if material is not None:
            item.material = material
        if equipment is not None:
            item.equipment = equipment
        components = item.labor + item.material + item.equipment
        if components > 0:
            item.rate = components  # built-up total stays consistent with its components
        elif rate is not None:
            item.rate = rate
        if description is not None:
            item.description = description
        return await self._rate_cards.update_item(item)

    async def delete_item(self, *, org_id: UUID, rate_card_id: UUID, item_id: UUID) -> None:
        await self.get_card(org_id=org_id, rate_card_id=rate_card_id)
        if not await self._rate_cards.delete_item(rate_card_id=rate_card_id, item_id=item_id):
            raise RateCardItemNotFound
