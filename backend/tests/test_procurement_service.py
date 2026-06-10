from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.cost_control import (
    CommitmentDraft,
    CommitmentLineDraft,
    CostControlLineDraft,
)
from boq.application.inventory import (
    InventoryService,
    ItemDraft,
    StockService,
    WarehouseDraft,
)
from boq.application.procurement import (
    GoodsReceiptDraft,
    GoodsReceiptService,
    QuoteDraft,
    QuoteLineDraft,
    QuoteService,
    RfqDraft,
    RfqLineDraft,
    RfqService,
    SupplierDraft,
    SupplierInvoiceDraft,
    SupplierInvoiceService,
    SupplierPaymentDraft,
    SupplierPaymentService,
    SupplierService,
)
from boq.domain.cost_control import (
    BudgetSplit,
    CommitmentNotFound,
    CommitmentStatus,
    CostCategory,
)
from boq.domain.identity.entities import Role
from boq.domain.inventory import ItemNotFound, StockMoveKind, WarehouseNotFound
from boq.domain.procurement import (
    PaymentExceedsPayable,
    PaymentKind,
    QuoteNotFound,
    QuoteStatus,
    RfqLineNotFound,
    RfqNotFound,
    RfqStatus,
    SelfApprovalForbidden,
    SupplierCodeConflict,
    SupplierInvoiceNotApproved,
    SupplierInvoiceNotFound,
    SupplierInvoiceNotPending,
    SupplierInvoiceStatus,
    SupplierNotFound,
    SupplierStatus,
)
from boq.domain.projects import ProjectNotFound
from boq.infrastructure.boq import SqlAlchemyAuditLogRepository
from boq.infrastructure.cost_control import SqlAlchemyCostControlRepository
from boq.infrastructure.db.session import Database
from boq.infrastructure.inventory import (
    SqlAlchemyInventoryItemRepository,
    SqlAlchemyStockMoveRepository,
    SqlAlchemyWarehouseRepository,
)
from boq.infrastructure.procurement import (
    SqlAlchemyGoodsReceiptRepository,
    SqlAlchemyQuoteRepository,
    SqlAlchemyRfqRepository,
    SqlAlchemySupplierInvoiceRepository,
    SqlAlchemySupplierPaymentRepository,
    SqlAlchemySupplierRepository,
)
from boq.infrastructure.projects import ProjectModel, SqlAlchemyProjectRepository


def _service(session: AsyncSession) -> SupplierService:
    return SupplierService(
        suppliers=SqlAlchemySupplierRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


async def test_create_list_get_supplier(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        supplier = await _service(session).create_supplier(
            org_id=org_id,
            draft=SupplierDraft(code="ACME", name="Acme Co", contact_email="a@acme.test"),
            actor_id=actor_id,
        )
        await session.commit()
        supplier_id = supplier.id
    assert supplier.code == "ACME"
    assert supplier.status is SupplierStatus.active

    async with database.sessionmaker() as session:
        service = _service(session)
        suppliers = await service.list_suppliers(org_id=org_id)
        got = await service.get_supplier(org_id=org_id, supplier_id=supplier_id)
    assert len(suppliers) == 1
    assert got.name == "Acme Co"
    assert got.contact_email == "a@acme.test"


async def test_duplicate_code_rejected(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        await _service(session).create_supplier(
            org_id=org_id, draft=SupplierDraft(code="DUP", name="First"), actor_id=actor_id
        )
        await session.commit()
    async with database.sessionmaker() as session:
        with pytest.raises(SupplierCodeConflict):
            await _service(session).create_supplier(
                org_id=org_id, draft=SupplierDraft(code="DUP", name="Second"), actor_id=actor_id
            )


async def test_same_code_different_org_ok(database: Database) -> None:
    actor_id = uuid4()
    org_a, org_b = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        await _service(session).create_supplier(
            org_id=org_a, draft=SupplierDraft(code="X", name="A"), actor_id=actor_id
        )
        await session.commit()
    async with database.sessionmaker() as session:
        # Codes are unique per org, so the same code in another org is allowed.
        supplier = await _service(session).create_supplier(
            org_id=org_b, draft=SupplierDraft(code="X", name="B"), actor_id=actor_id
        )
        await session.commit()
    assert supplier.code == "X"


async def test_update_and_archive_supplier(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        supplier = await _service(session).create_supplier(
            org_id=org_id, draft=SupplierDraft(code="UPD", name="Old"), actor_id=actor_id
        )
        await session.commit()
        supplier_id = supplier.id
    async with database.sessionmaker() as session:
        updated = await _service(session).update_supplier(
            org_id=org_id,
            supplier_id=supplier_id,
            actor_id=actor_id,
            name="New Name",
            status=SupplierStatus.archived,
        )
        await session.commit()
    assert updated.name == "New Name"
    assert updated.status is SupplierStatus.archived


async def test_get_missing_supplier_raises(database: Database) -> None:
    org_id = uuid4()
    async with database.sessionmaker() as session:
        with pytest.raises(SupplierNotFound):
            await _service(session).get_supplier(org_id=org_id, supplier_id=uuid4())


def _rfq_service(session: AsyncSession) -> RfqService:
    return RfqService(
        rfqs=SqlAlchemyRfqRepository(session),
        projects=SqlAlchemyProjectRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


async def _make_project(database: Database, org_id: UUID) -> UUID:
    async with database.sessionmaker() as session:
        project = ProjectModel(
            id=uuid4(), org_id=org_id, code="P1", name="P", description=None, currency="USD"
        )
        session.add(project)
        await session.commit()
        return project.id


async def test_rfq_create_add_lines_and_status(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    project_id = await _make_project(database, org_id)
    async with database.sessionmaker() as session:
        rfq = await _rfq_service(session).create_rfq(
            org_id=org_id,
            project_id=project_id,
            draft=RfqDraft(code="RFQ-1", title="Concrete works"),
            actor_id=actor_id,
        )
        await session.commit()
        rfq_id = rfq.id
    assert rfq.status is RfqStatus.draft
    assert rfq.line_count == 0

    async with database.sessionmaker() as session:
        service = _rfq_service(session)
        await service.add_line(
            org_id=org_id,
            rfq_id=rfq_id,
            draft=RfqLineDraft(description="C30 concrete", quantity=50.0, unit="m3"),
            actor_id=actor_id,
        )
        await service.add_line(
            org_id=org_id,
            rfq_id=rfq_id,
            draft=RfqLineDraft(description="Rebar", quantity=2.0, unit="t"),
            actor_id=actor_id,
        )
        await session.commit()

    async with database.sessionmaker() as session:
        service = _rfq_service(session)
        got = await service.get_rfq(org_id=org_id, rfq_id=rfq_id)
        lines = await service.list_lines(org_id=org_id, rfq_id=rfq_id)
        rfqs = await service.list_rfqs(org_id=org_id, project_id=project_id)
    assert got.line_count == 2
    assert len(lines) == 2
    assert [line.sort_order for line in lines] == [0, 1]
    assert len(rfqs) == 1 and rfqs[0].line_count == 2

    async with database.sessionmaker() as session:
        updated = await _rfq_service(session).set_status(
            org_id=org_id, rfq_id=rfq_id, status=RfqStatus.sent, actor_id=actor_id
        )
        await session.commit()
    assert updated.status is RfqStatus.sent


async def test_rfq_create_missing_project_raises(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        with pytest.raises(ProjectNotFound):
            await _rfq_service(session).create_rfq(
                org_id=org_id,
                project_id=uuid4(),
                draft=RfqDraft(code="X", title="Y"),
                actor_id=actor_id,
            )


async def test_rfq_get_missing_raises(database: Database) -> None:
    org_id = uuid4()
    async with database.sessionmaker() as session:
        with pytest.raises(RfqNotFound):
            await _rfq_service(session).get_rfq(org_id=org_id, rfq_id=uuid4())


def _quote_service(session: AsyncSession) -> QuoteService:
    return QuoteService(
        quotes=SqlAlchemyQuoteRepository(session),
        rfqs=SqlAlchemyRfqRepository(session),
        suppliers=SqlAlchemySupplierRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


async def _rfq_with_lines(
    database: Database, org_id: UUID, actor_id: UUID
) -> tuple[UUID, list[UUID]]:
    """An RFQ with two lines (qty 10 and 4); returns (rfq_id, [line_id, line_id])."""
    project_id = await _make_project(database, org_id)
    async with database.sessionmaker() as session:
        rfq = await _rfq_service(session).create_rfq(
            org_id=org_id,
            project_id=project_id,
            draft=RfqDraft(code="RFQ", title="T"),
            actor_id=actor_id,
        )
        await session.commit()
        rfq_id = rfq.id
    line_ids: list[UUID] = []
    async with database.sessionmaker() as session:
        service = _rfq_service(session)
        for desc, qty, unit in (("A", 10.0, "m3"), ("B", 4.0, "t")):
            line = await service.add_line(
                org_id=org_id,
                rfq_id=rfq_id,
                draft=RfqLineDraft(description=desc, quantity=qty, unit=unit),
                actor_id=actor_id,
            )
            line_ids.append(line.id)
        await session.commit()
    return rfq_id, line_ids


async def _make_supplier(
    database: Database, org_id: UUID, actor_id: UUID, code: str, name: str
) -> UUID:
    async with database.sessionmaker() as session:
        supplier = await _service(session).create_supplier(
            org_id=org_id, draft=SupplierDraft(code=code, name=name), actor_id=actor_id
        )
        await session.commit()
        return supplier.id


async def test_quotes_compare_and_award(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    rfq_id, lines = await _rfq_with_lines(database, org_id, actor_id)
    sup_a = await _make_supplier(database, org_id, actor_id, "SUP-A", "Alpha")
    sup_b = await _make_supplier(database, org_id, actor_id, "SUP-B", "Beta")

    # Quote A: line1 @100 (10×100=1000) + line2 @50 (4×50=200) = 1200.
    async with database.sessionmaker() as session:
        qa = await _quote_service(session).create_quote(
            org_id=org_id,
            rfq_id=rfq_id,
            draft=QuoteDraft(
                supplier_id=sup_a,
                lines=[
                    QuoteLineDraft(rfq_line_id=lines[0], rate=100.0),
                    QuoteLineDraft(rfq_line_id=lines[1], rate=50.0),
                ],
            ),
            actor_id=actor_id,
        )
        await session.commit()
        qa_id = qa.id
    assert qa.total == 1200.0
    assert qa.supplier_name == "Alpha"
    assert qa.status is QuoteStatus.received

    # Quote B (cheaper): line1 @90 (900) + line2 @40 (160) = 1060.
    async with database.sessionmaker() as session:
        qb = await _quote_service(session).create_quote(
            org_id=org_id,
            rfq_id=rfq_id,
            draft=QuoteDraft(
                supplier_id=sup_b,
                lines=[
                    QuoteLineDraft(rfq_line_id=lines[0], rate=90.0),
                    QuoteLineDraft(rfq_line_id=lines[1], rate=40.0),
                ],
            ),
            actor_id=actor_id,
        )
        await session.commit()
        qb_id = qb.id
    assert qb.total == 1060.0

    async with database.sessionmaker() as session:
        quotes = await _quote_service(session).list_quotes(org_id=org_id, rfq_id=rfq_id)
    assert {q.supplier_name: q.total for q in quotes} == {"Alpha": 1200.0, "Beta": 1060.0}

    # Award the cheaper quote → it is awarded, the other is rejected, the RFQ closes.
    async with database.sessionmaker() as session:
        awarded = await _quote_service(session).award_quote(
            org_id=org_id, quote_id=qb_id, actor_id=actor_id
        )
        await session.commit()
    assert awarded.status is QuoteStatus.awarded
    async with database.sessionmaker() as session:
        quotes = await _quote_service(session).list_quotes(org_id=org_id, rfq_id=rfq_id)
        by_id = {q.id: q for q in quotes}
        rfq = await _rfq_service(session).get_rfq(org_id=org_id, rfq_id=rfq_id)
    assert by_id[qb_id].status is QuoteStatus.awarded
    assert by_id[qa_id].status is QuoteStatus.rejected
    assert rfq.status is RfqStatus.closed


async def test_quote_foreign_rfq_line_raises(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    rfq_id, _ = await _rfq_with_lines(database, org_id, actor_id)
    sup = await _make_supplier(database, org_id, actor_id, "SUP", "S")
    async with database.sessionmaker() as session:
        with pytest.raises(RfqLineNotFound):
            await _quote_service(session).create_quote(
                org_id=org_id,
                rfq_id=rfq_id,
                draft=QuoteDraft(
                    supplier_id=sup, lines=[QuoteLineDraft(rfq_line_id=uuid4(), rate=1.0)]
                ),
                actor_id=actor_id,
            )


async def test_quote_missing_supplier_raises(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    rfq_id, lines = await _rfq_with_lines(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        with pytest.raises(SupplierNotFound):
            await _quote_service(session).create_quote(
                org_id=org_id,
                rfq_id=rfq_id,
                draft=QuoteDraft(
                    supplier_id=uuid4(), lines=[QuoteLineDraft(rfq_line_id=lines[0], rate=1.0)]
                ),
                actor_id=actor_id,
            )


async def test_get_missing_quote_raises(database: Database) -> None:
    org_id = uuid4()
    async with database.sessionmaker() as session:
        with pytest.raises(QuoteNotFound):
            await _quote_service(session).get_quote(org_id=org_id, quote_id=uuid4())


def _stock_service(session: AsyncSession) -> StockService:
    return StockService(
        stock_moves=SqlAlchemyStockMoveRepository(session),
        items=SqlAlchemyInventoryItemRepository(session),
        warehouses=SqlAlchemyWarehouseRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


def _grn_service(session: AsyncSession) -> GoodsReceiptService:
    return GoodsReceiptService(
        goods_receipts=SqlAlchemyGoodsReceiptRepository(session),
        cost_controls=SqlAlchemyCostControlRepository(session),
        stock=_stock_service(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


async def _commitment(database: Database, org_id: UUID, actor_id: UUID) -> tuple[UUID, UUID]:
    """A cost control + budget line + issued commitment (PO); returns (cc_id, commitment_id)."""
    project_id = await _make_project(database, org_id)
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
                    budget=BudgetSplit(labor=1000.0),
                )
            ],
            actor_id=actor_id,
        )
        await session.commit()
        cc_id = cc.id
    async with database.sessionmaker() as session:
        line = (await SqlAlchemyCostControlRepository(session).list_lines(cc_id))[0]
    async with database.sessionmaker() as session:
        commitment = await SqlAlchemyCostControlRepository(session).add_commitment(
            cost_control_id=cc_id,
            draft=CommitmentDraft(
                code="PO-1",
                vendor="V",
                status=CommitmentStatus.issued,
                committed_on=None,
                lines=[
                    CommitmentLineDraft(
                        cost_control_line_id=line.id,
                        category=CostCategory.labor,
                        description="x",
                        amount=1000.0,
                    )
                ],
            ),
        )
        await session.commit()
        return cc_id, commitment.id


async def test_goods_receipt_records_against_commitment(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    _, commitment_id = await _commitment(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        grn = await _grn_service(session).create_goods_receipt(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=GoodsReceiptDraft(code="GRN-1", amount=600.0, note="partial delivery"),
            actor_id=actor_id,
        )
        await session.commit()
    assert grn.amount == 600.0
    assert grn.commitment_code == "PO-1"
    async with database.sessionmaker() as session:
        items = await _grn_service(session).list_for_commitment(
            org_id=org_id, commitment_id=commitment_id
        )
    assert len(items) == 1
    assert items[0].code == "GRN-1"


async def test_goods_receipt_missing_commitment_raises(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    async with database.sessionmaker() as session:
        with pytest.raises(CommitmentNotFound):
            await _grn_service(session).create_goods_receipt(
                org_id=org_id,
                commitment_id=uuid4(),
                draft=GoodsReceiptDraft(code="X", amount=1.0),
                actor_id=actor_id,
            )


async def _item_and_warehouse(
    database: Database, org_id: UUID, actor_id: UUID
) -> tuple[UUID, UUID]:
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
        return item.id, wh.id


async def test_goods_receipt_auto_stock_in(database: Database) -> None:
    """A GRN naming item+qty+warehouse posts a `receipt` move at unit cost = amount / qty (M5.3)."""
    org_id, actor_id = uuid4(), uuid4()
    _, commitment_id = await _commitment(database, org_id, actor_id)
    item_id, wh_id = await _item_and_warehouse(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        grn = await _grn_service(session).create_goods_receipt(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=GoodsReceiptDraft(
                code="GRN-S",
                amount=500.0,
                item_id=item_id,
                quantity=100.0,
                warehouse_id=wh_id,
            ),
            actor_id=actor_id,
        )
        await session.commit()
    assert (grn.item_id, grn.quantity, grn.warehouse_id) == (item_id, 100.0, wh_id)
    async with database.sessionmaker() as session:
        levels = await _stock_service(session).stock_report(org_id=org_id)
    assert len(levels) == 1
    assert levels[0].on_hand == pytest.approx(100.0)
    assert levels[0].avg_cost == pytest.approx(5.0)  # 500 / 100
    assert levels[0].value == pytest.approx(500.0)
    async with database.sessionmaker() as session:
        moves = await _stock_service(session).list_moves(org_id=org_id, item_id=item_id)
    assert len(moves) == 1
    assert moves[0].kind is StockMoveKind.receipt
    assert moves[0].reference == "GRN GRN-S"


async def test_goods_receipt_without_stock_fields_posts_no_move(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    _, commitment_id = await _commitment(database, org_id, actor_id)
    item_id, _wh = await _item_and_warehouse(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        await _grn_service(session).create_goods_receipt(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=GoodsReceiptDraft(code="GRN-NONE", amount=300.0),
            actor_id=actor_id,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        assert await _stock_service(session).list_moves(org_id=org_id, item_id=item_id) == []


async def test_goods_receipt_stock_in_unknown_warehouse_rolls_back(database: Database) -> None:
    """A bad warehouse makes the auto stock-in raise — and the GRN must not persist (atomic)."""
    org_id, actor_id = uuid4(), uuid4()
    _, commitment_id = await _commitment(database, org_id, actor_id)
    item_id, _wh = await _item_and_warehouse(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        with pytest.raises(WarehouseNotFound):
            await _grn_service(session).create_goods_receipt(
                org_id=org_id,
                commitment_id=commitment_id,
                draft=GoodsReceiptDraft(
                    code="GRN-BAD",
                    amount=10.0,
                    item_id=item_id,
                    quantity=2.0,
                    warehouse_id=uuid4(),
                ),
                actor_id=actor_id,
            )
        # No commit: the request-scoped session would roll back on the raised error.
    async with database.sessionmaker() as session:
        grns = await _grn_service(session).list_for_commitment(
            org_id=org_id, commitment_id=commitment_id
        )
    assert grns == []


async def test_goods_receipt_stock_in_unknown_item_raises(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    _, commitment_id = await _commitment(database, org_id, actor_id)
    _item, wh_id = await _item_and_warehouse(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        with pytest.raises(ItemNotFound):
            await _grn_service(session).create_goods_receipt(
                org_id=org_id,
                commitment_id=commitment_id,
                draft=GoodsReceiptDraft(
                    code="GRN-BAD2",
                    amount=10.0,
                    item_id=uuid4(),
                    quantity=2.0,
                    warehouse_id=wh_id,
                ),
                actor_id=actor_id,
            )


def _invoice_service(session: AsyncSession) -> SupplierInvoiceService:
    return SupplierInvoiceService(
        invoices=SqlAlchemySupplierInvoiceRepository(session),
        cost_controls=SqlAlchemyCostControlRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


async def test_invoice_approval_posts_cost_control_actual(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id, commitment_id = await _commitment(database, org_id, actor_id)  # PO 1000, 1 labor line
    async with database.sessionmaker() as session:
        invoice = await _invoice_service(session).create_invoice(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=SupplierInvoiceDraft(code="INV-1", amount=500.0),
            actor_id=actor_id,
        )
        await session.commit()
        invoice_id = invoice.id
    assert invoice.status is SupplierInvoiceStatus.received
    assert invoice.commitment_code == "PO-1"

    async with database.sessionmaker() as session:
        before = await SqlAlchemyCostControlRepository(session).list_cost_entries(cc_id)
    assert len(before) == 0  # nothing posted until approval

    async with database.sessionmaker() as session:
        approved = await _invoice_service(session).approve_invoice(
            org_id=org_id, invoice_id=invoice_id, actor_id=actor_id
        )
        await session.commit()
    assert approved.status is SupplierInvoiceStatus.approved

    async with database.sessionmaker() as session:
        entries = await SqlAlchemyCostControlRepository(session).list_cost_entries(cc_id)
    # one commitment line (labor) → one actual cost entry of 500 (= 500 × 1000/1000)
    assert len(entries) == 1
    assert entries[0].category is CostCategory.labor
    assert abs(entries[0].amount - 500.0) < 1e-6


async def test_invoice_double_approve_blocked(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    _, commitment_id = await _commitment(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        invoice = await _invoice_service(session).create_invoice(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=SupplierInvoiceDraft(code="INV-2", amount=100.0),
            actor_id=actor_id,
        )
        await session.commit()
        invoice_id = invoice.id
    async with database.sessionmaker() as session:
        await _invoice_service(session).approve_invoice(
            org_id=org_id, invoice_id=invoice_id, actor_id=actor_id
        )
        await session.commit()
    async with database.sessionmaker() as session:
        with pytest.raises(SupplierInvoiceNotPending):
            await _invoice_service(session).approve_invoice(
                org_id=org_id, invoice_id=invoice_id, actor_id=actor_id
            )


async def test_invoice_reject_posts_no_actual(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id, commitment_id = await _commitment(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        invoice = await _invoice_service(session).create_invoice(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=SupplierInvoiceDraft(code="INV-3", amount=100.0),
            actor_id=actor_id,
        )
        await session.commit()
        invoice_id = invoice.id
    async with database.sessionmaker() as session:
        rejected = await _invoice_service(session).reject_invoice(
            org_id=org_id, invoice_id=invoice_id, actor_id=actor_id
        )
        await session.commit()
    assert rejected.status is SupplierInvoiceStatus.rejected
    async with database.sessionmaker() as session:
        entries = await SqlAlchemyCostControlRepository(session).list_cost_entries(cc_id)
    assert len(entries) == 0  # a rejected invoice posts no actual


async def test_get_missing_invoice_raises(database: Database) -> None:
    org_id = uuid4()
    async with database.sessionmaker() as session:
        with pytest.raises(SupplierInvoiceNotFound):
            await _invoice_service(session).get_invoice(org_id=org_id, invoice_id=uuid4())


# --- ADR-025 Phase 2: project-scoped procurement worklists ---------------------------------------


async def _project_with_two_commitments(
    database: Database, org_id: UUID, actor_id: UUID
) -> tuple[UUID, list[UUID]]:
    """A project with TWO cost controls, each carrying one issued commitment (PO)."""
    project_id = await _make_project(database, org_id)
    commitment_ids: list[UUID] = []
    for i in range(2):
        async with database.sessionmaker() as session:
            cc = await SqlAlchemyCostControlRepository(session).create(
                project_id=project_id,
                boq_id=uuid4(),
                name=f"CC{i}",
                currency="USD",
                lines=[
                    CostControlLineDraft(
                        classification_code="B10",
                        description="d",
                        unit="m3",
                        quantity=10.0,
                        budget=BudgetSplit(labor=1000.0),
                    )
                ],
                actor_id=actor_id,
            )
            await session.commit()
            cc_id = cc.id
        async with database.sessionmaker() as session:
            line = (await SqlAlchemyCostControlRepository(session).list_lines(cc_id))[0]
        async with database.sessionmaker() as session:
            commitment = await SqlAlchemyCostControlRepository(session).add_commitment(
                cost_control_id=cc_id,
                draft=CommitmentDraft(
                    code=f"PO-{i}",
                    vendor="V",
                    status=CommitmentStatus.issued,
                    committed_on=None,
                    lines=[
                        CommitmentLineDraft(
                            cost_control_line_id=line.id,
                            category=CostCategory.labor,
                            description="x",
                            amount=1000.0,
                        )
                    ],
                ),
            )
            await session.commit()
            commitment_ids.append(commitment.id)
    return project_id, commitment_ids


async def test_commitments_list_for_project_spans_cost_controls(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    project_id, _ = await _project_with_two_commitments(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        items = await SqlAlchemyCostControlRepository(session).list_commitments_for_project(
            org_id=org_id, project_id=project_id
        )
    assert {c.code for c in items} == {"PO-0", "PO-1"}
    assert all(c.total == 1000.0 for c in items)
    # Org isolation: a different org sees none of this project's commitments.
    async with database.sessionmaker() as session:
        other = await SqlAlchemyCostControlRepository(session).list_commitments_for_project(
            org_id=uuid4(), project_id=project_id
        )
    assert other == []


async def test_goods_receipts_list_for_project_spans_cost_controls(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    project_id, commitment_ids = await _project_with_two_commitments(database, org_id, actor_id)
    for i, cid in enumerate(commitment_ids):
        async with database.sessionmaker() as session:
            await _grn_service(session).create_goods_receipt(
                org_id=org_id,
                commitment_id=cid,
                draft=GoodsReceiptDraft(code=f"GRN-{i}", amount=100.0),
                actor_id=actor_id,
            )
            await session.commit()
    async with database.sessionmaker() as session:
        items = await _grn_service(session).list_for_project(org_id=org_id, project_id=project_id)
    assert {g.code for g in items} == {"GRN-0", "GRN-1"}
    async with database.sessionmaker() as session:
        other = await _grn_service(session).list_for_project(
            org_id=uuid4(), project_id=project_id
        )
    assert other == []


async def test_supplier_invoices_list_for_project_spans_cost_controls(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    project_id, commitment_ids = await _project_with_two_commitments(database, org_id, actor_id)
    for i, cid in enumerate(commitment_ids):
        async with database.sessionmaker() as session:
            await _invoice_service(session).create_invoice(
                org_id=org_id,
                commitment_id=cid,
                draft=SupplierInvoiceDraft(code=f"INV-{i}", amount=100.0),
                actor_id=actor_id,
            )
            await session.commit()
    async with database.sessionmaker() as session:
        items = await _invoice_service(session).list_invoices_for_project(
            org_id=org_id, project_id=project_id
        )
    assert {inv.code for inv in items} == {"INV-0", "INV-1"}
    async with database.sessionmaker() as session:
        other = await _invoice_service(session).list_invoices_for_project(
            org_id=uuid4(), project_id=project_id
        )
    assert other == []


# --- ADR-025 Phase 3a: Thai AP withholding (WHT + retention) -------------------------------------


async def test_invoice_withholding_retention_net_payable_and_gross_posting(
    database: Database,
) -> None:
    org_id, actor_id = uuid4(), uuid4()
    cc_id, commitment_id = await _commitment(database, org_id, actor_id)  # PO 1000, 1 labor line
    async with database.sessionmaker() as session:
        inv = await _invoice_service(session).create_invoice(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=SupplierInvoiceDraft(
                code="INV-WHT",
                amount=1000.0,
                withholding_tax_rate=3.0,
                retention_rate=5.0,
            ),
            actor_id=actor_id,
        )
        await session.commit()
        invoice_id = inv.id
    # WHT 3% = 30, retention 5% = 50, net payable = 920.
    assert inv.withholding_tax_amount == 30.0
    assert inv.retention_amount == 50.0
    assert inv.net_payable == 920.0

    # Rates persist on read-back.
    async with database.sessionmaker() as session:
        items = await _invoice_service(session).list_invoices(org_id=org_id, cost_control_id=cc_id)
    persisted = next(i for i in items if i.code == "INV-WHT")
    assert persisted.withholding_tax_rate == 3.0
    assert persisted.retention_rate == 5.0
    assert persisted.net_payable == 920.0

    # Approval posts the GROSS amount (1000) to Cost Control, not the net payable — withholding is a
    # cash/timing matter (tax + retained guarantee), not a reduction of the cost incurred.
    async with database.sessionmaker() as session:
        await _invoice_service(session).approve_invoice(
            org_id=org_id, invoice_id=invoice_id, actor_id=actor_id
        )
        await session.commit()
    async with database.sessionmaker() as session:
        entries = await SqlAlchemyCostControlRepository(session).list_cost_entries(cc_id)
    assert len(entries) == 1
    assert abs(entries[0].amount - 1000.0) < 1e-6


async def test_invoice_defaults_to_no_withholding(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    _, commitment_id = await _commitment(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        inv = await _invoice_service(session).create_invoice(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=SupplierInvoiceDraft(code="INV-PLAIN", amount=400.0),
            actor_id=actor_id,
        )
        await session.commit()
    assert inv.withholding_tax_rate == 0.0
    assert inv.retention_rate == 0.0
    assert inv.net_payable == 400.0


# --- ADR-025 Phase 3b: maker-checker (segregation of duties) on invoice approval ----------------


async def test_invoice_approval_maker_checker_blocks_self_approval(database: Database) -> None:
    org_id = uuid4()
    maker, checker = uuid4(), uuid4()  # two distinct non-admin users
    _, commitment_id = await _commitment(database, org_id, maker)
    async with database.sessionmaker() as session:
        inv = await _invoice_service(session).create_invoice(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=SupplierInvoiceDraft(code="INV-MC", amount=500.0),
            actor_id=maker,
        )
        await session.commit()
        invoice_id = inv.id
    assert inv.created_by == maker
    # The user who recorded the invoice may not approve it (four-eyes), even as commercial_lead.
    async with database.sessionmaker() as session:
        with pytest.raises(SelfApprovalForbidden):
            await _invoice_service(session).approve_invoice(
                org_id=org_id,
                invoice_id=invoice_id,
                actor_id=maker,
                actor_role=Role.commercial_lead,
            )
    # A different user can approve it.
    async with database.sessionmaker() as session:
        approved = await _invoice_service(session).approve_invoice(
            org_id=org_id,
            invoice_id=invoice_id,
            actor_id=checker,
            actor_role=Role.commercial_lead,
        )
        await session.commit()
    assert approved.status is SupplierInvoiceStatus.approved


async def test_invoice_admin_may_self_approve_breakglass(database: Database) -> None:
    org_id, admin = uuid4(), uuid4()
    _, commitment_id = await _commitment(database, org_id, admin)
    async with database.sessionmaker() as session:
        inv = await _invoice_service(session).create_invoice(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=SupplierInvoiceDraft(code="INV-ADM", amount=100.0),
            actor_id=admin,
        )
        await session.commit()
        invoice_id = inv.id
    # admin is exempt from maker-checker (break-glass) — may approve an invoice it recorded.
    async with database.sessionmaker() as session:
        approved = await _invoice_service(session).approve_invoice(
            org_id=org_id, invoice_id=invoice_id, actor_id=admin, actor_role=Role.admin
        )
        await session.commit()
    assert approved.status is SupplierInvoiceStatus.approved


# --- ADR-027 / M5 ERP: AP payments (net payment + retention release) ----------------------------


def _payment_service(session: AsyncSession) -> SupplierPaymentService:
    return SupplierPaymentService(
        payments=SqlAlchemySupplierPaymentRepository(session),
        invoices=SqlAlchemySupplierInvoiceRepository(session),
        cost_controls=SqlAlchemyCostControlRepository(session),
        audit=SqlAlchemyAuditLogRepository(session),
    )


async def _approved_invoice(
    database: Database, org_id: UUID, actor_id: UUID, *, wht: float = 0.0, retention: float = 0.0
) -> UUID:
    _, commitment_id = await _commitment(database, org_id, actor_id)  # PO 1000
    async with database.sessionmaker() as session:
        inv = await _invoice_service(session).create_invoice(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=SupplierInvoiceDraft(
                code="INV-P", amount=1000.0, withholding_tax_rate=wht, retention_rate=retention
            ),
            actor_id=actor_id,
        )
        await session.commit()
        invoice_id = inv.id
    async with database.sessionmaker() as session:
        await _invoice_service(session).approve_invoice(
            org_id=org_id, invoice_id=invoice_id, actor_id=actor_id, actor_role=Role.admin
        )
        await session.commit()
    return invoice_id


async def test_supplier_payment_net_then_retention_release(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    invoice_id = await _approved_invoice(database, org_id, actor_id, wht=3.0, retention=5.0)
    # payable = 1000 − 30 WHT = 970; net payable = 920; retention = 50.
    async with database.sessionmaker() as session:
        await _payment_service(session).record_payment(
            org_id=org_id,
            invoice_id=invoice_id,
            draft=SupplierPaymentDraft(kind=PaymentKind.payment, amount=920.0),
            actor_id=actor_id,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        inv = await _invoice_service(session).get_invoice(org_id=org_id, invoice_id=invoice_id)
    assert inv.paid_total == 920.0
    assert inv.outstanding == 50.0
    assert inv.fully_paid is False
    # Release the retention later → fully settled.
    async with database.sessionmaker() as session:
        await _payment_service(session).record_payment(
            org_id=org_id,
            invoice_id=invoice_id,
            draft=SupplierPaymentDraft(kind=PaymentKind.retention_release, amount=50.0),
            actor_id=actor_id,
        )
        await session.commit()
    async with database.sessionmaker() as session:
        inv = await _invoice_service(session).get_invoice(org_id=org_id, invoice_id=invoice_id)
        payments = await _payment_service(session).list_payments(
            org_id=org_id, invoice_id=invoice_id
        )
    assert inv.outstanding == 0.0
    assert inv.fully_paid is True
    assert {p.kind for p in payments} == {PaymentKind.payment, PaymentKind.retention_release}


async def test_supplier_payment_requires_approved_invoice(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    _, commitment_id = await _commitment(database, org_id, actor_id)
    async with database.sessionmaker() as session:
        inv = await _invoice_service(session).create_invoice(
            org_id=org_id,
            commitment_id=commitment_id,
            draft=SupplierInvoiceDraft(code="INV-R", amount=100.0),
            actor_id=actor_id,
        )
        await session.commit()
        invoice_id = inv.id  # still 'received', not approved
    async with database.sessionmaker() as session:
        with pytest.raises(SupplierInvoiceNotApproved):
            await _payment_service(session).record_payment(
                org_id=org_id,
                invoice_id=invoice_id,
                draft=SupplierPaymentDraft(kind=PaymentKind.payment, amount=50.0),
                actor_id=actor_id,
            )


async def test_supplier_payment_overpayment_blocked(database: Database) -> None:
    org_id, actor_id = uuid4(), uuid4()
    invoice_id = await _approved_invoice(database, org_id, actor_id)  # payable 1000
    async with database.sessionmaker() as session:
        with pytest.raises(PaymentExceedsPayable):
            await _payment_service(session).record_payment(
                org_id=org_id,
                invoice_id=invoice_id,
                draft=SupplierPaymentDraft(kind=PaymentKind.payment, amount=1500.0),
                actor_id=actor_id,
            )
