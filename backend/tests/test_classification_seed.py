from __future__ import annotations

from uuid import uuid4

from sqlalchemy import delete

from boq.infrastructure.classification import (
    ClassificationMappingModel,
    SqlAlchemyClassificationRepository,
    seed_classification,
)
from boq.infrastructure.db.session import Database


async def test_seed_is_idempotent_and_additive(database: Database) -> None:
    await seed_classification(database)
    org_id = uuid4()

    async with database.sessionmaker() as session:
        system = await SqlAlchemyClassificationRepository(session).get_default_system(org_id=org_id)
        assert system is not None
        system_id = system.id
        # Simulate an older seed missing a mapping, then re-seed (exercises the additive path).
        await session.execute(
            delete(ClassificationMappingModel).where(
                ClassificationMappingModel.ifc_type == "IfcMember"
            )
        )
        await session.commit()

    await seed_classification(database)  # must re-insert IfcMember and not duplicate existing ones

    async with database.sessionmaker() as session:
        mappings = await SqlAlchemyClassificationRepository(session).list_mappings(system_id)
    types = [m.ifc_type for m in mappings]
    assert "IfcMember" in types  # additively restored
    assert "IfcRailing" in types
    assert types.count("IfcWall") == 1  # idempotent — no duplicates
