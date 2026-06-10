from __future__ import annotations

from boq.domain.takeoff import QuantityKind
from boq.infrastructure.ifc import IfcOpenShellParser


async def test_parser_extracts_elements_and_quantities(sample_ifc_bytes: bytes) -> None:
    parsed = await IfcOpenShellParser().parse(sample_ifc_bytes)

    assert parsed.ifc_schema == "IFC4"
    by_type = {e.ifc_type: e for e in parsed.elements}
    assert set(by_type) == {"IfcWall", "IfcSlab"}

    wall = by_type["IfcWall"]
    assert wall.name == "Wall-1"
    volumes = [q for q in wall.quantities if q.kind is QuantityKind.volume]
    assert len(volumes) == 1
    assert abs(volumes[0].value - 1.5) < 1e-6
    assert volumes[0].unit == "m3"

    areas = [q for q in wall.quantities if q.kind is QuantityKind.area]
    assert areas and abs(areas[0].value - 3.0) < 1e-6


async def test_parser_excludes_opening_and_feature_elements() -> None:
    import ifcopenshell

    model = ifcopenshell.file(schema="IFC4")
    length = model.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE")
    volume = model.create_entity("IfcSIUnit", UnitType="VOLUMEUNIT", Name="CUBIC_METRE")
    units = model.create_entity("IfcUnitAssignment", Units=[length, volume])
    model.create_entity(
        "IfcProject", GlobalId=ifcopenshell.guid.new(), Name="T", UnitsInContext=units
    )
    model.create_entity("IfcWall", GlobalId=ifcopenshell.guid.new(), Name="W")
    opening = model.create_entity(
        "IfcOpeningElement", GlobalId=ifcopenshell.guid.new(), Name="Hole"
    )
    qto = model.create_entity(
        "IfcElementQuantity",
        GlobalId=ifcopenshell.guid.new(),
        Name="Qto",
        Quantities=[model.create_entity("IfcQuantityVolume", Name="NetVolume", VolumeValue=2.0)],
    )
    model.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=ifcopenshell.guid.new(),
        RelatedObjects=[opening],
        RelatingPropertyDefinition=qto,
    )

    parsed = await IfcOpenShellParser().parse(model.to_string().encode("utf-8"))
    types = {e.ifc_type for e in parsed.elements}
    assert "IfcWall" in types
    assert "IfcOpeningElement" not in types  # voids are excluded from the takeoff
