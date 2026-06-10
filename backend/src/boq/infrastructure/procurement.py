"""Procurement persistence: ORM models and repositories (Supplier master — M4.1)."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import (
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
    select,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from boq.application.procurement import (
    GoodsReceiptDraft,
    GoodsReceiptRepository,
    ProgressClaimDraft,
    ProgressClaimRepository,
    QuoteRepository,
    RfqDraft,
    RfqLineDraft,
    RfqRepository,
    SupplierDraft,
    SupplierInvoiceDraft,
    SupplierInvoiceRepository,
    SupplierPaymentDraft,
    SupplierPaymentRepository,
    SupplierRepository,
)
from boq.domain.procurement import (
    GoodsReceipt,
    PaymentKind,
    ProgressClaim,
    ProgressClaimStatus,
    Quote,
    QuoteLine,
    QuoteStatus,
    Rfq,
    RfqLine,
    RfqStatus,
    Supplier,
    SupplierInvoice,
    SupplierInvoiceStatus,
    SupplierPayment,
    SupplierStatus,
)
from boq.infrastructure.cost_control import CommitmentModel, CostControlModel
from boq.infrastructure.db.base import (
    AuditMixin,
    Base,
    TimestampMixin,
    UuidPkMixin,
    enum_values,
)
from boq.infrastructure.projects import ProjectModel


class SupplierModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "supplier"
    __table_args__ = (UniqueConstraint("org_id", "code", name="uq_supplier_org_code"),)

    org_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[SupplierStatus] = mapped_column(
        SAEnum(SupplierStatus, name="supplier_status", values_callable=enum_values),
        nullable=False,
        default=SupplierStatus.active,
    )


def _to_supplier(model: SupplierModel) -> Supplier:
    return Supplier(
        id=model.id,
        code=model.code,
        name=model.name,
        contact_email=model.contact_email,
        contact_phone=model.contact_phone,
        status=model.status,
    )


class SqlAlchemySupplierRepository(SupplierRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, *, org_id: UUID, draft: SupplierDraft, actor_id: UUID) -> Supplier:
        supplier = SupplierModel(
            org_id=org_id,
            code=draft.code,
            name=draft.name,
            contact_email=draft.contact_email,
            contact_phone=draft.contact_phone,
            status=SupplierStatus.active,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(supplier)
        await self._session.flush()
        return _to_supplier(supplier)

    async def get_for_org(self, *, org_id: UUID, supplier_id: UUID) -> Supplier | None:
        result = await self._session.execute(
            select(SupplierModel).where(
                SupplierModel.id == supplier_id, SupplierModel.org_id == org_id
            )
        )
        model = result.scalar_one_or_none()
        return _to_supplier(model) if model else None

    async def list_for_org(self, *, org_id: UUID) -> list[Supplier]:
        result = await self._session.execute(
            select(SupplierModel)
            .where(SupplierModel.org_id == org_id)
            .order_by(SupplierModel.code)
        )
        return [_to_supplier(m) for m in result.scalars().all()]

    async def code_exists(self, *, org_id: UUID, code: str) -> bool:
        result = await self._session.execute(
            select(func.count())
            .select_from(SupplierModel)
            .where(SupplierModel.org_id == org_id, SupplierModel.code == code)
        )
        return int(result.scalar_one()) > 0

    async def update(self, *, supplier: Supplier, actor_id: UUID) -> Supplier:
        model = await self._session.get(SupplierModel, supplier.id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("supplier disappeared")
        model.name = supplier.name
        model.contact_email = supplier.contact_email
        model.contact_phone = supplier.contact_phone
        model.status = supplier.status
        model.updated_by = actor_id
        await self._session.flush()
        return _to_supplier(model)


class RfqModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "rfq"

    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), index=True, nullable=False
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[RfqStatus] = mapped_column(
        SAEnum(RfqStatus, name="rfq_status", values_callable=enum_values),
        nullable=False,
        default=RfqStatus.draft,
    )
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class RfqLineModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "rfq_line"

    rfq_id: Mapped[UUID] = mapped_column(
        ForeignKey("rfq.id", ondelete="CASCADE"), index=True, nullable=False
    )
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    quantity: Mapped[float] = mapped_column(Numeric(18, 6, asdecimal=False), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


def _to_rfq(model: RfqModel, *, line_count: int) -> Rfq:
    return Rfq(
        id=model.id,
        project_id=model.project_id,
        code=model.code,
        title=model.title,
        status=model.status,
        line_count=line_count,
        row_version=model.row_version,
    )


def _to_rfq_line(model: RfqLineModel) -> RfqLine:
    return RfqLine(
        id=model.id,
        rfq_id=model.rfq_id,
        description=model.description,
        quantity=float(model.quantity),
        unit=model.unit,
        sort_order=model.sort_order,
    )


class SqlAlchemyRfqRepository(RfqRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _line_count(self, rfq_id: UUID) -> int:
        result = await self._session.execute(
            select(func.count()).select_from(RfqLineModel).where(RfqLineModel.rfq_id == rfq_id)
        )
        return int(result.scalar_one())

    async def create(self, *, project_id: UUID, draft: RfqDraft, actor_id: UUID) -> Rfq:
        rfq = RfqModel(
            project_id=project_id,
            code=draft.code,
            title=draft.title,
            status=RfqStatus.draft,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(rfq)
        await self._session.flush()
        return _to_rfq(rfq, line_count=0)

    async def get_for_org(self, *, org_id: UUID, rfq_id: UUID) -> Rfq | None:
        result = await self._session.execute(
            select(RfqModel)
            .join(ProjectModel, ProjectModel.id == RfqModel.project_id)
            .where(RfqModel.id == rfq_id, ProjectModel.org_id == org_id)
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return _to_rfq(model, line_count=await self._line_count(model.id))

    async def list_for_project(self, *, org_id: UUID, project_id: UUID) -> list[Rfq]:
        result = await self._session.execute(
            select(RfqModel)
            .join(ProjectModel, ProjectModel.id == RfqModel.project_id)
            .where(RfqModel.project_id == project_id, ProjectModel.org_id == org_id)
            .order_by(RfqModel.created_at.desc())
        )
        rfqs = list(result.scalars().all())
        if not rfqs:
            return []
        counts_result = await self._session.execute(
            select(RfqLineModel.rfq_id, func.count())
            .where(RfqLineModel.rfq_id.in_([r.id for r in rfqs]))
            .group_by(RfqLineModel.rfq_id)
        )
        counts = {rid: int(c) for rid, c in counts_result.all()}
        return [_to_rfq(r, line_count=counts.get(r.id, 0)) for r in rfqs]

    async def add_line(self, *, rfq_id: UUID, draft: RfqLineDraft) -> RfqLine:
        line = RfqLineModel(
            rfq_id=rfq_id,
            description=draft.description,
            quantity=draft.quantity,
            unit=draft.unit,
            sort_order=await self._line_count(rfq_id),
        )
        self._session.add(line)
        await self._session.flush()
        return _to_rfq_line(line)

    async def list_lines(self, rfq_id: UUID) -> list[RfqLine]:
        result = await self._session.execute(
            select(RfqLineModel)
            .where(RfqLineModel.rfq_id == rfq_id)
            .order_by(RfqLineModel.sort_order)
        )
        return [_to_rfq_line(m) for m in result.scalars().all()]

    async def set_status(self, *, rfq_id: UUID, status: RfqStatus, actor_id: UUID) -> Rfq:
        model = await self._session.get(RfqModel, rfq_id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("rfq disappeared")
        model.status = status
        model.updated_by = actor_id
        model.row_version += 1
        await self._session.flush()
        return _to_rfq(model, line_count=await self._line_count(rfq_id))


class QuoteModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "quote"

    rfq_id: Mapped[UUID] = mapped_column(
        ForeignKey("rfq.id", ondelete="CASCADE"), index=True, nullable=False
    )
    supplier_id: Mapped[UUID] = mapped_column(
        ForeignKey("supplier.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    status: Mapped[QuoteStatus] = mapped_column(
        SAEnum(QuoteStatus, name="quote_status", values_callable=enum_values),
        nullable=False,
        default=QuoteStatus.received,
    )
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class QuoteLineModel(UuidPkMixin, TimestampMixin, Base):
    __tablename__ = "quote_line"

    quote_id: Mapped[UUID] = mapped_column(
        ForeignKey("quote.id", ondelete="CASCADE"), index=True, nullable=False
    )
    rfq_line_id: Mapped[UUID] = mapped_column(
        ForeignKey("rfq_line.id", ondelete="CASCADE"), nullable=False
    )
    rate: Mapped[float] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=False)


def _to_quote(model: QuoteModel, *, supplier_name: str, total: float, line_count: int) -> Quote:
    return Quote(
        id=model.id,
        rfq_id=model.rfq_id,
        supplier_id=model.supplier_id,
        supplier_name=supplier_name,
        status=model.status,
        line_count=line_count,
        total=total,
        row_version=model.row_version,
    )


def _to_quote_line(model: QuoteLineModel) -> QuoteLine:
    return QuoteLine(
        id=model.id,
        quote_id=model.quote_id,
        rfq_line_id=model.rfq_line_id,
        rate=float(model.rate),
        amount=float(model.amount),
    )


class SqlAlchemyQuoteRepository(QuoteRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _totals(self, quote_id: UUID) -> tuple[float, int]:
        result = await self._session.execute(
            select(func.coalesce(func.sum(QuoteLineModel.amount), 0), func.count()).where(
                QuoteLineModel.quote_id == quote_id
            )
        )
        total, count = result.one()
        return float(total), int(count)

    async def create(
        self,
        *,
        rfq_id: UUID,
        supplier_id: UUID,
        supplier_name: str,
        lines: list[tuple[UUID, float, float]],
        actor_id: UUID,
    ) -> Quote:
        quote = QuoteModel(
            rfq_id=rfq_id,
            supplier_id=supplier_id,
            status=QuoteStatus.received,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(quote)
        await self._session.flush()
        total = 0.0
        for rfq_line_id, rate, amount in lines:
            self._session.add(
                QuoteLineModel(
                    quote_id=quote.id, rfq_line_id=rfq_line_id, rate=rate, amount=amount
                )
            )
            total += amount
        await self._session.flush()
        return _to_quote(quote, supplier_name=supplier_name, total=total, line_count=len(lines))

    async def list_for_rfq(self, rfq_id: UUID) -> list[Quote]:
        result = await self._session.execute(
            select(QuoteModel, SupplierModel.name)
            .join(SupplierModel, SupplierModel.id == QuoteModel.supplier_id)
            .where(QuoteModel.rfq_id == rfq_id)
            .order_by(QuoteModel.created_at)
        )
        quotes: list[Quote] = []
        for quote, supplier_name in result.all():
            total, count = await self._totals(quote.id)
            quotes.append(
                _to_quote(quote, supplier_name=supplier_name, total=total, line_count=count)
            )
        return quotes

    async def get(self, quote_id: UUID) -> Quote | None:
        result = await self._session.execute(
            select(QuoteModel, SupplierModel.name)
            .join(SupplierModel, SupplierModel.id == QuoteModel.supplier_id)
            .where(QuoteModel.id == quote_id)
        )
        row = result.one_or_none()
        if row is None:
            return None
        quote, supplier_name = row
        total, count = await self._totals(quote.id)
        return _to_quote(quote, supplier_name=supplier_name, total=total, line_count=count)

    async def list_lines(self, quote_id: UUID) -> list[QuoteLine]:
        result = await self._session.execute(
            select(QuoteLineModel)
            .where(QuoteLineModel.quote_id == quote_id)
            .order_by(QuoteLineModel.created_at)
        )
        return [_to_quote_line(m) for m in result.scalars().all()]

    async def set_status(
        self, *, quote_id: UUID, status: QuoteStatus, actor_id: UUID
    ) -> Quote:
        model = await self._session.get(QuoteModel, quote_id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("quote disappeared")
        model.status = status
        model.updated_by = actor_id
        model.row_version += 1
        await self._session.flush()
        supplier = await self._session.get(SupplierModel, model.supplier_id)
        total, count = await self._totals(quote_id)
        return _to_quote(
            model,
            supplier_name=supplier.name if supplier else "",
            total=total,
            line_count=count,
        )


class GoodsReceiptModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "goods_receipt"

    commitment_id: Mapped[UUID] = mapped_column(
        ForeignKey("commitment.id", ondelete="CASCADE"), index=True, nullable=False
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=False)
    received_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    # Optional auto stock-in target (M5.3). No DB FK — app-validated, like cost_control.boq_id.
    item_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    quantity: Mapped[float | None] = mapped_column(Numeric(18, 6, asdecimal=False), nullable=True)
    warehouse_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


def _to_goods_receipt(model: GoodsReceiptModel, *, commitment_code: str) -> GoodsReceipt:
    return GoodsReceipt(
        id=model.id,
        commitment_id=model.commitment_id,
        commitment_code=commitment_code,
        code=model.code,
        amount=float(model.amount),
        received_on=model.received_on,
        note=model.note,
        item_id=model.item_id,
        quantity=float(model.quantity) if model.quantity is not None else None,
        warehouse_id=model.warehouse_id,
        row_version=model.row_version,
    )


class SqlAlchemyGoodsReceiptRepository(GoodsReceiptRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, *, commitment_id: UUID, draft: GoodsReceiptDraft, actor_id: UUID
    ) -> GoodsReceipt:
        grn = GoodsReceiptModel(
            commitment_id=commitment_id,
            code=draft.code,
            amount=draft.amount,
            received_on=draft.received_on,
            note=draft.note,
            item_id=draft.item_id,
            quantity=draft.quantity,
            warehouse_id=draft.warehouse_id,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(grn)
        await self._session.flush()
        commitment = await self._session.get(CommitmentModel, commitment_id)
        return _to_goods_receipt(grn, commitment_code=commitment.code if commitment else "")

    async def list_for_commitment(self, commitment_id: UUID) -> list[GoodsReceipt]:
        result = await self._session.execute(
            select(GoodsReceiptModel, CommitmentModel.code)
            .join(CommitmentModel, CommitmentModel.id == GoodsReceiptModel.commitment_id)
            .where(GoodsReceiptModel.commitment_id == commitment_id)
            .order_by(GoodsReceiptModel.created_at)
        )
        return [_to_goods_receipt(g, commitment_code=code) for g, code in result.all()]

    async def list_for_cost_control(self, cost_control_id: UUID) -> list[GoodsReceipt]:
        result = await self._session.execute(
            select(GoodsReceiptModel, CommitmentModel.code)
            .join(CommitmentModel, CommitmentModel.id == GoodsReceiptModel.commitment_id)
            .where(CommitmentModel.cost_control_id == cost_control_id)
            .order_by(GoodsReceiptModel.created_at)
        )
        return [_to_goods_receipt(g, commitment_code=code) for g, code in result.all()]

    async def list_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[GoodsReceipt]:
        result = await self._session.execute(
            select(GoodsReceiptModel, CommitmentModel.code)
            .join(CommitmentModel, CommitmentModel.id == GoodsReceiptModel.commitment_id)
            .join(CostControlModel, CostControlModel.id == CommitmentModel.cost_control_id)
            .join(ProjectModel, ProjectModel.id == CostControlModel.project_id)
            .where(CostControlModel.project_id == project_id, ProjectModel.org_id == org_id)
            .order_by(GoodsReceiptModel.created_at)
        )
        return [_to_goods_receipt(g, commitment_code=code) for g, code in result.all()]


class SupplierInvoiceModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "supplier_invoice"

    commitment_id: Mapped[UUID] = mapped_column(
        ForeignKey("commitment.id", ondelete="CASCADE"), index=True, nullable=False
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=False)
    status: Mapped[SupplierInvoiceStatus] = mapped_column(
        SAEnum(
            SupplierInvoiceStatus, name="supplier_invoice_status", values_callable=enum_values
        ),
        nullable=False,
        default=SupplierInvoiceStatus.received,
    )
    invoice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    withholding_tax_rate: Mapped[float] = mapped_column(
        Numeric(7, 4, asdecimal=False), nullable=False, default=0
    )
    retention_rate: Mapped[float] = mapped_column(
        Numeric(7, 4, asdecimal=False), nullable=False, default=0
    )
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


def _to_supplier_invoice(
    model: SupplierInvoiceModel, *, commitment_code: str, paid_total: float = 0.0
) -> SupplierInvoice:
    return SupplierInvoice(
        id=model.id,
        commitment_id=model.commitment_id,
        commitment_code=commitment_code,
        code=model.code,
        amount=float(model.amount),
        status=model.status,
        invoice_date=model.invoice_date,
        note=model.note,
        withholding_tax_rate=float(model.withholding_tax_rate),
        retention_rate=float(model.retention_rate),
        created_by=model.created_by,
        paid_total=paid_total,
        row_version=model.row_version,
    )


class SqlAlchemySupplierInvoiceRepository(SupplierInvoiceRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, *, commitment_id: UUID, draft: SupplierInvoiceDraft, actor_id: UUID
    ) -> SupplierInvoice:
        invoice = SupplierInvoiceModel(
            commitment_id=commitment_id,
            code=draft.code,
            amount=draft.amount,
            status=SupplierInvoiceStatus.received,
            invoice_date=draft.invoice_date,
            note=draft.note,
            withholding_tax_rate=draft.withholding_tax_rate,
            retention_rate=draft.retention_rate,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(invoice)
        await self._session.flush()
        commitment = await self._session.get(CommitmentModel, commitment_id)
        return _to_supplier_invoice(invoice, commitment_code=commitment.code if commitment else "")

    async def list_for_cost_control(self, cost_control_id: UUID) -> list[SupplierInvoice]:
        result = await self._session.execute(
            select(SupplierInvoiceModel, CommitmentModel.code)
            .join(CommitmentModel, CommitmentModel.id == SupplierInvoiceModel.commitment_id)
            .where(CommitmentModel.cost_control_id == cost_control_id)
            .order_by(SupplierInvoiceModel.created_at)
        )
        rows = result.all()
        paid = await _paid_totals(self._session, [i.id for i, _ in rows])
        return [
            _to_supplier_invoice(i, commitment_code=code, paid_total=paid.get(i.id, 0.0))
            for i, code in rows
        ]

    async def list_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[SupplierInvoice]:
        result = await self._session.execute(
            select(SupplierInvoiceModel, CommitmentModel.code)
            .join(CommitmentModel, CommitmentModel.id == SupplierInvoiceModel.commitment_id)
            .join(CostControlModel, CostControlModel.id == CommitmentModel.cost_control_id)
            .join(ProjectModel, ProjectModel.id == CostControlModel.project_id)
            .where(CostControlModel.project_id == project_id, ProjectModel.org_id == org_id)
            .order_by(SupplierInvoiceModel.created_at)
        )
        rows = result.all()
        paid = await _paid_totals(self._session, [i.id for i, _ in rows])
        return [
            _to_supplier_invoice(i, commitment_code=code, paid_total=paid.get(i.id, 0.0))
            for i, code in rows
        ]

    async def get(self, invoice_id: UUID) -> SupplierInvoice | None:
        result = await self._session.execute(
            select(SupplierInvoiceModel, CommitmentModel.code)
            .join(CommitmentModel, CommitmentModel.id == SupplierInvoiceModel.commitment_id)
            .where(SupplierInvoiceModel.id == invoice_id)
        )
        row = result.one_or_none()
        if row is None:
            return None
        invoice, code = row
        paid = await _paid_totals(self._session, [invoice.id])
        return _to_supplier_invoice(
            invoice, commitment_code=code, paid_total=paid.get(invoice.id, 0.0)
        )

    async def set_status(
        self, *, invoice_id: UUID, status: SupplierInvoiceStatus, actor_id: UUID
    ) -> SupplierInvoice:
        model = await self._session.get(SupplierInvoiceModel, invoice_id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("supplier invoice disappeared")
        model.status = status
        model.updated_by = actor_id
        model.row_version += 1
        await self._session.flush()
        commitment = await self._session.get(CommitmentModel, model.commitment_id)
        return _to_supplier_invoice(model, commitment_code=commitment.code if commitment else "")


class SupplierPaymentModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "supplier_payment"

    supplier_invoice_id: Mapped[UUID] = mapped_column(
        ForeignKey("supplier_invoice.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kind: Mapped[PaymentKind] = mapped_column(
        SAEnum(PaymentKind, name="supplier_payment_kind", values_callable=enum_values),
        nullable=False,
    )
    amount: Mapped[float] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=False)
    paid_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str] = mapped_column(String(1000), nullable=False, default="")


def _to_supplier_payment(model: SupplierPaymentModel) -> SupplierPayment:
    return SupplierPayment(
        id=model.id,
        supplier_invoice_id=model.supplier_invoice_id,
        kind=model.kind,
        amount=float(model.amount),
        paid_on=model.paid_on,
        note=model.note,
    )


async def _paid_totals(session: AsyncSession, invoice_ids: list[UUID]) -> dict[UUID, float]:
    """Σ payments per invoice id (derives the invoice's paid_total)."""
    if not invoice_ids:
        return {}
    result = await session.execute(
        select(
            SupplierPaymentModel.supplier_invoice_id,
            func.coalesce(func.sum(SupplierPaymentModel.amount), 0),
        )
        .where(SupplierPaymentModel.supplier_invoice_id.in_(invoice_ids))
        .group_by(SupplierPaymentModel.supplier_invoice_id)
    )
    return {invoice_id: float(total) for invoice_id, total in result.all()}


class SqlAlchemySupplierPaymentRepository(SupplierPaymentRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, *, invoice_id: UUID, draft: SupplierPaymentDraft, actor_id: UUID
    ) -> SupplierPayment:
        payment = SupplierPaymentModel(
            supplier_invoice_id=invoice_id,
            kind=draft.kind,
            amount=draft.amount,
            paid_on=draft.paid_on,
            note=draft.note,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(payment)
        await self._session.flush()
        return _to_supplier_payment(payment)

    async def list_for_invoice(self, invoice_id: UUID) -> list[SupplierPayment]:
        result = await self._session.execute(
            select(SupplierPaymentModel)
            .where(SupplierPaymentModel.supplier_invoice_id == invoice_id)
            .order_by(SupplierPaymentModel.created_at)
        )
        return [_to_supplier_payment(m) for m in result.scalars().all()]


class ProgressClaimModel(UuidPkMixin, AuditMixin, Base):
    __tablename__ = "progress_claim"

    commitment_id: Mapped[UUID] = mapped_column(
        ForeignKey("commitment.id", ondelete="CASCADE"), index=True, nullable=False
    )
    period: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    cumulative_pct: Mapped[float] = mapped_column(Numeric(7, 4, asdecimal=False), nullable=False)
    gross_amount: Mapped[float] = mapped_column(Numeric(18, 4, asdecimal=False), nullable=False)
    retention_rate: Mapped[float] = mapped_column(
        Numeric(7, 4, asdecimal=False), nullable=False, default=0
    )
    status: Mapped[ProgressClaimStatus] = mapped_column(
        SAEnum(ProgressClaimStatus, name="progress_claim_status", values_callable=enum_values),
        nullable=False,
        default=ProgressClaimStatus.draft,
    )
    approved_on: Mapped[date | None] = mapped_column(Date, nullable=True)


def _to_progress_claim(model: ProgressClaimModel, *, commitment_code: str) -> ProgressClaim:
    return ProgressClaim(
        id=model.id,
        commitment_id=model.commitment_id,
        commitment_code=commitment_code,
        period=model.period,
        cumulative_pct=float(model.cumulative_pct),
        gross_amount=float(model.gross_amount),
        retention_rate=float(model.retention_rate),
        status=model.status,
        approved_on=model.approved_on,
    )


class SqlAlchemyProgressClaimRepository(ProgressClaimRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, *, commitment_id: UUID, draft: ProgressClaimDraft, gross_amount: float, actor_id: UUID
    ) -> ProgressClaim:
        claim = ProgressClaimModel(
            commitment_id=commitment_id,
            period=draft.period,
            cumulative_pct=draft.cumulative_pct,
            gross_amount=gross_amount,
            retention_rate=draft.retention_rate,
            status=ProgressClaimStatus.draft,
            created_by=actor_id,
            updated_by=actor_id,
        )
        self._session.add(claim)
        await self._session.flush()
        commitment = await self._session.get(CommitmentModel, commitment_id)
        return _to_progress_claim(claim, commitment_code=commitment.code if commitment else "")

    async def list_for_commitment(self, commitment_id: UUID) -> list[ProgressClaim]:
        result = await self._session.execute(
            select(ProgressClaimModel, CommitmentModel.code)
            .join(CommitmentModel, CommitmentModel.id == ProgressClaimModel.commitment_id)
            .where(ProgressClaimModel.commitment_id == commitment_id)
            .order_by(ProgressClaimModel.created_at)
        )
        return [_to_progress_claim(c, commitment_code=code) for c, code in result.all()]

    async def list_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[ProgressClaim]:
        result = await self._session.execute(
            select(ProgressClaimModel, CommitmentModel.code)
            .join(CommitmentModel, CommitmentModel.id == ProgressClaimModel.commitment_id)
            .join(CostControlModel, CostControlModel.id == CommitmentModel.cost_control_id)
            .join(ProjectModel, ProjectModel.id == CostControlModel.project_id)
            .where(CostControlModel.project_id == project_id, ProjectModel.org_id == org_id)
            .order_by(ProgressClaimModel.created_at)
        )
        return [_to_progress_claim(c, commitment_code=code) for c, code in result.all()]

    async def get(self, claim_id: UUID) -> ProgressClaim | None:
        result = await self._session.execute(
            select(ProgressClaimModel, CommitmentModel.code)
            .join(CommitmentModel, CommitmentModel.id == ProgressClaimModel.commitment_id)
            .where(ProgressClaimModel.id == claim_id)
        )
        row = result.one_or_none()
        if row is None:
            return None
        claim, code = row
        return _to_progress_claim(claim, commitment_code=code)

    async def max_approved_pct(self, commitment_id: UUID) -> float:
        result = await self._session.execute(
            select(func.coalesce(func.max(ProgressClaimModel.cumulative_pct), 0)).where(
                ProgressClaimModel.commitment_id == commitment_id,
                ProgressClaimModel.status == ProgressClaimStatus.approved,
            )
        )
        return float(result.scalar_one())

    async def set_status(
        self,
        *,
        claim_id: UUID,
        status: ProgressClaimStatus,
        approved_on: date | None,
        actor_id: UUID,
    ) -> ProgressClaim:
        model = await self._session.get(ProgressClaimModel, claim_id)
        if model is None:  # pragma: no cover — caller loads first
            raise ValueError("progress claim disappeared")
        model.status = status
        model.approved_on = approved_on
        model.updated_by = actor_id
        await self._session.flush()
        commitment = await self._session.get(CommitmentModel, model.commitment_id)
        return _to_progress_claim(model, commitment_code=commitment.code if commitment else "")
