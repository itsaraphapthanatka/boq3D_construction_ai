from __future__ import annotations

from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.boq import BoqService
from boq.application.pricing import PricingService, RateCardDraft, RateLineDraft
from boq.domain.boq import BoqAlreadyFinalized
from boq.domain.pricing import RateCurrencyMismatch
from boq.domain.takeoff import QuantityKind
from boq.infrastructure.boq import (
    SqlAlchemyAuditLogRepository,
    SqlAlchemyBoqItemRepository,
    SqlAlchemyBoqRepository,
)
from boq.infrastructure.classification import (
    SqlAlchemyClassificationRepository,
    seed_classification,
)
from boq.infrastructure.db.session import Database
from boq.infrastructure.ifc import IfcOpenShellParser
from boq.infrastructure.models import ModelVersionModel, SqlAlchemyModelVersionRepository
from boq.infrastructure.pricing import SqlAlchemyRateCardRepository
from boq.infrastructure.projects import ProjectModel, SqlAlchemyProjectRepository
from boq.infrastructure.storage import LocalFileStorage
from boq.infrastructure.takeoff import SqlAlchemyElementRepository
from boq.infrastructure.tasks.worker import parse_model


def _boq_service(session: AsyncSession) -> BoqService:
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


def _pricing_service(session: AsyncSession) -> PricingService:
    return PricingService(rate_cards=SqlAlchemyRateCardRepository(session))


async def _seed_boq(
    database: Database, tmp_path: Path, sample_ifc_bytes: bytes, org_id: UUID, actor_id: UUID
) -> UUID:
    """Parse the sample IFC and generate a 3-item USD BOQ; return its id."""
    await seed_classification(database)
    storage = LocalFileStorage(tmp_path / "store")
    storage_key = f"projects/test/models/{uuid4().hex}.ifc"
    await storage.save(storage_key, sample_ifc_bytes)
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
    await parse_model(
        {"db": database, "storage": storage, "parser": IfcOpenShellParser()},
        str(model_version_id),
    )
    async with database.sessionmaker() as session:
        system = await SqlAlchemyClassificationRepository(session).get_default_system(org_id=org_id)
        assert system is not None
        system_id = system.id
    async with database.sessionmaker() as session:
        boq = await _boq_service(session).generate(
            org_id=org_id,
            project_id=project_id,
            model_version_id=model_version_id,
            classification_system_id=system_id,
            name="BOQ-1",
            actor_id=actor_id,
        )
        await session.commit()
        return boq.id


async def test_apply_rate_card_totals_markup_and_precedence(
    database: Database, tmp_path: Path, sample_ifc_bytes: bytes
) -> None:
    org_id, actor_id = uuid4(), uuid4()
    boq_id = await _seed_boq(database, tmp_path, sample_ifc_bytes, org_id, actor_id)

    # USD card, unit-agnostic rates: B2010 -> 100, B1010 -> 50.
    async with database.sessionmaker() as session:
        pricing = _pricing_service(session)
        card = await pricing.create_card(
            org_id=org_id,
            draft=RateCardDraft(name="Std", currency="USD", version="1.0"),
            actor_id=actor_id,
        )
        await pricing.add_items(
            org_id=org_id,
            rate_card_id=card.id,
            lines=[
                RateLineDraft(classification_code="B2010", unit=None, rate=100.0),
                RateLineDraft(classification_code="B1010", unit=None, rate=50.0),
            ],
        )
        await session.commit()
        card_id = card.id

    async with database.sessionmaker() as session:
        result = await _boq_service(session).apply_rate_card(
            org_id=org_id, boq_id=boq_id, rate_card_id=card_id, actor_id=actor_id
        )
        await session.commit()
    assert result.matched_items == 3
    assert result.total_items == 3

    # amount = quantity × rate; direct = 1.5*100 + 3.0*100 + 10.0*50 = 950.
    async with database.sessionmaker() as session:
        service = _boq_service(session)
        items = await service.list_items(org_id=org_id, boq_id=boq_id, limit=100, offset=0)
        totals = await service.totals(org_id=org_id, boq_id=boq_id)
    for item in items:
        expected_rate = 100.0 if item.classification_code == "B2010" else 50.0
        assert item.rate == expected_rate
        assert abs((item.amount or 0.0) - item.quantity * expected_rate) < 1e-6
    assert abs(totals.direct_total - 950.0) < 1e-6
    assert totals.priced_item_count == 3
    assert totals.unpriced_item_count == 0

    # Markup compounds: 950 → +10% = 1045 → +5% = 1097.25 → +8% = 1185.03.
    async with database.sessionmaker() as session:
        await _boq_service(session).set_markup(
            org_id=org_id,
            boq_id=boq_id,
            actor_id=actor_id,
            overhead_pct=5.0,
            profit_pct=8.0,
            contingency_pct=10.0,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        totals = await _boq_service(session).totals(org_id=org_id, boq_id=boq_id)
    assert abs(totals.contingency_amount - 95.0) < 1e-6
    assert abs(totals.grand_total - 1185.03) < 1e-6

    # Precedence: an exact (code, unit) line beats the unit-agnostic one.
    async with database.sessionmaker() as session:
        items = await _boq_service(session).list_items(
            org_id=org_id, boq_id=boq_id, limit=100, offset=0
        )
    b2010_vol = next(
        i
        for i in items
        if i.classification_code == "B2010" and i.quantity_kind is QuantityKind.volume
    )
    async with database.sessionmaker() as session:
        await _pricing_service(session).add_items(
            org_id=org_id,
            rate_card_id=card_id,
            lines=[RateLineDraft(classification_code="B2010", unit=b2010_vol.unit, rate=999.0)],
        )
        await session.commit()
    async with database.sessionmaker() as session:
        await _boq_service(session).apply_rate_card(
            org_id=org_id, boq_id=boq_id, rate_card_id=card_id, actor_id=actor_id
        )
        await session.commit()
    async with database.sessionmaker() as session:
        items = await _boq_service(session).list_items(
            org_id=org_id, boq_id=boq_id, limit=100, offset=0
        )
    repriced = next(i for i in items if i.id == b2010_vol.id)
    assert repriced.rate == 999.0
    other_b2010 = next(
        i for i in items if i.classification_code == "B2010" and i.id != b2010_vol.id
    )
    assert other_b2010.rate == 100.0  # different unit → still the wildcard rate


async def test_currency_mismatch_is_rejected(
    database: Database, tmp_path: Path, sample_ifc_bytes: bytes
) -> None:
    org_id, actor_id = uuid4(), uuid4()
    boq_id = await _seed_boq(database, tmp_path, sample_ifc_bytes, org_id, actor_id)
    async with database.sessionmaker() as session:
        card = await _pricing_service(session).create_card(
            org_id=org_id,
            draft=RateCardDraft(name="EUR card", currency="EUR", version="1.0"),
            actor_id=actor_id,
        )
        await session.commit()
        card_id = card.id
    async with database.sessionmaker() as session:
        with pytest.raises(RateCurrencyMismatch):
            await _boq_service(session).apply_rate_card(
                org_id=org_id, boq_id=boq_id, rate_card_id=card_id, actor_id=actor_id
            )


async def test_pricing_blocked_after_finalize(
    database: Database, tmp_path: Path, sample_ifc_bytes: bytes
) -> None:
    org_id, actor_id = uuid4(), uuid4()
    boq_id = await _seed_boq(database, tmp_path, sample_ifc_bytes, org_id, actor_id)
    async with database.sessionmaker() as session:
        card = await _pricing_service(session).create_card(
            org_id=org_id,
            draft=RateCardDraft(name="Std", currency="USD", version="1.0"),
            actor_id=actor_id,
        )
        await session.commit()
        card_id = card.id
    async with database.sessionmaker() as session:
        await _boq_service(session).finalize(org_id=org_id, boq_id=boq_id, actor_id=actor_id)
        await session.commit()
    async with database.sessionmaker() as session:
        with pytest.raises(BoqAlreadyFinalized):
            await _boq_service(session).set_markup(
                org_id=org_id,
                boq_id=boq_id,
                actor_id=actor_id,
                overhead_pct=5.0,
                profit_pct=0.0,
                contingency_pct=0.0,
            )
    async with database.sessionmaker() as session:
        with pytest.raises(BoqAlreadyFinalized):
            await _boq_service(session).apply_rate_card(
                org_id=org_id, boq_id=boq_id, rate_card_id=card_id, actor_id=actor_id
            )


async def test_rate_card_item_upsert(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        pricing = _pricing_service(session)
        card = await pricing.create_card(
            org_id=org_id,
            draft=RateCardDraft(name="Std", currency="USD", version="1.0"),
            actor_id=actor_id,
        )
        await session.commit()
        card_id = card.id
    # Add, then re-add the same (code, unit) — it updates rather than duplicating.
    async with database.sessionmaker() as session:
        await _pricing_service(session).add_items(
            org_id=org_id,
            rate_card_id=card_id,
            lines=[RateLineDraft(classification_code="B2010", unit="m3", rate=100.0)],
        )
        await session.commit()
    async with database.sessionmaker() as session:
        await _pricing_service(session).add_items(
            org_id=org_id,
            rate_card_id=card_id,
            lines=[RateLineDraft(classification_code="B2010", unit="m3", rate=250.0)],
        )
        await session.commit()
    async with database.sessionmaker() as session:
        items = await _pricing_service(session).list_items(org_id=org_id, rate_card_id=card_id)
    assert len(items) == 1
    assert items[0].rate == 250.0


async def test_built_up_rate_sums_components(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        card = await _pricing_service(session).create_card(
            org_id=org_id,
            draft=RateCardDraft(name="Built-up", currency="USD", version="1.0"),
            actor_id=actor_id,
        )
        await session.commit()
        card_id = card.id
    async with database.sessionmaker() as session:
        await _pricing_service(session).add_items(
            org_id=org_id,
            rate_card_id=card_id,
            lines=[
                # built-up: total = labor + material + equipment
                RateLineDraft(
                    classification_code="B2010", unit="m3", labor=40, material=65, equipment=15
                ),
                # flat: rate only, components stay 0 (backward compatible)
                RateLineDraft(classification_code="B1010", unit="m2", rate=80),
            ],
        )
        await session.commit()
    async with database.sessionmaker() as session:
        items = await _pricing_service(session).list_items(org_id=org_id, rate_card_id=card_id)
    by_code = {i.classification_code: i for i in items}
    built_up = by_code["B2010"]
    assert (built_up.labor, built_up.material, built_up.equipment) == (40, 65, 15)
    assert built_up.rate == 120  # 40 + 65 + 15
    flat = by_code["B1010"]
    assert flat.rate == 80
    assert (flat.labor, flat.material, flat.equipment) == (0, 0, 0)


async def test_apply_built_up_rate_rolls_up_lme(
    database: Database, tmp_path: Path, sample_ifc_bytes: bytes
) -> None:
    org_id, actor_id = uuid4(), uuid4()
    boq_id = await _seed_boq(database, tmp_path, sample_ifc_bytes, org_id, actor_id)

    # Built-up B2010 (L30 / M50 / E20 -> total 100); flat B1010 (50, no breakdown).
    async with database.sessionmaker() as session:
        pricing = _pricing_service(session)
        card = await pricing.create_card(
            org_id=org_id,
            draft=RateCardDraft(name="Built-up", currency="USD", version="1.0"),
            actor_id=actor_id,
        )
        await pricing.add_items(
            org_id=org_id,
            rate_card_id=card.id,
            lines=[
                RateLineDraft(
                    classification_code="B2010", unit=None, labor=30, material=50, equipment=20
                ),
                RateLineDraft(classification_code="B1010", unit=None, rate=50),
            ],
        )
        await session.commit()
        card_id = card.id

    async with database.sessionmaker() as session:
        await _boq_service(session).apply_rate_card(
            org_id=org_id, boq_id=boq_id, rate_card_id=card_id, actor_id=actor_id
        )
        await session.commit()

    async with database.sessionmaker() as session:
        service = _boq_service(session)
        items = await service.list_items(org_id=org_id, boq_id=boq_id, limit=100, offset=0)
        totals = await service.totals(org_id=org_id, boq_id=boq_id)

    # Built-up lines carry the per-unit split; the flat line stays unallocated (NULL components).
    for item in items:
        if item.classification_code == "B2010":
            assert (item.labor_rate, item.material_rate, item.equipment_rate) == (30.0, 50.0, 20.0)
        elif item.classification_code == "B1010":
            assert item.labor_rate is None

    b2010_qty = sum(i.quantity for i in items if i.classification_code == "B2010")
    b1010_amount = sum(i.amount or 0.0 for i in items if i.classification_code == "B1010")
    assert abs(totals.labor_total - b2010_qty * 30.0) < 1e-6
    assert abs(totals.material_total - b2010_qty * 50.0) < 1e-6
    assert abs(totals.equipment_total - b2010_qty * 20.0) < 1e-6
    assert abs(totals.unallocated_total - b1010_amount) < 1e-6
    # The L/M/E split partitions the direct cost exactly.
    assert (
        abs(
            totals.labor_total
            + totals.material_total
            + totals.equipment_total
            + totals.unallocated_total
            - totals.direct_total
        )
        < 1e-6
    )
