"""Derive IfcElementQuantity (QTO) data from geometry for an IFC file that lacks it.

FreeCAD's CoordinationView export ships geometry only — no BaseQuantities — so the
platform's takeoff (which reads IfcElementQuantity, see backend ifc.py) finds nothing.
This computes lengths/areas/volumes with ifcopenshell's geometry kernel (SI metres,
matching this file's METRE length unit) and attaches standard Qto_* sets, so the
enriched file parses into element_quantity rows and rolls up into BOQ items.

Measurement rules (kept deliberately conservative for a demo dataset):
  walls         Length, NetSideArea, NetVolume (mesh volume when watertight, else
                side-area × bbox thickness capped at 0.4 m — L-shaped plans make
                min(x,y) an arm length, not a thickness)
  curtain walls Length + NetSideArea only (area-measured trade; no volume)
  slabs         NetArea + NetVolume (thickness capped at 0.3 m for non-flat "slabs")
  beams/columns Length + NetVolume
  doors/windows Count only — this file's W/H attributes are in mm despite the METRE
                unit (FreeCAD quirk) and their geometry spans the host wall, so no
                trustworthy per-unit area exists; count is the standard measure anyway
  stairs        Count

Usage (inside the api/worker image): python enrich_qto.py <in.ifc> <out.ifc>
"""
import math
import sys

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.shape as S

src, dst = sys.argv[1], sys.argv[2]
m = ifcopenshell.open(src)
oh = (m.by_type("IfcOwnerHistory") or [None])[0]
settings = ifcopenshell.geom.settings()  # defaults: SI metres

# Tessellate the whole model ONCE, extracting SCALARS (bbox dims, mesh volume)
# immediately per element. The geometry handle returned by it.get() is only valid
# until it.next() — storing handles (or create_shape results) and reading them later
# yields another element's buffer or freed memory (nondeterministic garbage values).
_MEASURES = {}  # guid -> (x, y, z, mesh_volume | None)

it = ifcopenshell.geom.iterator(settings, m, 1)
if it.initialize():
    while True:
        shape = it.get()
        g = shape.geometry
        try:
            x, y, z = S.get_x(g), S.get_y(g), S.get_z(g)
        except Exception:
            x = y = z = float("nan")
        try:
            vol = S.get_volume(g)
        except Exception:
            vol = None
        _MEASURES[shape.guid] = (x, y, z, vol)
        if not it.next():
            break
print(f"geometry index: {len(_MEASURES)} shapes")


def measures_of(el):
    """(x, y, z, mesh_volume|None) for el, or None if untessellated/implausible.

    Degenerate meshes can yield finite garbage magnitudes, not just NaN/inf —
    bound by physical plausibility (no building dimension reaches 1000 m)."""
    rec = _MEASURES.get(el.GlobalId)
    if rec is None:
        return None
    x, y, z, vol = rec
    if not all(math.isfinite(v) and 0 < v < 1000.0 for v in (x, y, z)):
        return None
    if vol is not None and not (math.isfinite(vol) and 0 < vol <= x * y * z * 1.05):
        vol = None  # open/degenerate mesh: volume untrustworthy, caller falls back
    return x, y, z, vol


def attach(el, set_name, quants):
    q = m.create_entity(
        "IfcElementQuantity",
        GlobalId=ifcopenshell.guid.new(), OwnerHistory=oh, Name=set_name, Quantities=quants,
    )
    m.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=ifcopenshell.guid.new(), OwnerHistory=oh, RelatedObjects=[el], RelatingPropertyDefinition=q,
    )


def ql(n, v): return m.create_entity("IfcQuantityLength", Name=n, LengthValue=float(v))
def qa(n, v): return m.create_entity("IfcQuantityArea", Name=n, AreaValue=float(v))
def qv(n, v): return m.create_entity("IfcQuantityVolume", Name=n, VolumeValue=float(v))
def qc(n, v): return m.create_entity("IfcQuantityCount", Name=n, CountValue=float(v))


done, skipped = {}, 0

for el in m.by_type("IfcProduct"):
    cls = el.is_a()
    quants, set_name = [], None

    if cls in ("IfcWall", "IfcWallStandardCase"):
        rec = measures_of(el)
        if rec is None:
            skipped += 1
            continue
        x, y, z, mv = rec
        length, thickness = max(x, y), min(x, y, 0.4)
        side_area = length * z
        quants = [ql("Length", length), qa("NetSideArea", side_area),
                  qv("NetVolume", mv or side_area * thickness)]
        set_name = "Qto_WallBaseQuantities"

    elif cls == "IfcCurtainWall":
        rec = measures_of(el)
        if rec is None:
            skipped += 1
            continue
        x, y, z, _ = rec
        length = max(x, y)
        quants = [ql("Length", length), qa("NetSideArea", length * z)]
        set_name = "Qto_CurtainWallQuantities"

    elif cls == "IfcSlab":
        rec = measures_of(el)
        if rec is None:
            skipped += 1
            continue
        x, y, z, mv = rec
        footprint = x * y
        quants = [qa("NetArea", footprint), qv("NetVolume", mv or footprint * min(z, 0.3))]
        set_name = "Qto_SlabBaseQuantities"

    elif cls in ("IfcBeam", "IfcColumn", "IfcMember"):
        rec = measures_of(el)
        if rec is None:
            skipped += 1
            continue
        x, y, z, mv = rec
        quants = [ql("Length", max(x, y, z)), qv("NetVolume", mv or x * y * z)]
        set_name = f"Qto_{cls[3:]}BaseQuantities"

    elif cls in ("IfcDoor", "IfcWindow", "IfcStair", "IfcRailing"):
        quants = [qc("Count", 1)]
        set_name = f"Qto_{cls[3:]}BaseQuantities"

    if set_name and quants:
        attach(el, set_name, quants)
        done[cls] = done.get(cls, 0) + 1

m.write(dst)
print(f"enriched -> {dst}")
for k in sorted(done):
    print(f"  {k}: {done[k]}")
print(f"  (skipped, no usable geometry: {skipped})")
