"""Procurement endpoints: the Supplier master (create / list / get / update) — Milestone 4.1."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from boq.application.procurement import (
    GoodsReceiptDraft,
    GoodsReceiptService,
    ProgressClaimDraft,
    ProgressClaimService,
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
from boq.domain.cost_control import CommitmentNotFound, CostControlNotFound
from boq.domain.identity.entities import Role
from boq.domain.inventory import ItemNotFound, WarehouseNotFound
from boq.domain.procurement import (
    GoodsReceipt,
    InvalidProgress,
    PaymentExceedsPayable,
    ProgressClaim,
    ProgressClaimNotFound,
    ProgressClaimNotPending,
    Quote,
    QuoteLine,
    QuoteNotFound,
    Rfq,
    RfqLine,
    RfqLineNotFound,
    RfqNotFound,
    SelfApprovalForbidden,
    Supplier,
    SupplierCodeConflict,
    SupplierInvoice,
    SupplierInvoiceNotApproved,
    SupplierInvoiceNotFound,
    SupplierInvoiceNotPending,
    SupplierNotFound,
    SupplierPayment,
)
from boq.domain.projects import ProjectNotFound
from boq.presentation.api.v1.schemas import (
    GoodsReceiptCreateRequest,
    GoodsReceiptResponse,
    ProgressClaimCreateRequest,
    ProgressClaimResponse,
    QuoteCreateRequest,
    QuoteDetailResponse,
    QuoteLineResponse,
    QuoteResponse,
    RfqCreateRequest,
    RfqDetailResponse,
    RfqLineInput,
    RfqLineResponse,
    RfqResponse,
    RfqStatusUpdateRequest,
    SupplierCreateRequest,
    SupplierInvoiceCreateRequest,
    SupplierInvoiceResponse,
    SupplierPaymentCreateRequest,
    SupplierPaymentResponse,
    SupplierResponse,
    SupplierUpdateRequest,
)
from boq.presentation.dependencies import (
    CurrentUser,
    get_current_user,
    get_goods_receipt_service,
    get_progress_claim_service,
    get_quote_service,
    get_rfq_service,
    get_supplier_invoice_service,
    get_supplier_payment_service,
    get_supplier_service,
    require_roles,
)

router = APIRouter(tags=["procurement"])

_NOT_FOUND = status.HTTP_404_NOT_FOUND
_CONFLICT = status.HTTP_409_CONFLICT


def _supplier_response(supplier: Supplier) -> SupplierResponse:
    return SupplierResponse(
        id=supplier.id,
        code=supplier.code,
        name=supplier.name,
        contact_email=supplier.contact_email,
        contact_phone=supplier.contact_phone,
        status=supplier.status,
    )


def _rfq_response(rfq: Rfq) -> RfqResponse:
    return RfqResponse(
        id=rfq.id,
        project_id=rfq.project_id,
        code=rfq.code,
        title=rfq.title,
        status=rfq.status,
        line_count=rfq.line_count,
    )


def _rfq_line_response(line: RfqLine) -> RfqLineResponse:
    return RfqLineResponse(
        id=line.id, description=line.description, quantity=line.quantity, unit=line.unit
    )


def _quote_response(quote: Quote) -> QuoteResponse:
    return QuoteResponse(
        id=quote.id,
        rfq_id=quote.rfq_id,
        supplier_id=quote.supplier_id,
        supplier_name=quote.supplier_name,
        status=quote.status,
        line_count=quote.line_count,
        total=quote.total,
    )


def _quote_line_response(line: QuoteLine) -> QuoteLineResponse:
    return QuoteLineResponse(
        id=line.id, rfq_line_id=line.rfq_line_id, rate=line.rate, amount=line.amount
    )


def _goods_receipt_response(grn: GoodsReceipt) -> GoodsReceiptResponse:
    return GoodsReceiptResponse(
        id=grn.id,
        commitment_id=grn.commitment_id,
        commitment_code=grn.commitment_code,
        code=grn.code,
        amount=grn.amount,
        received_on=grn.received_on,
        note=grn.note,
        item_id=grn.item_id,
        quantity=grn.quantity,
        warehouse_id=grn.warehouse_id,
    )


def _supplier_invoice_response(inv: SupplierInvoice) -> SupplierInvoiceResponse:
    return SupplierInvoiceResponse(
        id=inv.id,
        commitment_id=inv.commitment_id,
        commitment_code=inv.commitment_code,
        code=inv.code,
        amount=inv.amount,
        status=inv.status,
        invoice_date=inv.invoice_date,
        note=inv.note,
        withholding_tax_rate=inv.withholding_tax_rate,
        retention_rate=inv.retention_rate,
        withholding_tax_amount=inv.withholding_tax_amount,
        retention_amount=inv.retention_amount,
        net_payable=inv.net_payable,
        created_by=inv.created_by,
        paid_total=inv.paid_total,
        payable_total=inv.payable_total,
        outstanding=inv.outstanding,
        fully_paid=inv.fully_paid,
    )


def _payment_response(p: SupplierPayment) -> SupplierPaymentResponse:
    return SupplierPaymentResponse(
        id=p.id,
        supplier_invoice_id=p.supplier_invoice_id,
        kind=p.kind,
        amount=p.amount,
        paid_on=p.paid_on,
        note=p.note,
    )


@router.post(
    "/suppliers",
    response_model=SupplierResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a supplier (org-level vendor master)",
)
async def create_supplier(
    body: SupplierCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: SupplierService = Depends(get_supplier_service),
) -> SupplierResponse:
    try:
        supplier = await service.create_supplier(
            org_id=user.org_id,
            draft=SupplierDraft(
                code=body.code,
                name=body.name,
                contact_email=body.contact_email,
                contact_phone=body.contact_phone,
            ),
            actor_id=user.id,
        )
    except SupplierCodeConflict as exc:
        raise HTTPException(
            status_code=_CONFLICT, detail="A supplier with this code already exists"
        ) from exc
    return _supplier_response(supplier)


@router.get("/suppliers", response_model=list[SupplierResponse])
async def list_suppliers(
    user: CurrentUser = Depends(get_current_user),
    service: SupplierService = Depends(get_supplier_service),
) -> list[SupplierResponse]:
    return [_supplier_response(s) for s in await service.list_suppliers(org_id=user.org_id)]


@router.get("/suppliers/{supplier_id}", response_model=SupplierResponse)
async def get_supplier(
    supplier_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: SupplierService = Depends(get_supplier_service),
) -> SupplierResponse:
    try:
        supplier = await service.get_supplier(org_id=user.org_id, supplier_id=supplier_id)
    except SupplierNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Supplier not found") from exc
    return _supplier_response(supplier)


@router.patch("/suppliers/{supplier_id}", response_model=SupplierResponse)
async def update_supplier(
    supplier_id: UUID,
    body: SupplierUpdateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: SupplierService = Depends(get_supplier_service),
) -> SupplierResponse:
    try:
        supplier = await service.update_supplier(
            org_id=user.org_id,
            supplier_id=supplier_id,
            actor_id=user.id,
            name=body.name,
            contact_email=body.contact_email,
            contact_phone=body.contact_phone,
            status=body.status,
        )
    except SupplierNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Supplier not found") from exc
    return _supplier_response(supplier)


@router.post(
    "/projects/{project_id}/rfqs",
    response_model=RfqResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a Request for Quotation",
)
async def create_rfq(
    project_id: UUID,
    body: RfqCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: RfqService = Depends(get_rfq_service),
) -> RfqResponse:
    try:
        rfq = await service.create_rfq(
            org_id=user.org_id,
            project_id=project_id,
            draft=RfqDraft(code=body.code, title=body.title),
            actor_id=user.id,
        )
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    return _rfq_response(rfq)


@router.get("/projects/{project_id}/rfqs", response_model=list[RfqResponse])
async def list_rfqs(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: RfqService = Depends(get_rfq_service),
) -> list[RfqResponse]:
    items = await service.list_rfqs(org_id=user.org_id, project_id=project_id)
    return [_rfq_response(r) for r in items]


@router.get("/rfqs/{rfq_id}", response_model=RfqDetailResponse)
async def get_rfq(
    rfq_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: RfqService = Depends(get_rfq_service),
) -> RfqDetailResponse:
    try:
        rfq = await service.get_rfq(org_id=user.org_id, rfq_id=rfq_id)
        lines = await service.list_lines(org_id=user.org_id, rfq_id=rfq_id)
    except RfqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="RFQ not found") from exc
    return RfqDetailResponse(
        id=rfq.id,
        project_id=rfq.project_id,
        code=rfq.code,
        title=rfq.title,
        status=rfq.status,
        line_count=rfq.line_count,
        lines=[_rfq_line_response(line) for line in lines],
    )


@router.post(
    "/rfqs/{rfq_id}/lines",
    response_model=RfqLineResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a line item to an RFQ",
)
async def add_rfq_line(
    rfq_id: UUID,
    body: RfqLineInput,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: RfqService = Depends(get_rfq_service),
) -> RfqLineResponse:
    try:
        line = await service.add_line(
            org_id=user.org_id,
            rfq_id=rfq_id,
            draft=RfqLineDraft(
                description=body.description, quantity=body.quantity, unit=body.unit
            ),
            actor_id=user.id,
        )
    except RfqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="RFQ not found") from exc
    return _rfq_line_response(line)


@router.patch("/rfqs/{rfq_id}", response_model=RfqResponse, summary="Update RFQ status")
async def update_rfq_status(
    rfq_id: UUID,
    body: RfqStatusUpdateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: RfqService = Depends(get_rfq_service),
) -> RfqResponse:
    try:
        rfq = await service.set_status(
            org_id=user.org_id, rfq_id=rfq_id, status=body.status, actor_id=user.id
        )
    except RfqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="RFQ not found") from exc
    return _rfq_response(rfq)


@router.post(
    "/rfqs/{rfq_id}/quotes",
    response_model=QuoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a supplier quote against an RFQ",
)
async def create_quote(
    rfq_id: UUID,
    body: QuoteCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: QuoteService = Depends(get_quote_service),
) -> QuoteResponse:
    try:
        quote = await service.create_quote(
            org_id=user.org_id,
            rfq_id=rfq_id,
            draft=QuoteDraft(
                supplier_id=body.supplier_id,
                lines=[
                    QuoteLineDraft(rfq_line_id=line.rfq_line_id, rate=line.rate)
                    for line in body.lines
                ],
            ),
            actor_id=user.id,
        )
    except RfqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="RFQ not found") from exc
    except SupplierNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Supplier not found") from exc
    except RfqLineNotFound as exc:
        raise HTTPException(
            status_code=_NOT_FOUND, detail="RFQ line not found in this RFQ"
        ) from exc
    return _quote_response(quote)


@router.get("/rfqs/{rfq_id}/quotes", response_model=list[QuoteResponse])
async def list_quotes(
    rfq_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: QuoteService = Depends(get_quote_service),
) -> list[QuoteResponse]:
    try:
        items = await service.list_quotes(org_id=user.org_id, rfq_id=rfq_id)
    except RfqNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="RFQ not found") from exc
    return [_quote_response(q) for q in items]


@router.get("/quotes/{quote_id}", response_model=QuoteDetailResponse)
async def get_quote(
    quote_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: QuoteService = Depends(get_quote_service),
) -> QuoteDetailResponse:
    try:
        quote = await service.get_quote(org_id=user.org_id, quote_id=quote_id)
        lines = await service.list_quote_lines(org_id=user.org_id, quote_id=quote_id)
    except QuoteNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Quote not found") from exc
    return QuoteDetailResponse(
        id=quote.id,
        rfq_id=quote.rfq_id,
        supplier_id=quote.supplier_id,
        supplier_name=quote.supplier_name,
        status=quote.status,
        line_count=quote.line_count,
        total=quote.total,
        lines=[_quote_line_response(line) for line in lines],
    )


@router.post(
    "/quotes/{quote_id}/award",
    response_model=QuoteResponse,
    summary="Award a quote (rejects the others, closes the RFQ)",
)
async def award_quote(
    quote_id: UUID,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: QuoteService = Depends(get_quote_service),
) -> QuoteResponse:
    try:
        quote = await service.award_quote(org_id=user.org_id, quote_id=quote_id, actor_id=user.id)
    except QuoteNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Quote not found") from exc
    return _quote_response(quote)


@router.post(
    "/commitments/{commitment_id}/goods-receipts",
    response_model=GoodsReceiptResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a goods receipt (delivery) against a commitment / PO",
)
async def create_goods_receipt(
    commitment_id: UUID,
    body: GoodsReceiptCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: GoodsReceiptService = Depends(get_goods_receipt_service),
) -> GoodsReceiptResponse:
    try:
        grn = await service.create_goods_receipt(
            org_id=user.org_id,
            commitment_id=commitment_id,
            draft=GoodsReceiptDraft(
                code=body.code,
                amount=body.amount,
                received_on=body.received_on,
                note=body.note,
                item_id=body.item_id,
                quantity=body.quantity,
                warehouse_id=body.warehouse_id,
            ),
            actor_id=user.id,
        )
    except CommitmentNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Commitment not found") from exc
    except ItemNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Inventory item not found") from exc
    except WarehouseNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Warehouse not found") from exc
    return _goods_receipt_response(grn)


@router.get(
    "/commitments/{commitment_id}/goods-receipts",
    response_model=list[GoodsReceiptResponse],
)
async def list_goods_receipts_for_commitment(
    commitment_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: GoodsReceiptService = Depends(get_goods_receipt_service),
) -> list[GoodsReceiptResponse]:
    try:
        items = await service.list_for_commitment(org_id=user.org_id, commitment_id=commitment_id)
    except CommitmentNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Commitment not found") from exc
    return [_goods_receipt_response(g) for g in items]


@router.get(
    "/cost-controls/{cost_control_id}/goods-receipts",
    response_model=list[GoodsReceiptResponse],
)
async def list_goods_receipts_for_cost_control(
    cost_control_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: GoodsReceiptService = Depends(get_goods_receipt_service),
) -> list[GoodsReceiptResponse]:
    try:
        items = await service.list_for_cost_control(
            org_id=user.org_id, cost_control_id=cost_control_id
        )
    except CostControlNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Cost control not found") from exc
    return [_goods_receipt_response(g) for g in items]


@router.get(
    "/projects/{project_id}/goods-receipts",
    response_model=list[GoodsReceiptResponse],
    summary="List all goods receipts across a project's cost controls",
)
async def list_goods_receipts_for_project(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: GoodsReceiptService = Depends(get_goods_receipt_service),
) -> list[GoodsReceiptResponse]:
    items = await service.list_for_project(org_id=user.org_id, project_id=project_id)
    return [_goods_receipt_response(g) for g in items]


@router.post(
    "/commitments/{commitment_id}/supplier-invoices",
    response_model=SupplierInvoiceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a supplier invoice against a commitment / PO",
)
async def create_supplier_invoice(
    commitment_id: UUID,
    body: SupplierInvoiceCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: SupplierInvoiceService = Depends(get_supplier_invoice_service),
) -> SupplierInvoiceResponse:
    try:
        invoice = await service.create_invoice(
            org_id=user.org_id,
            commitment_id=commitment_id,
            draft=SupplierInvoiceDraft(
                code=body.code,
                amount=body.amount,
                invoice_date=body.invoice_date,
                note=body.note,
                withholding_tax_rate=body.withholding_tax_rate,
                retention_rate=body.retention_rate,
            ),
            actor_id=user.id,
        )
    except CommitmentNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Commitment not found") from exc
    return _supplier_invoice_response(invoice)


@router.get(
    "/cost-controls/{cost_control_id}/supplier-invoices",
    response_model=list[SupplierInvoiceResponse],
)
async def list_supplier_invoices(
    cost_control_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: SupplierInvoiceService = Depends(get_supplier_invoice_service),
) -> list[SupplierInvoiceResponse]:
    try:
        items = await service.list_invoices(org_id=user.org_id, cost_control_id=cost_control_id)
    except CostControlNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Cost control not found") from exc
    return [_supplier_invoice_response(i) for i in items]


@router.get(
    "/projects/{project_id}/supplier-invoices",
    response_model=list[SupplierInvoiceResponse],
    summary="List all supplier invoices across a project's cost controls",
)
async def list_supplier_invoices_for_project(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: SupplierInvoiceService = Depends(get_supplier_invoice_service),
) -> list[SupplierInvoiceResponse]:
    items = await service.list_invoices_for_project(org_id=user.org_id, project_id=project_id)
    return [_supplier_invoice_response(i) for i in items]


@router.post(
    "/supplier-invoices/{invoice_id}/approve",
    response_model=SupplierInvoiceResponse,
    summary="Approve an invoice — posts a Cost Control actual (3-way match)",
)
async def approve_supplier_invoice(
    invoice_id: UUID,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: SupplierInvoiceService = Depends(get_supplier_invoice_service),
) -> SupplierInvoiceResponse:
    try:
        invoice = await service.approve_invoice(
            org_id=user.org_id, invoice_id=invoice_id, actor_id=user.id, actor_role=user.role
        )
    except SupplierInvoiceNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Supplier invoice not found") from exc
    except SupplierInvoiceNotPending as exc:
        raise HTTPException(
            status_code=_CONFLICT, detail="Invoice has already been approved or rejected"
        ) from exc
    except SelfApprovalForbidden as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "You recorded this invoice; a different user must approve it "
                "(segregation of duties)."
            ),
        ) from exc
    return _supplier_invoice_response(invoice)


@router.post(
    "/supplier-invoices/{invoice_id}/reject",
    response_model=SupplierInvoiceResponse,
    summary="Reject an invoice",
)
async def reject_supplier_invoice(
    invoice_id: UUID,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: SupplierInvoiceService = Depends(get_supplier_invoice_service),
) -> SupplierInvoiceResponse:
    try:
        invoice = await service.reject_invoice(
            org_id=user.org_id, invoice_id=invoice_id, actor_id=user.id
        )
    except SupplierInvoiceNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Supplier invoice not found") from exc
    except SupplierInvoiceNotPending as exc:
        raise HTTPException(
            status_code=_CONFLICT, detail="Invoice has already been approved or rejected"
        ) from exc
    return _supplier_invoice_response(invoice)


@router.post(
    "/supplier-invoices/{invoice_id}/payments",
    response_model=SupplierPaymentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a payment (net or retention release) against an approved invoice",
)
async def record_supplier_payment(
    invoice_id: UUID,
    body: SupplierPaymentCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: SupplierPaymentService = Depends(get_supplier_payment_service),
) -> SupplierPaymentResponse:
    try:
        payment = await service.record_payment(
            org_id=user.org_id,
            invoice_id=invoice_id,
            draft=SupplierPaymentDraft(
                kind=body.kind, amount=body.amount, paid_on=body.paid_on, note=body.note
            ),
            actor_id=user.id,
        )
    except SupplierInvoiceNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Supplier invoice not found") from exc
    except SupplierInvoiceNotApproved as exc:
        raise HTTPException(
            status_code=_CONFLICT, detail="Only an approved invoice can be paid"
        ) from exc
    except PaymentExceedsPayable as exc:
        raise HTTPException(
            status_code=_CONFLICT, detail="Payment exceeds the amount payable to the vendor"
        ) from exc
    return _payment_response(payment)


@router.get(
    "/supplier-invoices/{invoice_id}/payments",
    response_model=list[SupplierPaymentResponse],
)
async def list_supplier_payments(
    invoice_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: SupplierPaymentService = Depends(get_supplier_payment_service),
) -> list[SupplierPaymentResponse]:
    try:
        payments = await service.list_payments(org_id=user.org_id, invoice_id=invoice_id)
    except SupplierInvoiceNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Supplier invoice not found") from exc
    return [_payment_response(p) for p in payments]


def _progress_claim_response(c: ProgressClaim) -> ProgressClaimResponse:
    return ProgressClaimResponse(
        id=c.id,
        commitment_id=c.commitment_id,
        commitment_code=c.commitment_code,
        period=c.period,
        cumulative_pct=c.cumulative_pct,
        gross_amount=c.gross_amount,
        retention_rate=c.retention_rate,
        retention_amount=c.retention_amount,
        net_amount=c.net_amount,
        status=c.status,
        approved_on=c.approved_on,
    )


@router.post(
    "/commitments/{commitment_id}/progress-claims",
    response_model=ProgressClaimResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a subcontract progress claim (งวดงาน) against a commitment",
)
async def record_progress_claim(
    commitment_id: UUID,
    body: ProgressClaimCreateRequest,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: ProgressClaimService = Depends(get_progress_claim_service),
) -> ProgressClaimResponse:
    try:
        claim = await service.record_claim(
            org_id=user.org_id,
            commitment_id=commitment_id,
            draft=ProgressClaimDraft(
                period=body.period,
                cumulative_pct=body.cumulative_pct,
                retention_rate=body.retention_rate,
            ),
            actor_id=user.id,
        )
    except CommitmentNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Commitment not found") from exc
    except InvalidProgress as exc:
        raise HTTPException(
            status_code=_CONFLICT,
            detail="Cumulative percent must exceed the last approved claim and not exceed 100",
        ) from exc
    return _progress_claim_response(claim)


@router.get(
    "/commitments/{commitment_id}/progress-claims",
    response_model=list[ProgressClaimResponse],
)
async def list_progress_claims_for_commitment(
    commitment_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: ProgressClaimService = Depends(get_progress_claim_service),
) -> list[ProgressClaimResponse]:
    try:
        claims = await service.list_for_commitment(org_id=user.org_id, commitment_id=commitment_id)
    except CommitmentNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Commitment not found") from exc
    return [_progress_claim_response(c) for c in claims]


@router.get(
    "/projects/{project_id}/progress-claims",
    response_model=list[ProgressClaimResponse],
    summary="List all progress claims across a project's subcontracts",
)
async def list_progress_claims_for_project(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: ProgressClaimService = Depends(get_progress_claim_service),
) -> list[ProgressClaimResponse]:
    claims = await service.list_for_project(org_id=user.org_id, project_id=project_id)
    return [_progress_claim_response(c) for c in claims]


@router.post(
    "/progress-claims/{claim_id}/approve",
    response_model=ProgressClaimResponse,
    summary="Approve a progress claim → posts the period's gross as a Cost Control actual",
)
async def approve_progress_claim(
    claim_id: UUID,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: ProgressClaimService = Depends(get_progress_claim_service),
) -> ProgressClaimResponse:
    try:
        claim = await service.approve_claim(
            org_id=user.org_id, claim_id=claim_id, actor_id=user.id
        )
    except ProgressClaimNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Progress claim not found") from exc
    except ProgressClaimNotPending as exc:
        raise HTTPException(
            status_code=_CONFLICT, detail="Claim has already been approved or rejected"
        ) from exc
    return _progress_claim_response(claim)


@router.post(
    "/progress-claims/{claim_id}/reject",
    response_model=ProgressClaimResponse,
)
async def reject_progress_claim(
    claim_id: UUID,
    user: CurrentUser = Depends(require_roles(Role.admin, Role.commercial_lead)),
    service: ProgressClaimService = Depends(get_progress_claim_service),
) -> ProgressClaimResponse:
    try:
        claim = await service.reject_claim(
            org_id=user.org_id, claim_id=claim_id, actor_id=user.id
        )
    except ProgressClaimNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Progress claim not found") from exc
    except ProgressClaimNotPending as exc:
        raise HTTPException(
            status_code=_CONFLICT, detail="Claim has already been approved or rejected"
        ) from exc
    return _progress_claim_response(claim)
