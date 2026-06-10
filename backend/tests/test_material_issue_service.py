from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.cost_control import CostControlLineDraft
from boq.application.inventory import (
    InventoryService,
    ItemDraft,
    StockService,
    WarehouseDraft,
)
from boq.application.material_issue import MaterialIssueService
from boq.domain.cost_control import BudgetSplit, CostCategory, CostControlLineNotFound
from boq.domain.inventory import InsufficientStock, StockMoveKind
from boq.infrastructure.boq import SqlAlchemyAuditLogRepository
from boq.infrastructure.cost_control import SqlAlchemyCostControlRepository
from boq.infrastructure.db.session import Database
from boq.infrastructure.inventory import (
    SqlAlchemyInventoryItemRepository,
    SqlAlchemyStockMoveRepository,
    SqlAlchemyWarehouseRepository,
)
from boq.infrastructure.projects import ProjectModel


def _stock_service(session: AsyncSession) -> StockService:
    return StockService(
        stock_moves=SqlAlchemyStockMoveRepository(session),
        items=SqlAlchemyInventoryItemRepository(session),
        warehouses=SqlAlchemyWarehouseRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


def _issue_service(session: AsyncSession) -> MaterialIssueService:
    return MaterialIssueService(
        stock=_stock_service(session),
        cost_controls=SqlAlchemyCostControlRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


async def _cc_line_and_stock(
    database: Database, org_id: UUID, actor_id: UUID
) -> tuple[UUID, UUID, UUID, UUID]:
    """A cost control + budget line, and an item with 100 units on hand at avg cost 50."""
    async with database.sessionmaker() as session:
        project = ProjectModel(
            id=uuid4(), org_id=org_id, code="P1", name="P", description=None, currency="USD"
        )
        session.add(project)
        await session.commit()
        project_id = project.id
    async with database.sessionmaker() as session:
        cc = await SqlAlchemyCostControlRepository(session).create(
            project_id=project_id,
            boq_id=uuid4(),
            name="CC",
            currency="USD",
            lines=[
                CostControlLineDraft(
                    classification_code="B10",
                    description="d",
                    unit="m3",
                    quantity=10.0,
                    budget=BudgetSplit(material=1000.0),
                )
            ],
            actor_id=actor_id,
        )
        await session.commit()
        cc_id = cc.id
    async with database.sessionmaker() as session:
        line_id = (await SqlAlchemyCostControlRepository(session).list_lines(cc_id))[0].id
    async with database.sessionmaker() as session:
        inv = InventoryService(
            items=SqlAlchemyInventoryItemRepository(session),
            warehouses=SqlAlchemyWarehouseRepository(session),
            audit=SqlAlchemyAuditLogRepository(session),
        )
        item = await inv.create_item(
            org_id=org_id, draft=ItemDraft(code="CEM", name="Cement", unit="bag"), actor_id=actor_id
        )
        wh = await inv.create_warehouse(
            org_id=org_id, draft=WarehouseDraft(code="WH1", name="Main"), actor_id=actor_id
        )
        await session.commit()
        item_id, wh_id = item.id, wh.id
    async with database.sessionmaker() as session:
        await _stock_service(session).record_move(
            org_id=org_id,
            item_id=item_id,
            warehouse_id=wh_id,
            kind=StockMoveKind.receipt,
            quantity=100.0,
            unit_cost=50.0,
            occurred_on=None,
            note="opening",
            actor_id=actor_id,
        )
        await session.commit()
    return cc_id, line_id, item_id, wh_id


async def test_material_issue_books_cost_at_moving_average(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id, line_id, item_id, wh_id = await _cc_line_and_stock(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        issue = await _issue_service(session).issue_to_cost_control(
            org_id=org_id,
            cost_control_id=cc_id,
            cost_control_line_id=line_id,
            item_id=item_id,
            warehouse_id=wh_id,
            quantity=10.0,
            occurred_on=None,
            note="",
            actor_id=actor_id,
        )
        await session.commit()
    # 10 units × avg 50 = 500, booked as a material actual.
    assert issue.unit_cost == 50.0
    assert issue.amount == 500.0
    assert issue.cost_entry.category is CostCategory.material
    async with database.sessionmaker() as session:
        entries = await SqlAlchemyCostControlRepository(session).list_cost_entries(cc_id)
    assert len(entries) == 1
    assert abs(entries[0].amount - 500.0) < 1e-6
    # Stock drawn down 100 → 90; the moving-average is unchanged by an issue.
    async with database.sessionmaker() as session:
        levels = await _stock_service(session).stock_report(org_id=org_id)
    lvl = next(lvl for lvl in levels if lvl.item_id == item_id)
    assert abs(lvl.on_hand - 90.0) < 1e-6
    assert lvl.avg_cost == 50.0


async def test_material_issue_over_issue_blocked(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id, line_id, item_id, wh_id = await _cc_line_and_stock(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        with pytest.raises(InsufficientStock):
            await _issue_service(session).issue_to_cost_control(
                org_id=org_id,
                cost_control_id=cc_id,
                cost_control_line_id=line_id,
                item_id=item_id,
                warehouse_id=wh_id,
                quantity=999.0,
                occurred_on=None,
                note="",
                actor_id=actor_id,
            )


async def test_material_issue_unknown_line_raises(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id, _, item_id, wh_id = await _cc_line_and_stock(database, org_id, actor_id)
    # A real cost control, but a budget-line id that doesn't belong to it.
    async with database.sessionmaker() as session:
        with pytest.raises(CostControlLineNotFound):
            await _issue_service(session).issue_to_cost_control(
                org_id=org_id,
                cost_control_id=cc_id,
                cost_control_line_id=uuid4(),
                item_id=item_id,
                warehouse_id=wh_id,
                quantity=1.0,
                occurred_on=None,
                note="",
                actor_id=actor_id,
            )
