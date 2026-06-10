"""Procurement use cases: the Supplier master (create / list / get / update); ports."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from boq.application.boq import AuditLogRepository
from boq.application.cost_control import CostControlRepository, CostEntryDraft
from boq.application.inventory import StockService
from boq.application.projects import ProjectRepository
from boq.domain.cost_control import CommitmentNotFound, CostControlNotFound
from boq.domain.identity.entities import Role
from boq.domain.inventory import StockMoveKind
from boq.domain.procurement import (
    GoodsReceipt,
    InvalidProgress,
    PaymentExceedsPayable,
    PaymentKind,
    ProgressClaim,
    ProgressClaimNotFound,
    ProgressClaimNotPending,
    ProgressClaimStatus,
    Quote,
    QuoteLine,
    QuoteNotFound,
    QuoteStatus,
    Rfq,
    RfqLine,
    RfqLineNotFound,
    RfqNotFound,
    RfqStatus,
    SelfApprovalForbidden,
    Supplier,
    SupplierCodeConflict,
    SupplierInvoice,
    SupplierInvoiceNotApproved,
    SupplierInvoiceNotFound,
    SupplierInvoiceNotPending,
    SupplierInvoiceStatus,
    SupplierNotFound,
    SupplierPayment,
    SupplierStatus,
)
from boq.domain.projects import ProjectNotFound


@dataclass(slots=True)
class SupplierDraft:
    code: str
    name: str
    contact_email: str | None = None
    contact_phone: str | None = None


class SupplierRepository(ABC):
    @abstractmethod
    async def create(self, *, org_id: UUID, draft: SupplierDraft, actor_id: UUID) -> Supplier: ...

    @abstractmethod
    async def get_for_org(self, *, org_id: UUID, supplier_id: UUID) -> Supplier | None: ...

    @abstractmethod
    async def list_for_org(self, *, org_id: UUID) -> list[Supplier]: ...

    @abstractmethod
    async def code_exists(self, *, org_id: UUID, code: str) -> bool: ...

    @abstractmethod
    async def update(self, *, supplier: Supplier, actor_id: UUID) -> Supplier: ...


class SupplierService:
    def __init__(self, *, suppliers: SupplierRepository, audit: AuditLogRepository) -> None:
        self._suppliers = suppliers
        self._audit = audit

    async def create_supplier(
        self, *, org_id: UUID, draft: SupplierDraft, actor_id: UUID
    ) -> Supplier:
        if await self._suppliers.code_exists(org_id=org_id, code=draft.code):
            raise SupplierCodeConflict
        supplier = await self._suppliers.create(org_id=org_id, draft=draft, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="supplier.create",
            entity_type="supplier",
            entity_id=supplier.id,
            before={},
            after={"code": supplier.code, "name": supplier.name},
        )
        return supplier

    async def list_suppliers(self, *, org_id: UUID) -> list[Supplier]:
        return await self._suppliers.list_for_org(org_id=org_id)

    async def get_supplier(self, *, org_id: UUID, supplier_id: UUID) -> Supplier:
        supplier = await self._suppliers.get_for_org(org_id=org_id, supplier_id=supplier_id)
        if supplier is None:
            raise SupplierNotFound
        return supplier

    async def update_supplier(
        self,
        *,
        org_id: UUID,
        supplier_id: UUID,
        actor_id: UUID,
        name: str | None = None,
        contact_email: str | None = None,
        contact_phone: str | None = None,
        status: SupplierStatus | None = None,
    ) -> Supplier:
        supplier = await self.get_supplier(org_id=org_id, supplier_id=supplier_id)
        if name is not None:
            supplier.name = name
        if contact_email is not None:
            supplier.contact_email = contact_email
        if contact_phone is not None:
            supplier.contact_phone = contact_phone
        if status is not None:
            supplier.status = status
        updated = await self._suppliers.update(supplier=supplier, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="supplier.update",
            entity_type="supplier",
            entity_id=supplier_id,
            before={},
            after={"name": updated.name, "status": updated.status.value},
        )
        return updated


@dataclass(slots=True)
class RfqLineDraft:
    description: str
    quantity: float
    unit: str


@dataclass(slots=True)
class RfqDraft:
    code: str
    title: str


class RfqRepository(ABC):
    @abstractmethod
    async def create(self, *, project_id: UUID, draft: RfqDraft, actor_id: UUID) -> Rfq: ...

    @abstractmethod
    async def get_for_org(self, *, org_id: UUID, rfq_id: UUID) -> Rfq | None: ...

    @abstractmethod
    async def list_for_project(self, *, org_id: UUID, project_id: UUID) -> list[Rfq]: ...

    @abstractmethod
    async def add_line(self, *, rfq_id: UUID, draft: RfqLineDraft) -> RfqLine: ...

    @abstractmethod
    async def list_lines(self, rfq_id: UUID) -> list[RfqLine]: ...

    @abstractmethod
    async def set_status(self, *, rfq_id: UUID, status: RfqStatus, actor_id: UUID) -> Rfq: ...


class RfqService:
    def __init__(
        self,
        *,
        rfqs: RfqRepository,
        projects: ProjectRepository,
        audit: AuditLogRepository,
    ) -> None:
        self._rfqs = rfqs
        self._projects = projects
        self._audit = audit

    async def create_rfq(
        self, *, org_id: UUID, project_id: UUID, draft: RfqDraft, actor_id: UUID
    ) -> Rfq:
        if await self._projects.get(org_id=org_id, project_id=project_id) is None:
            raise ProjectNotFound
        rfq = await self._rfqs.create(project_id=project_id, draft=draft, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="rfq.create",
            entity_type="rfq",
            entity_id=rfq.id,
            before={},
            after={"code": rfq.code, "title": rfq.title},
        )
        return rfq

    async def list_rfqs(self, *, org_id: UUID, project_id: UUID) -> list[Rfq]:
        return await self._rfqs.list_for_project(org_id=org_id, project_id=project_id)

    async def get_rfq(self, *, org_id: UUID, rfq_id: UUID) -> Rfq:
        rfq = await self._rfqs.get_for_org(org_id=org_id, rfq_id=rfq_id)
        if rfq is None:
            raise RfqNotFound
        return rfq

    async def add_line(
        self, *, org_id: UUID, rfq_id: UUID, draft: RfqLineDraft, actor_id: UUID
    ) -> RfqLine:
        await self.get_rfq(org_id=org_id, rfq_id=rfq_id)
        line = await self._rfqs.add_line(rfq_id=rfq_id, draft=draft)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="rfq.add_line",
            entity_type="rfq",
            entity_id=rfq_id,
            before={},
            after={"description": draft.description, "quantity": draft.quantity},
        )
        return line

    async def list_lines(self, *, org_id: UUID, rfq_id: UUID) -> list[RfqLine]:
        await self.get_rfq(org_id=org_id, rfq_id=rfq_id)
        return await self._rfqs.list_lines(rfq_id)

    async def set_status(
        self, *, org_id: UUID, rfq_id: UUID, status: RfqStatus, actor_id: UUID
    ) -> Rfq:
        await self.get_rfq(org_id=org_id, rfq_id=rfq_id)
        rfq = await self._rfqs.set_status(rfq_id=rfq_id, status=status, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="rfq.set_status",
            entity_type="rfq",
            entity_id=rfq_id,
            before={},
            after={"status": status.value},
        )
        return rfq


@dataclass(slots=True)
class QuoteLineDraft:
    rfq_line_id: UUID
    rate: float


@dataclass(slots=True)
class QuoteDraft:
    supplier_id: UUID
    lines: list[QuoteLineDraft]


class QuoteRepository(ABC):
    @abstractmethod
    async def create(
        self,
        *,
        rfq_id: UUID,
        supplier_id: UUID,
        supplier_name: str,
        lines: list[tuple[UUID, float, float]],  # (rfq_line_id, rate, amount)
        actor_id: UUID,
    ) -> Quote: ...

    @abstractmethod
    async def list_for_rfq(self, rfq_id: UUID) -> list[Quote]: ...

    @abstractmethod
    async def get(self, quote_id: UUID) -> Quote | None: ...

    @abstractmethod
    async def list_lines(self, quote_id: UUID) -> list[QuoteLine]: ...

    @abstractmethod
    async def set_status(
        self, *, quote_id: UUID, status: QuoteStatus, actor_id: UUID
    ) -> Quote: ...


class QuoteService:
    def __init__(
        self,
        *,
        quotes: QuoteRepository,
        rfqs: RfqRepository,
        suppliers: SupplierRepository,
        audit: AuditLogRepository,
    ) -> None:
        self._quotes = quotes
        self._rfqs = rfqs
        self._suppliers = suppliers
        self._audit = audit

    async def create_quote(
        self, *, org_id: UUID, rfq_id: UUID, draft: QuoteDraft, actor_id: UUID
    ) -> Quote:
        if await self._rfqs.get_for_org(org_id=org_id, rfq_id=rfq_id) is None:
            raise RfqNotFound
        supplier = await self._suppliers.get_for_org(org_id=org_id, supplier_id=draft.supplier_id)
        if supplier is None:
            raise SupplierNotFound
        qty_by_line = {line.id: line.quantity for line in await self._rfqs.list_lines(rfq_id)}
        priced: list[tuple[UUID, float, float]] = []
        for line in draft.lines:
            if line.rfq_line_id not in qty_by_line:
                raise RfqLineNotFound
            priced.append((line.rfq_line_id, line.rate, qty_by_line[line.rfq_line_id] * line.rate))
        quote = await self._quotes.create(
            rfq_id=rfq_id,
            supplier_id=draft.supplier_id,
            supplier_name=supplier.name,
            lines=priced,
            actor_id=actor_id,
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="quote.create",
            entity_type="quote",
            entity_id=quote.id,
            before={},
            after={
                "rfq_id": str(rfq_id),
                "supplier_id": str(draft.supplier_id),
                "total": quote.total,
            },
        )
        return quote

    async def list_quotes(self, *, org_id: UUID, rfq_id: UUID) -> list[Quote]:
        if await self._rfqs.get_for_org(org_id=org_id, rfq_id=rfq_id) is None:
            raise RfqNotFound
        return await self._quotes.list_for_rfq(rfq_id)

    async def get_quote(self, *, org_id: UUID, quote_id: UUID) -> Quote:
        quote = await self._quotes.get(quote_id)
        if quote is None:
            raise QuoteNotFound
        # Org ownership is enforced through the quote's RFQ (project → org).
        if await self._rfqs.get_for_org(org_id=org_id, rfq_id=quote.rfq_id) is None:
            raise QuoteNotFound
        return quote

    async def list_quote_lines(self, *, org_id: UUID, quote_id: UUID) -> list[QuoteLine]:
        await self.get_quote(org_id=org_id, quote_id=quote_id)
        return await self._quotes.list_lines(quote_id)

    async def award_quote(self, *, org_id: UUID, quote_id: UUID, actor_id: UUID) -> Quote:
        quote = await self.get_quote(org_id=org_id, quote_id=quote_id)
        awarded = await self._quotes.set_status(
            quote_id=quote_id, status=QuoteStatus.awarded, actor_id=actor_id
        )
        # Awarding one quote rejects the other open quotes and closes the RFQ.
        for sibling in await self._quotes.list_for_rfq(quote.rfq_id):
            if sibling.id != quote_id and sibling.status is QuoteStatus.received:
                await self._quotes.set_status(
                    quote_id=sibling.id, status=QuoteStatus.rejected, actor_id=actor_id
                )
        await self._rfqs.set_status(
            rfq_id=quote.rfq_id, status=RfqStatus.closed, actor_id=actor_id
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="quote.award",
            entity_type="quote",
            entity_id=quote_id,
            before={},
            after={"rfq_id": str(quote.rfq_id), "supplier_id": str(quote.supplier_id)},
        )
        return awarded


@dataclass(slots=True)
class GoodsReceiptDraft:
    code: str
    amount: float
    received_on: date | None = None
    note: str = ""
    # Optional auto stock-in (M5.3): when all three are set, the GRN posts a `receipt` stock move.
    item_id: UUID | None = None
    quantity: float | None = None
    warehouse_id: UUID | None = None


class GoodsReceiptRepository(ABC):
    @abstractmethod
    async def create(
        self, *, commitment_id: UUID, draft: GoodsReceiptDraft, actor_id: UUID
    ) -> GoodsReceipt: ...

    @abstractmethod
    async def list_for_commitment(self, commitment_id: UUID) -> list[GoodsReceipt]: ...

    @abstractmethod
    async def list_for_cost_control(self, cost_control_id: UUID) -> list[GoodsReceipt]: ...

    @abstractmethod
    async def list_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[GoodsReceipt]: ...


class GoodsReceiptService:
    def __init__(
        self,
        *,
        goods_receipts: GoodsReceiptRepository,
        cost_controls: CostControlRepository,
        stock: StockService,
        audit: AuditLogRepository,
    ) -> None:
        self._goods_receipts = goods_receipts
        self._cost_controls = cost_controls
        self._stock = stock
        self._audit = audit

    async def create_goods_receipt(
        self, *, org_id: UUID, commitment_id: UUID, draft: GoodsReceiptDraft, actor_id: UUID
    ) -> GoodsReceipt:
        if (
            await self._cost_controls.get_commitment_for_org(
                org_id=org_id, commitment_id=commitment_id
            )
            is None
        ):
            raise CommitmentNotFound
        grn = await self._goods_receipts.create(
            commitment_id=commitment_id, draft=draft, actor_id=actor_id
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="goods_receipt.create",
            entity_type="goods_receipt",
            entity_id=grn.id,
            before={},
            after={"commitment_id": str(commitment_id), "code": draft.code, "amount": draft.amount},
        )
        # Auto stock-in (M5.3): when the GRN names an item + quantity + warehouse, post a `receipt`
        # move at unit cost = amount / quantity. Same session as the GRN, so it is atomic — an
        # invalid item/warehouse raises and rolls the GRN back too. Reuses StockService validation.
        if draft.item_id is not None and draft.warehouse_id is not None and draft.quantity:
            await self._stock.record_move(
                org_id=org_id,
                item_id=draft.item_id,
                warehouse_id=draft.warehouse_id,
                kind=StockMoveKind.receipt,
                quantity=draft.quantity,
                unit_cost=draft.amount / draft.quantity,
                occurred_on=draft.received_on,
                note=draft.note,
                actor_id=actor_id,
                reference=f"GRN {draft.code}",
            )
        return grn

    async def list_for_commitment(
        self, *, org_id: UUID, commitment_id: UUID
    ) -> list[GoodsReceipt]:
        if (
            await self._cost_controls.get_commitment_for_org(
                org_id=org_id, commitment_id=commitment_id
            )
            is None
        ):
            raise CommitmentNotFound
        return await self._goods_receipts.list_for_commitment(commitment_id)

    async def list_for_cost_control(
        self, *, org_id: UUID, cost_control_id: UUID
    ) -> list[GoodsReceipt]:
        if (
            await self._cost_controls.get_for_org(org_id=org_id, cost_control_id=cost_control_id)
            is None
        ):
            raise CostControlNotFound
        return await self._goods_receipts.list_for_cost_control(cost_control_id)

    async def list_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[GoodsReceipt]:
        """All goods receipts across the project's cost controls. Org-scoped by the repo join."""
        return await self._goods_receipts.list_for_project(org_id=org_id, project_id=project_id)


@dataclass(slots=True)
class SupplierInvoiceDraft:
    code: str
    amount: float
    invoice_date: date | None = None
    note: str = ""
    withholding_tax_rate: float = 0.0
    retention_rate: float = 0.0


class SupplierInvoiceRepository(ABC):
    @abstractmethod
    async def create(
        self, *, commitment_id: UUID, draft: SupplierInvoiceDraft, actor_id: UUID
    ) -> SupplierInvoice: ...

    @abstractmethod
    async def list_for_cost_control(self, cost_control_id: UUID) -> list[SupplierInvoice]: ...

    @abstractmethod
    async def list_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[SupplierInvoice]: ...

    @abstractmethod
    async def get(self, invoice_id: UUID) -> SupplierInvoice | None: ...

    @abstractmethod
    async def set_status(
        self, *, invoice_id: UUID, status: SupplierInvoiceStatus, actor_id: UUID
    ) -> SupplierInvoice: ...


class SupplierInvoiceService:
    def __init__(
        self,
        *,
        invoices: SupplierInvoiceRepository,
        cost_controls: CostControlRepository,
        audit: AuditLogRepository,
    ) -> None:
        self._invoices = invoices
        self._cost_controls = cost_controls
        self._audit = audit

    async def create_invoice(
        self, *, org_id: UUID, commitment_id: UUID, draft: SupplierInvoiceDraft, actor_id: UUID
    ) -> SupplierInvoice:
        if (
            await self._cost_controls.get_commitment_for_org(
                org_id=org_id, commitment_id=commitment_id
            )
            is None
        ):
            raise CommitmentNotFound
        invoice = await self._invoices.create(
            commitment_id=commitment_id, draft=draft, actor_id=actor_id
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="supplier_invoice.create",
            entity_type="supplier_invoice",
            entity_id=invoice.id,
            before={},
            after={"commitment_id": str(commitment_id), "code": draft.code, "amount": draft.amount},
        )
        return invoice

    async def list_invoices(
        self, *, org_id: UUID, cost_control_id: UUID
    ) -> list[SupplierInvoice]:
        if (
            await self._cost_controls.get_for_org(org_id=org_id, cost_control_id=cost_control_id)
            is None
        ):
            raise CostControlNotFound
        return await self._invoices.list_for_cost_control(cost_control_id)

    async def list_invoices_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[SupplierInvoice]:
        """All supplier invoices across the project's cost controls. Org-scoped by the repo join."""
        return await self._invoices.list_for_project(org_id=org_id, project_id=project_id)

    async def get_invoice(self, *, org_id: UUID, invoice_id: UUID) -> SupplierInvoice:
        invoice = await self._invoices.get(invoice_id)
        if invoice is None:
            raise SupplierInvoiceNotFound
        if (
            await self._cost_controls.get_commitment_for_org(
                org_id=org_id, commitment_id=invoice.commitment_id
            )
            is None
        ):
            raise SupplierInvoiceNotFound
        return invoice

    async def approve_invoice(
        self, *, org_id: UUID, invoice_id: UUID, actor_id: UUID, actor_role: Role = Role.admin
    ) -> SupplierInvoice:
        invoice = await self.get_invoice(org_id=org_id, invoice_id=invoice_id)
        if invoice.status is not SupplierInvoiceStatus.received:
            raise SupplierInvoiceNotPending
        # Segregation of duties (maker-checker): the recorder of an invoice may not approve it for
        # payment — a different user must. ``admin`` is exempt (break-glass). Defaults to admin so
        # existing internal callers are unaffected; the API always passes the caller's real role.
        if actor_role is not Role.admin and invoice.created_by == actor_id:
            raise SelfApprovalForbidden
        commitment = await self._cost_controls.get_commitment_for_org(
            org_id=org_id, commitment_id=invoice.commitment_id
        )
        assert commitment is not None  # validated by get_invoice above
        approved = await self._invoices.set_status(
            invoice_id=invoice_id, status=SupplierInvoiceStatus.approved, actor_id=actor_id
        )
        # Post the invoiced amount as Cost Control actuals, split across the commitment's lines in
        # proportion to each line's committed amount — preserving the budget line + L/M/E category.
        if commitment.total > 0:
            for line in await self._cost_controls.list_lines_for_commitment(invoice.commitment_id):
                allocated = invoice.amount * (line.amount / commitment.total)
                await self._cost_controls.add_cost_entry(
                    cost_control_id=commitment.cost_control_id,
                    draft=CostEntryDraft(
                        cost_control_line_id=line.cost_control_line_id,
                        category=line.category,
                        description=f"Invoice {invoice.code}",
                        amount=allocated,
                        occurred_on=invoice.invoice_date,
                    ),
                )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="supplier_invoice.approve",
            entity_type="supplier_invoice",
            entity_id=invoice_id,
            before={"status": SupplierInvoiceStatus.received.value},
            after={"status": SupplierInvoiceStatus.approved.value, "posted_actual": invoice.amount},
        )
        return approved

    async def reject_invoice(
        self, *, org_id: UUID, invoice_id: UUID, actor_id: UUID
    ) -> SupplierInvoice:
        invoice = await self.get_invoice(org_id=org_id, invoice_id=invoice_id)
        if invoice.status is not SupplierInvoiceStatus.received:
            raise SupplierInvoiceNotPending
        rejected = await self._invoices.set_status(
            invoice_id=invoice_id, status=SupplierInvoiceStatus.rejected, actor_id=actor_id
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="supplier_invoice.reject",
            entity_type="supplier_invoice",
            entity_id=invoice_id,
            before={"status": SupplierInvoiceStatus.received.value},
            after={"status": SupplierInvoiceStatus.rejected.value},
        )
        return rejected


@dataclass(slots=True)
class SupplierPaymentDraft:
    kind: PaymentKind
    amount: float
    paid_on: date | None = None
    note: str = ""


class SupplierPaymentRepository(ABC):
    @abstractmethod
    async def create(
        self, *, invoice_id: UUID, draft: SupplierPaymentDraft, actor_id: UUID
    ) -> SupplierPayment: ...

    @abstractmethod
    async def list_for_invoice(self, invoice_id: UUID) -> list[SupplierPayment]: ...


class SupplierPaymentService:
    """AP payments (ADR-027): cash paid against an approved supplier invoice — the net payment and,
    later, the retention release. ``paid_total``/``outstanding`` on the invoice are derived."""

    def __init__(
        self,
        *,
        payments: SupplierPaymentRepository,
        invoices: SupplierInvoiceRepository,
        cost_controls: CostControlRepository,
        audit: AuditLogRepository,
    ) -> None:
        self._payments = payments
        self._invoices = invoices
        self._cost_controls = cost_controls
        self._audit = audit

    async def _require_invoice(self, *, org_id: UUID, invoice_id: UUID) -> SupplierInvoice:
        invoice = await self._invoices.get(invoice_id)
        if invoice is None:
            raise SupplierInvoiceNotFound
        # Org scope: the invoice's commitment must belong to this org.
        if (
            await self._cost_controls.get_commitment_for_org(
                org_id=org_id, commitment_id=invoice.commitment_id
            )
            is None
        ):
            raise SupplierInvoiceNotFound
        return invoice

    async def record_payment(
        self, *, org_id: UUID, invoice_id: UUID, draft: SupplierPaymentDraft, actor_id: UUID
    ) -> SupplierPayment:
        invoice = await self._require_invoice(org_id=org_id, invoice_id=invoice_id)
        if invoice.status is not SupplierInvoiceStatus.approved:
            raise SupplierInvoiceNotApproved
        if draft.amount <= 0 or invoice.paid_total + draft.amount > invoice.payable_total + 0.005:
            raise PaymentExceedsPayable
        payment = await self._payments.create(
            invoice_id=invoice_id, draft=draft, actor_id=actor_id
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="supplier_payment.record",
            entity_type="supplier_payment",
            entity_id=payment.id,
            before={},
            after={
                "supplier_invoice_id": str(invoice_id),
                "kind": draft.kind.value,
                "amount": draft.amount,
            },
        )
        return payment

    async def list_payments(
        self, *, org_id: UUID, invoice_id: UUID
    ) -> list[SupplierPayment]:
        await self._require_invoice(org_id=org_id, invoice_id=invoice_id)
        return await self._payments.list_for_invoice(invoice_id)


@dataclass(slots=True)
class ProgressClaimDraft:
    period: str
    cumulative_pct: float
    retention_rate: float = 0.0


class ProgressClaimRepository(ABC):
    @abstractmethod
    async def create(
        self, *, commitment_id: UUID, draft: ProgressClaimDraft, gross_amount: float, actor_id: UUID
    ) -> ProgressClaim: ...

    @abstractmethod
    async def list_for_commitment(self, commitment_id: UUID) -> list[ProgressClaim]: ...

    @abstractmethod
    async def list_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[ProgressClaim]: ...

    @abstractmethod
    async def get(self, claim_id: UUID) -> ProgressClaim | None: ...

    @abstractmethod
    async def max_approved_pct(self, commitment_id: UUID) -> float: ...

    @abstractmethod
    async def set_status(
        self,
        *,
        claim_id: UUID,
        status: ProgressClaimStatus,
        approved_on: date | None,
        actor_id: UUID,
    ) -> ProgressClaim: ...


class ProgressClaimService:
    """Subcontract progress claims (ADR-028): periodic %-of-contract billing against a commitment.
    Approval posts the period's gross as a Cost Control actual, allocated across the commitment's
    lines (mirroring supplier-invoice approval)."""

    def __init__(
        self,
        *,
        claims: ProgressClaimRepository,
        cost_controls: CostControlRepository,
        audit: AuditLogRepository,
    ) -> None:
        self._claims = claims
        self._cost_controls = cost_controls
        self._audit = audit

    async def record_claim(
        self, *, org_id: UUID, commitment_id: UUID, draft: ProgressClaimDraft, actor_id: UUID
    ) -> ProgressClaim:
        commitment = await self._cost_controls.get_commitment_for_org(
            org_id=org_id, commitment_id=commitment_id
        )
        if commitment is None:
            raise CommitmentNotFound
        prev = await self._claims.max_approved_pct(commitment_id)
        if draft.cumulative_pct <= prev or draft.cumulative_pct > 100.0:
            raise InvalidProgress
        gross = round(commitment.total * (draft.cumulative_pct - prev) / 100.0, 2)
        claim = await self._claims.create(
            commitment_id=commitment_id, draft=draft, gross_amount=gross, actor_id=actor_id
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="progress_claim.record",
            entity_type="progress_claim",
            entity_id=claim.id,
            before={},
            after={
                "commitment_id": str(commitment_id),
                "cumulative_pct": draft.cumulative_pct,
                "gross_amount": gross,
            },
        )
        return claim

    async def _require_claim(self, *, org_id: UUID, claim_id: UUID) -> ProgressClaim:
        claim = await self._claims.get(claim_id)
        if claim is None:
            raise ProgressClaimNotFound
        if (
            await self._cost_controls.get_commitment_for_org(
                org_id=org_id, commitment_id=claim.commitment_id
            )
            is None
        ):
            raise ProgressClaimNotFound
        return claim

    async def approve_claim(
        self, *, org_id: UUID, claim_id: UUID, actor_id: UUID
    ) -> ProgressClaim:
        claim = await self._require_claim(org_id=org_id, claim_id=claim_id)
        if claim.status is not ProgressClaimStatus.draft:
            raise ProgressClaimNotPending
        commitment = await self._cost_controls.get_commitment_for_org(
            org_id=org_id, commitment_id=claim.commitment_id
        )
        assert commitment is not None
        approved = await self._claims.set_status(
            claim_id=claim_id,
            status=ProgressClaimStatus.approved,
            approved_on=date.today(),
            actor_id=actor_id,
        )
        # Post the period gross as Cost Control actuals, split across the commitment's lines in
        # proportion to each line's committed amount (same rule as supplier-invoice approval).
        if commitment.total > 0:
            for line in await self._cost_controls.list_lines_for_commitment(claim.commitment_id):
                allocated = claim.gross_amount * (line.amount / commitment.total)
                await self._cost_controls.add_cost_entry(
                    cost_control_id=commitment.cost_control_id,
                    draft=CostEntryDraft(
                        cost_control_line_id=line.cost_control_line_id,
                        category=line.category,
                        description=f"Progress claim {claim.period}",
                        amount=allocated,
                    ),
                )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="progress_claim.approve",
            entity_type="progress_claim",
            entity_id=claim_id,
            before={"status": ProgressClaimStatus.draft.value},
            after={
                "status": ProgressClaimStatus.approved.value,
                "gross_amount": claim.gross_amount,
            },
        )
        return approved

    async def reject_claim(
        self, *, org_id: UUID, claim_id: UUID, actor_id: UUID
    ) -> ProgressClaim:
        claim = await self._require_claim(org_id=org_id, claim_id=claim_id)
        if claim.status is not ProgressClaimStatus.draft:
            raise ProgressClaimNotPending
        rejected = await self._claims.set_status(
            claim_id=claim_id,
            status=ProgressClaimStatus.rejected,
            approved_on=None,
            actor_id=actor_id,
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="progress_claim.reject",
            entity_type="progress_claim",
            entity_id=claim_id,
            before={"status": ProgressClaimStatus.draft.value},
            after={"status": ProgressClaimStatus.rejected.value},
        )
        return rejected

    async def list_for_commitment(
        self, *, org_id: UUID, commitment_id: UUID
    ) -> list[ProgressClaim]:
        if (
            await self._cost_controls.get_commitment_for_org(
                org_id=org_id, commitment_id=commitment_id
            )
            is None
        ):
            raise CommitmentNotFound
        return await self._claims.list_for_commitment(commitment_id)

    async def list_for_project(
        self, *, org_id: UUID, project_id: UUID
    ) -> list[ProgressClaim]:
        return await self._claims.list_for_project(org_id=org_id, project_id=project_id)
