"""IfcOpenShell parser adapter (IfcParserPort) — server-side extraction (ADR-004).

Extracts instance-level base quantities and normalizes length-derived quantities to SI
metres using the model's unit scale. Geometric derivation of *missing* quantities (via
the geometry engine) is a documented future enhancement; .ifczip is not yet supported.
"""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path
from typing import Any

from boq.domain.takeoff import (
    ParsedElement,
    ParsedModel,
    ParsedQuantity,
    QuantityKind,
    QuantitySource,
)

# IfcQuantity* class -> (kind, value attribute, length-power for unit scaling)
_QUANTITY_MAP: dict[str, tuple[QuantityKind, str, int]] = {
    "IfcQuantityLength": (QuantityKind.length, "LengthValue", 1),
    "IfcQuantityArea": (QuantityKind.area, "AreaValue", 2),
    "IfcQuantityVolume": (QuantityKind.volume, "VolumeValue", 3),
    "IfcQuantityCount": (QuantityKind.count, "CountValue", 0),
    "IfcQuantityWeight": (QuantityKind.weight, "WeightValue", 0),
}

_UNIT_BY_KIND: dict[QuantityKind, str] = {
    QuantityKind.length: "m",
    QuantityKind.area: "m2",
    QuantityKind.volume: "m3",
    QuantityKind.count: "count",
    QuantityKind.weight: "kg",
}

# Feature elements (IfcOpeningElement = the void cut for a door/window) and virtual elements are
# not physical work items — exclude them so the takeoff/BOQ carries no phantom quantities.
_EXCLUDED_ELEMENT_TYPES = ("IfcFeatureElement", "IfcVirtualElement")


def _clean_psets(psets: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for set_name, props in psets.items():
        if isinstance(props, dict):
            cleaned[set_name] = {k: v for k, v in props.items() if k != "id"}
        else:
            cleaned[set_name] = props
    return cleaned


def _predefined_type(element: Any) -> str | None:
    value = getattr(element, "PredefinedType", None)
    return str(value) if value is not None else None


class IfcOpenShellParser:
    async def parse(self, data: bytes) -> ParsedModel:
        return await asyncio.to_thread(self._parse_sync, data)

    def _parse_sync(self, data: bytes) -> ParsedModel:
        import ifcopenshell
        import ifcopenshell.util.element as ifc_element
        import ifcopenshell.util.unit as ifc_unit

        with tempfile.NamedTemporaryFile(suffix=".ifc", delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        try:
            model = ifcopenshell.open(tmp_path)
        finally:
            Path(tmp_path).unlink(missing_ok=True)

        try:
            scale = float(ifc_unit.calculate_unit_scale(model))
        except Exception:
            scale = 1.0

        schema = str(getattr(model, "schema", "UNKNOWN") or "UNKNOWN")
        elements = [
            self._parse_element(element, ifc_element, scale)
            for element in model.by_type("IfcElement")
            if not any(element.is_a(t) for t in _EXCLUDED_ELEMENT_TYPES)
        ]
        return ParsedModel(ifc_schema=schema, elements=elements)

    def _parse_element(self, element: Any, ifc_element: Any, scale: float) -> ParsedElement:
        storey: str | None = None
        try:
            container = ifc_element.get_container(element)
            if container is not None and container.is_a("IfcBuildingStorey"):
                storey = container.Name
        except Exception:
            storey = None

        material: str | None = None
        try:
            mat = ifc_element.get_material(element)
            material = getattr(mat, "Name", None) if mat is not None else None
        except Exception:
            material = None

        try:
            psets = ifc_element.get_psets(element, psets_only=True)
        except Exception:
            psets = {}

        return ParsedElement(
            ifc_guid=str(element.GlobalId),
            ifc_type=element.is_a(),
            name=getattr(element, "Name", None),
            predefined_type=_predefined_type(element),
            storey=storey,
            material=material,
            properties=_clean_psets(psets),
            quantities=self._extract_quantities(element, scale),
        )

    def _extract_quantities(self, element: Any, scale: float) -> list[ParsedQuantity]:
        quantities: list[ParsedQuantity] = []
        for rel in getattr(element, "IsDefinedBy", None) or []:
            if not rel.is_a("IfcRelDefinesByProperties"):
                continue
            pdef = rel.RelatingPropertyDefinition
            if pdef is None or not pdef.is_a("IfcElementQuantity"):
                continue
            for quantity in pdef.Quantities or []:
                mapping = _QUANTITY_MAP.get(quantity.is_a())
                if mapping is None:
                    continue
                kind, value_attr, power = mapping
                raw = getattr(quantity, value_attr, None)
                if raw is None:
                    continue
                value = float(raw) * (scale**power if power else 1.0)
                quantities.append(
                    ParsedQuantity(
                        kind=kind,
                        name=str(quantity.Name),
                        value=value,
                        unit=_UNIT_BY_KIND[kind],
                        source=QuantitySource.ifc_base_quantity,
                    )
                )
        return quantities
