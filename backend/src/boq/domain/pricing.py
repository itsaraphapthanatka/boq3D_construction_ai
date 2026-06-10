"""Pricing bounded context — reusable rate cards and their unit rates.

A rate card is an org-level, named/versioned library of unit rates keyed by classification
code (optionally per unit). Applying a card to a BOQ *snapshots* the matched rates onto the
BOQ items (see [[ADR-013]] / ADR-015), so the bill stays self-contained and immune to later
rate-table edits.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from uuid import UUID


class RateCardStatus(enum.StrEnum):
    active = "active"
    archived = "archived"


@dataclass(slots=True)
class RateCard:
    id: UUID
    org_id: UUID
    name: str
    currency: str
    version: str
    status: RateCardStatus
    is_default: bool = False
    source: str | None = None
    item_count: int = 0


@dataclass(slots=True)
class RateCardItem:
    id: UUID
    rate_card_id: UUID
    classification_code: str
    unit: str | None
    rate: float  # total unit rate = labor + material + equipment (or a flat total if no breakdown)
    labor: float = 0.0
    material: float = 0.0
    equipment: float = 0.0
    description: str | None = None


class PricingError(Exception):
    pass


class RateCardNotFound(PricingError):
    pass


class RateCardItemNotFound(PricingError):
    pass


class RateCurrencyMismatch(PricingError):
    """The rate card's currency differs from the BOQ's currency."""
