---
type: bim
summary: The takeoff pipeline reads IfcElementQuantity only — IFC files exported without BaseQuantities (e.g. FreeCAD CoordinationView) parse fine but yield an empty BOQ; geometry-derived enrichment is the workaround.
updated: 2026-06-11
tags:
  - ifc
  - quantity-takeoff
  - boq
  - freecad
  - ifcopenshell
---

# IFC Quantity Data Requirements

## What the pipeline needs

The takeoff parser (`backend/src/boq/infrastructure/ifc.py`) extracts quantities **only** from `IfcElementQuantity` property definitions (`IfcQuantityLength/Area/Volume/Count/Weight`), scaling by the file's length unit. Elements without these parse fine (geometry, psets, storey, material) but contribute **zero** quantity rows — and [[Quantity Takeoff]] → [[BOQ]] generation rolls up quantities by classification, so the resulting BOQ is **empty**.

Whether a file carries quantities is visible in its header `FILE_DESCRIPTION` MVD string:

| ViewDefinition | Quantities present? | Example seen |
|---|---|---|
| `QuantityTakeOffAddOnView` | yes | AC20-FZK-Haus.ifc (ArchiCAD) — 2,700+ qty rows |
| `CoordinationView` only | **no** | BIMExample-Site.ifc (FreeCAD/IfcOpenShell) — 0 qty rows |

## FreeCAD export quirks (observed 2026-06-11)

- CoordinationView export ships **no BaseQuantities** at all.
- `IfcDoor.OverallWidth/OverallHeight` are written in **millimetres although the file's unit is METRE** — do not trust these attributes for areas.
- Door/window solid geometry spans the host wall (world-placed sub-shapes), so bbox-derived per-unit areas are meaningless; doors/windows should be measured by **count** (the standard takeoff measure for those trades anyway).

## Workaround: geometry-derived enrichment

`deploy/enrich_ifc_qto.py` (run inside the api/worker image, which bundles ifcopenshell + its geometry kernel) tessellates the model once and attaches conservative `Qto_*` sets: walls (length / side area / volume), curtain walls (length / area — area-measured trade, no volume), slabs (area / volume), beams (length / volume), doors / windows / stairs (count). The enriched file is uploaded as a **new model version**; the unmodified original stays as v1 for provenance.

Used to build the **BIM-SITE demo project** (BIM Example Site): v1 = original (empty BOQ), v3 = enriched → 9-item BOQ, priced ฿1.95M direct / ฿2.43M with markup via a THB rate card.

> [!warning] ifcopenshell geometry handle lifetime
> The geometry returned by `iterator.get()` (and even `create_shape(...).geometry`) is only valid until the iterator advances / the shape object is released. Storing handles and reading them later returns another element's buffer or freed memory — which manifests as **nondeterministic** garbage values (e.g. 1e94 magnitudes) or every element reporting identical dims. Extract scalar measurements immediately inside the loop. Validate outputs by **physical plausibility bounds** (no building dimension reaches 1000 m), not just `isfinite`.

## Related Concepts

- [[Quantity Takeoff]]
- [[BOQ]]
- [[IFC]]
- [[Cost Estimation]]

## Related Entities

- [[IfcOpenShell]]
- [[FreeCAD]]

## Sources

- Session work 2026-06-11: BIM-SITE example project build (BIMExample-Site.ifc, FreeCAD 1.1 / IfcOpenShell 0.8.4 export); parser behaviour per `backend/src/boq/infrastructure/ifc.py`.
