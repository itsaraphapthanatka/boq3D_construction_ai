from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from boq.domain.models import ModelStatus
from boq.domain.takeoff import QuantityKind
from boq.infrastructure.db.session import Database
from boq.infrastructure.ifc import IfcOpenShellParser
from boq.infrastructure.models import ModelVersionModel, SqlAlchemyModelVersionRepository
from boq.infrastructure.projects import ProjectModel
from boq.infrastructure.storage import LocalFileStorage
from boq.infrastructure.takeoff import SqlAlchemyElementRepository
from boq.infrastructure.tasks.worker import parse_model


async def test_parse_pipeline_persists_elements_and_quantities(
    database: Database, tmp_path: Path, sample_ifc_bytes: bytes
) -> None:
    storage = LocalFileStorage(tmp_path / "store")
    storage_key = f"projects/test/models/{uuid4().hex}.ifc"
    await storage.save(storage_key, sample_ifc_bytes)

    async with database.sessionmaker() as session:
        project = ProjectModel(
            id=uuid4(), org_id=uuid4(), code="P1", name="P", description=None, currency="USD"
        )
        session.add(project)
        await session.flush()
        model = ModelVersionModel(
            id=uuid4(),
            project_id=project.id,
            version_no=1,
            original_filename="m.ifc",
            storage_key=storage_key,
            file_sha256="0" * 64,
            size_bytes=len(sample_ifc_bytes),
        )
        session.add(model)
        await session.commit()
        model_version_id = model.id

    ctx = {"db": database, "storage": storage, "parser": IfcOpenShellParser()}
    await parse_model(ctx, str(model_version_id))

    async with database.sessionmaker() as session:
        result = await SqlAlchemyModelVersionRepository(session).get_by_id(model_version_id)
        assert result is not None
        assert result.status is ModelStatus.ready
        assert result.element_count == 2
        assert result.ifc_schema.value == "IFC4"

        elements = await SqlAlchemyElementRepository(session).list_for_model_version(
            model_version_id, limit=10, offset=0
        )
        assert {e.ifc_type for e in elements} == {"IfcWall", "IfcSlab"}
        wall = next(e for e in elements if e.ifc_type == "IfcWall")
        assert any(
            q.kind is QuantityKind.volume and abs(q.value - 1.5) < 1e-6 for q in wall.quantities
        )
