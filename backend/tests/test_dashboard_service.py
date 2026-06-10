from __future__ import annotations

from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.dashboard import DashboardService
from boq.application.inventory import InventoryService, ItemDraft, StockService, WarehouseDraft
from boq.domain.inventory import StockMoveKind
from boq.infrastructure.boq import SqlAlchemyAuditLogRepository
from boq.infrastructure.cost_control import SqlAlchemyCostControlRepository
from boq.infrastructure.db.session import Database
from boq.infrastructure.inventory import (
    SqlAlchemyInventoryItemRepository,
    SqlAlchemyStockMoveRepository,
    SqlAlchemyWarehouseRepository,
)
from boq.infrastructure.procurement import SqlAlchemySupplierInvoiceRepository
from boq.infrastructure.projects import ProjectModel, SqlAlchemyProjectRepository


def _stock_service(session: AsyncSession) -> StockService:
    return StockService(
        stock_moves=SqlAlchemyStockMoveRepository(session),
        items=SqlAlchemyInventoryItemRepository(session),
        warehouses=SqlAlchemyWarehouseRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


def _dashboard(session: AsyncSession) -> DashboardService:
    from boq.application.cost_control import CostControlService
    from boq.infrastructure.boq import (
        SqlAlchemyBoqItemRepository,
        SqlAlchemyBoqRepository,
    )

    cost_control = CostControlService(
        cost_controls=SqlAlchemyCostControlRepository(session),
        boqs=SqlAlchemyBoqRepository(session),
        items=SqlAlchemyBoqItemRepository(session),
        projects=SqlAlchemyProjectRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )
    return DashboardService(
        projects=SqlAlchemyProjectRepository(session),
        cost_control=cost_control,
        stock=_stock_service(session),
        invoices=SqlAlchemySupplierInvoiceRepository(session),
    )


async def test_dashboard_counts_projects_and_inventory_value(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        session.add(
            ProjectModel(
                id=uuid4(), org_id=org_id, code="P1", name="P", description=None, currency="USD"
            )
        )
        await session.commit()
    # Stock: receive 10 @ 50 = 500 of inventory value.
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
            org_id=org_id, item_id=item_id, warehouse_id=wh_id, kind=StockMoveKind.receipt,
            quantity=10.0, unit_cost=50.0, occurred_on=None, note="", actor_id=actor_id,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        s = await _dashboard(session).summary(org_id=org_id)
    assert s.project_count == 1
    assert abs(s.inventory_value - 500.0) < 1e-6
    assert s.budget_total == 0.0  # no cost controls
    assert s.ap_outstanding_total == 0.0


async def test_dashboard_empty_org(database: Database) -> None:
    async with database.sessionmaker() as session:
        s = await _dashboard(session).summary(org_id=uuid4())
    assert s.project_count == 0
    assert s.inventory_value == 0.0
