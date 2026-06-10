from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import boq.infrastructure.cost_control  # noqa: F401 — register tables on Base.metadata
import boq.infrastructure.identity.models  # noqa: F401
import boq.infrastructure.inventory  # noqa: F401
import boq.infrastructure.models  # noqa: F401
import boq.infrastructure.procurement  # noqa: F401
import boq.infrastructure.projects  # noqa: F401
import boq.infrastructure.takeoff  # noqa: F401
import boq.infrastructure.twin  # noqa: F401
from boq.core.config import get_settings
from boq.infrastructure.db.base import Base
from boq.infrastructure.db.session import Database
from boq.main import create_app

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "admin-password-123"


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[TestClient]:
    monkeypatch.setenv("BOQ_DATABASE_URL", "sqlite+aiosqlite://")
    monkeypatch.setenv("BOQ_ENVIRONMENT", "test")
    monkeypatch.setenv("BOQ_JWT_SECRET", "test-secret-key-0123456789-abcdefghij-XYZ")
    monkeypatch.setenv("BOQ_STORAGE_LOCAL_PATH", str(tmp_path / "ifc-storage"))
    monkeypatch.setenv("BOQ_BOOTSTRAP_ADMIN_EMAIL", ADMIN_EMAIL)
    monkeypatch.setenv("BOQ_BOOTSTRAP_ADMIN_PASSWORD", ADMIN_PASSWORD)
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


@pytest.fixture
def admin_credentials() -> tuple[str, str]:
    return ADMIN_EMAIL, ADMIN_PASSWORD


@pytest.fixture
async def database() -> AsyncIterator[Database]:
    db = Database("sqlite+aiosqlite://")
    async with db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield db
    await db.dispose()


@pytest.fixture
def sample_ifc_bytes() -> bytes:
    """A minimal in-memory IFC4 model: a wall and a slab, each with base quantities."""
    import ifcopenshell

    model = ifcopenshell.file(schema="IFC4")
    length = model.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE")
    area = model.create_entity("IfcSIUnit", UnitType="AREAUNIT", Name="SQUARE_METRE")
    volume = model.create_entity("IfcSIUnit", UnitType="VOLUMEUNIT", Name="CUBIC_METRE")
    units = model.create_entity("IfcUnitAssignment", Units=[length, area, volume])
    model.create_entity(
        "IfcProject", GlobalId=ifcopenshell.guid.new(), Name="Test", UnitsInContext=units
    )

    wall = model.create_entity("IfcWall", GlobalId=ifcopenshell.guid.new(), Name="Wall-1")
    wall_qto = model.create_entity(
        "IfcElementQuantity",
        GlobalId=ifcopenshell.guid.new(),
        Name="Qto_WallBaseQuantities",
        Quantities=[
            model.create_entity("IfcQuantityVolume", Name="NetVolume", VolumeValue=1.5),
            model.create_entity("IfcQuantityArea", Name="NetSideArea", AreaValue=3.0),
        ],
    )
    model.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=ifcopenshell.guid.new(),
        RelatedObjects=[wall],
        RelatingPropertyDefinition=wall_qto,
    )

    slab = model.create_entity("IfcSlab", GlobalId=ifcopenshell.guid.new(), Name="Slab-1")
    slab_qto = model.create_entity(
        "IfcElementQuantity",
        GlobalId=ifcopenshell.guid.new(),
        Name="Qto_SlabBaseQuantities",
        Quantities=[model.create_entity("IfcQuantityVolume", Name="NetVolume", VolumeValue=10.0)],
    )
    model.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=ifcopenshell.guid.new(),
        RelatedObjects=[slab],
        RelatingPropertyDefinition=slab_qto,
    )
    return model.to_string().encode("utf-8")
