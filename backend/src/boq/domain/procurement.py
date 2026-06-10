"""Procurement bounded context — suppliers, RFQs/quotes, goods receipts, supplier invoices.

Milestone 4 implements source-to-pay (see [[ADR-019]]). The Purchase Order is the Cost Control
``commitment`` (ADR-018) reused, not a separate aggregate. This module starts with the org-level
Supplier master (M4.1); RFQ/Quote/GoodsReceipt/SupplierInvoice follow in later increments.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import date
from uuid import UUID


class SupplierStatus(enum.StrEnum):
    active = "active"
    archived = "archived"


class RfqStatus(enum.StrEnum):
    """RFQ lifecycle: draft (being prepared) → sent (out to suppliers) → closed (awarded / done)."""

    draft = "draft"
    sent = "sent"
    closed = "closed"


class QuoteStatus(enum.StrEnum):
    """A supplier quote against an RFQ: received → awarded (won) | rejected (not chosen)."""

    received = "received"
    awarded = "awarded"
    rejected = "rejected"


class SupplierInvoiceStatus(enum.StrEnum):
    """A vendor invoice: received → approved (posts a Cost Control actual) | rejected."""

    received = "received"
    approved = "approved"
    rejected = "rejected"


@dataclass(slots=True)
class Supplier:
    """An org-level vendor master record, referenced by purchase orders / commitments."""

    id: UUID
    code: str
    name: str
    contact_email: str | None
    contact_phone: str | None
    status: SupplierStatus


@dataclass(slots=True)
class RfqLine:
    id: UUID
    rfq_id: UUID
    description: str
    quantity: float
    unit: str
    sort_order: int = 0


@dataclass(slots=True)
class Rfq:
    """A Request for Quotation issued for a project — the items to source from suppliers."""

    id: UUID
    project_id: UUID
    code: str
    title: str
    status: RfqStatus
    line_count: int = 0
    row_version: int = 1


@dataclass(slots=True)
class QuoteLine:
    id: UUID
    quote_id: UUID
    rfq_line_id: UUID
    rate: float
    amount: float  # rfq_line.quantity × rate


@dataclass(slots=True)
class Quote:
    """A supplier's priced response to an RFQ (one per supplier per RFQ in practice)."""

    id: UUID
    rfq_id: UUID
    supplier_id: UUID
    supplier_name: str
    status: QuoteStatus
    line_count: int = 0
    total: float = 0.0
    row_version: int = 1


@dataclass(slots=True)
class GoodsReceipt:
    """A delivery recorded against a commitment (PO) — the received value, for 3-way matching.

    Optionally carries ``item_id`` / ``quantity`` / ``warehouse_id``: when all three are present,
    recording the GRN auto-posts a ``receipt`` stock move (per [[ADR-020-Inventory-Model]]), so
    receiving against a PO feeds inventory directly."""

    id: UUID
    commitment_id: UUID
    commitment_code: str
    code: str
    amount: float
    received_on: date | None = None
    note: str = ""
    item_id: UUID | None = None
    quantity: float | None = None
    warehouse_id: UUID | None = None
    row_version: int = 1


@dataclass(slots=True)
class SupplierInvoice:
    """A vendor invoice against a commitment (PO). On approval its amount is posted as a Cost
    Control actual, allocated across the commitment's lines — closing the procure-to-pay loop."""

    id: UUID
    commitment_id: UUID
    commitment_code: str
    code: str
    amount: float
    status: SupplierInvoiceStatus
    invoice_date: date | None = None
    note: str = ""
    # Thai AP withholding at payment time (percent of `amount`). These reduce the *cash paid now*,
    # not the *cost booked* — the approved invoice still posts the gross `amount` to Cost Control.
    withholding_tax_rate: float = 0.0
    retention_rate: float = 0.0
    created_by: UUID | None = None  # the user who recorded it — drives maker-checker on approval
    paid_total: float = 0.0  # Σ recorded payments (net + retention releases); derived, see payments
    row_version: int = 1

    @property
    def withholding_tax_amount(self) -> float:
        """Tax withheld at source (ภาษีหัก ณ ที่จ่าย), e.g. ~3% for construction services."""
        return round(self.amount * self.withholding_tax_rate / 100.0, 2)

    @property
    def retention_amount(self) -> float:
        """Cash retained as a performance guarantee (เงินประกันผลงาน), released after warranty."""
        return round(self.amount * self.retention_rate / 100.0, 2)

    @property
    def net_payable(self) -> float:
        """Cash paid to the vendor now = amount − withholding − retention."""
        return round(self.amount - self.withholding_tax_amount - self.retention_amount, 2)

    @property
    def payable_total(self) -> float:
        """Total cash owed to the vendor over time = amount − withholding (retention is paid later,
        on release, so it is part of what's payable — WHT goes to the revenue department)."""
        return round(self.amount - self.withholding_tax_amount, 2)

    @property
    def outstanding(self) -> float:
        """Cash still owed = payable − what's been paid (net payments + retention releases)."""
        return round(self.payable_total - self.paid_total, 2)

    @property
    def fully_paid(self) -> bool:
        return self.outstanding <= 0.005


class PaymentKind(enum.StrEnum):
    """A cash payment against an approved supplier invoice."""

    payment = "payment"  # the net payable (amount − WHT − retention)
    retention_release = "retention_release"  # the retained guarantee, released after warranty


class ProgressClaimStatus(enum.StrEnum):
    """A subcontractor progress claim (งวดงาน) lifecycle. Only ``approved`` posts a cost actual."""

    draft = "draft"
    approved = "approved"
    rejected = "rejected"


@dataclass(slots=True)
class ProgressClaim:
    """A periodic %-of-contract billing against a subcontract (commitment). ``cumulative_pct`` is
    the work claimed to date; ``gross_amount`` is this period's value (contract × the % increment),
    snapshotted at record time. Retention is withheld per claim."""

    id: UUID
    commitment_id: UUID
    commitment_code: str
    period: str
    cumulative_pct: float
    gross_amount: float
    retention_rate: float = 0.0
    status: ProgressClaimStatus = ProgressClaimStatus.draft
    approved_on: date | None = None

    @property
    def retention_amount(self) -> float:
        return round(self.gross_amount * self.retention_rate / 100.0, 2)

    @property
    def net_amount(self) -> float:
        """Cash due this period = gross − retention (retention released later)."""
        return round(self.gross_amount - self.retention_amount, 2)


@dataclass(slots=True)
class SupplierPayment:
    id: UUID
    supplier_invoice_id: UUID
    kind: PaymentKind
    amount: float
    paid_on: date | None = None
    note: str = ""


class ProcurementError(Exception):
    pass


class SupplierNotFound(ProcurementError):
    pass


class SupplierCodeConflict(ProcurementError):
    """Another supplier in the org already uses this code (codes are unique per org)."""


class RfqNotFound(ProcurementError):
    pass


class QuoteNotFound(ProcurementError):
    pass


class RfqLineNotFound(ProcurementError):
    """A quote line references an RFQ line that is not part of the quoted RFQ."""


class GoodsReceiptNotFound(ProcurementError):
    pass


class SupplierInvoiceNotFound(ProcurementError):
    pass


class SupplierInvoiceNotPending(ProcurementError):
    """The invoice has already been approved or rejected; it cannot be resolved again."""


class SelfApprovalForbidden(ProcurementError):
    """Segregation of duties (maker-checker): the user who recorded an invoice may not approve it.
    A different user must authorize payment. ``admin`` is exempt (break-glass)."""


class SupplierInvoiceNotApproved(ProcurementError):
    """Only an approved invoice can be paid (received/rejected invoices cannot)."""


class PaymentExceedsPayable(ProcurementError):
    """The payment would push the total paid beyond the amount payable to the vendor."""


class ProgressClaimNotFound(ProcurementError):
    pass


class ProgressClaimNotPending(ProcurementError):
    """The claim has already been approved or rejected; it cannot be resolved again."""


class InvalidProgress(ProcurementError):
    """A claim's cumulative percent must exceed the last approved claim and not exceed 100."""
