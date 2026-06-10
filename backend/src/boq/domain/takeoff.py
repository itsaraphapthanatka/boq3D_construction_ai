"""Takeoff bounded context — elements, quantities, and parse value objects."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID


class QuantityKind(enum.StrEnum):
    length = "length"
    area = "area"
    volume = "volume"
    count = "count"  # type: ignore[assignment]  # member name shadows str.count under StrEnum
    weight = "weight"


class QuantitySource(enum.StrEnum):
    ifc_base_quantity = "ifc_base_quantity"
    derived = "derived"


@dataclass(slots=True)
class ElementQuantity:
    id: UUID
    element_id: UUID
    kind: QuantityKind
    name: str
    value: float
    unit: str
    source: QuantitySource


@dataclass(slots=True)
class Element:
    id: UUID
    model_version_id: UUID
    ifc_guid: str
    ifc_type: str
    name: str | None
    predefined_type: str | None
    storey: str | None
    material: str | None
    properties: dict[str, Any]
    quantities: list[ElementQuantity] = field(default_factory=list)


# --- Parser output contract (value objects returned by the IfcParserPort) ---


@dataclass(slots=True)
class ParsedQuantity:
    kind: QuantityKind
    name: str
    value: float
    unit: str
    source: QuantitySource = QuantitySource.ifc_base_quantity


@dataclass(slots=True)
class ParsedElement:
    ifc_guid: str
    ifc_type: str
    name: str | None
    predefined_type: str | None
    storey: str | None
    material: str | None
    properties: dict[str, Any]
    quantities: list[ParsedQuantity] = field(default_factory=list)


@dataclass(slots=True)
class ParsedModel:
    ifc_schema: str
    elements: list[ParsedElement] = field(default_factory=list)
