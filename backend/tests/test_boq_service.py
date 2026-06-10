from __future__ import annotations

import io
from pathlib import Path
from uuid import uuid4

import openpyxl
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.boq import BoqService
from boq.domain.boq import BoqAlreadyFinalized, BoqNotFound, BoqStatus, StaleBoqItem
from boq.domain.takeoff import QuantityKind
from boq.infrastructure.boq import (
    AuditLogModel,
    BoqItemModel,
    SqlAlchemyAuditLogRepository,
    SqlAlchemyBoqItemRepository,
    SqlAlchemyBoqRepository,
)
from boq.infrastructure.classification import (
    SqlAlchemyClassificationRepository,
    seed_classification,
)
from boq.infrastructure.db.session import Database
from boq.infrastructure.export import BoqExporter
from boq.infrastructure.ifc import IfcOpenShellParser
from boq.infrastructure.models import ModelVersionModel, SqlAlchemyModelVersionRepository
from boq.infrastructure.pricing import SqlAlchemyRateCardRepository
from boq.infrastructure.projects import ProjectModel, SqlAlchemyProjectRepository
from boq.infrastructure.storage import LocalFileStorage
from boq.infrastructure.takeoff import SqlAlchemyElementRepository
from boq.infrastructure.tasks.worker import parse_model


def _service(session: AsyncSession) -> BoqService:
    return BoqService(
        boqs=SqlAlchemyBoqRepository(session),
        items=SqlAlchemyBoqItemRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
        projects=SqlAlchemyProjectRepository(session),
        models=SqlAlchemyModelVersionRepository(session),
        elements=SqlAlchemyElementRepository(session),
        classification=SqlAlchemyClassificationRepository(session),
        rate_cards=SqlAlchemyRateCardRepository(session),
    )


async def test_boq_generation_override_audit_finalize_export(
    database: Database, tmp_path: Path, sample_ifc_bytes: bytes
) -> None:
    await seed_classification(database)
    storage = LocalFileStorage(tmp_path / "store")
    storage_key = f"projects/test/models/{uuid4().hex}.ifc"
    await storage.save(storage_key, sample_ifc_bytes)

    org_id = uuid4()
    actor_id = uuid4()
    async with database.sessionmaker() as session:
        project = ProjectModel(
            id=uuid4(), org_id=org_id, code="P1", name="P", description=None, currency="USD"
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
        project_id, model_version_id = project.id, model.id

    # Parse to populate elements + quantities.
    await parse_model(
        {"db": database, "storage": storage, "parser": IfcOpenShellParser()}, str(model_version_id)
    )

    async with database.sessionmaker() as session:
        system = await SqlAlchemyClassificationRepository(session).get_default_system(org_id=org_id)
        assert system is not None
        system_id = system.id

    # Generate.
    async with database.sessionmaker() as session:
        boq = await _service(session).generate(
            org_id=org_id,
            project_id=project_id,
            model_version_id=model_version_id,
            classification_system_id=system_id,
            name="BOQ-1",
            actor_id=actor_id,
        )
        await session.commit()
        boq_id = boq.id
    assert boq.item_count >= 3  # B2010 volume + B2010 area + B1010 volume

    # Items: wall→B2010, slab→B1010; wall volume == 1.5, slab volume == 10.0.
    async with database.sessionmaker() as session:
        items = await _service(session).list_items(
            org_id=org_id, boq_id=boq_id, limit=100, offset=0
        )
    by_code = {(i.classification_code, i.quantity_kind) for i in items}
    assert ("B2010", QuantityKind.volume) in by_code
    assert ("B1010", QuantityKind.volume) in by_code
    wall_volume = next(
        i
        for i in items
        if i.classification_code == "B2010" and i.quantity_kind is QuantityKind.volume
    )
    assert abs(wall_volume.quantity - 1.5) < 1e-6
    assert wall_volume.source_quantity == wall_volume.quantity
    target = items[0]

    # Override (with audit + optimistic lock).
    async with database.sessionmaker() as session:
        updated = await _service(session).override_item(
            org_id=org_id,
            boq_id=boq_id,
            item_id=target.id,
            actor_id=actor_id,
            row_version=target.row_version,
            override_reason="surveyor adjustment",
            quantity=99.0,
            rate=2.0,
        )
        await session.commit()
    assert updated.is_overridden is True
    assert abs(updated.quantity - 99.0) < 1e-6
    assert abs((updated.amount or 0.0) - 198.0) < 1e-6
    assert updated.row_version == target.row_version + 1

    # An audit row was recorded.
    async with database.sessionmaker() as session:
        rows = (
            await session.execute(select(AuditLogModel).where(AuditLogModel.entity_id == target.id))
        ).scalars().all()
    assert any(r.action == "boq_item.override" for r in rows)

    # Stale row_version is rejected.
    async with database.sessionmaker() as session:
        with pytest.raises(StaleBoqItem):
            await _service(session).override_item(
                org_id=org_id,
                boq_id=boq_id,
                item_id=target.id,
                actor_id=actor_id,
                row_version=target.row_version,  # stale now
                override_reason="again",
            )

    # Finalize, then overrides are rejected.
    async with database.sessionmaker() as session:
        finalized = await _service(session).finalize(
            org_id=org_id, boq_id=boq_id, actor_id=actor_id
        )
        await session.commit()
    assert finalized.status is BoqStatus.final

    async with database.sessionmaker() as session:
        with pytest.raises(BoqAlreadyFinalized):
            await _service(session).override_item(
                org_id=org_id,
                boq_id=boq_id,
                item_id=target.id,
                actor_id=actor_id,
                row_version=target.row_version + 1,
                override_reason="late",
                quantity=1.0,
            )

    # Export to CSV + XLSX.
    async with database.sessionmaker() as session:
        service = _service(session)
        export_boq = await service.get(org_id=org_id, boq_id=boq_id)
        export_items = await service.list_items(org_id=org_id, boq_id=boq_id, limit=1000, offset=0)
    exporter = BoqExporter()
    csv_bytes = exporter.to_csv(export_boq, export_items)
    assert b"Code" in csv_bytes and b"B2010" in csv_bytes
    workbook = openpyxl.load_workbook(io.BytesIO(exporter.to_xlsx(export_boq, export_items)))
    assert workbook.active is not None
    assert workbook.active.max_row > 4  # header rows + at least one item

    # Delete removes the (finalized) BOQ + its items and records an audit row.
    async with database.sessionmaker() as session:
        await _service(session).delete_boq(org_id=org_id, boq_id=boq_id, actor_id=actor_id)
        await session.commit()
    async with database.sessionmaker() as session:
        with pytest.raises(BoqNotFound):
            await _service(session).get(org_id=org_id, boq_id=boq_id)
        remaining_items = (
            (await session.execute(select(BoqItemModel).where(BoqItemModel.boq_id == boq_id)))
            .scalars()
            .all()
        )
        assert remaining_items == []
        delete_audits = (
            (
                await session.execute(
                    select(AuditLogModel).where(
                        AuditLogModel.entity_id == boq_id,
                        AuditLogModel.action == "boq.delete",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(delete_audits) == 1
