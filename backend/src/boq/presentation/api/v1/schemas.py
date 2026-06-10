"""Pydantic request/response schemas for API v1 (presentation layer)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, model_validator

from boq.domain.boq import BoqStatus
from boq.domain.cost_control import (
    CommitmentStatus,
    CostCategory,
    CostControlStatus,
    VariationStatus,
)
from boq.domain.identity.entities import Role
from boq.domain.insights import InsightCategory, InsightSeverity
from boq.domain.inventory import InventoryStatus, StockMoveKind
from boq.domain.models import IfcSchema, ModelStatus
from boq.domain.pricing import RateCardStatus
from boq.domain.procurement import (
    PaymentKind,
    ProgressClaimStatus,
    QuoteStatus,
    RfqStatus,
    SupplierInvoiceStatus,
    SupplierStatus,
)
from boq.domain.projects import ProjectStatus
from boq.domain.takeoff import QuantityKind, QuantitySource
from boq.domain.twin import IssueSeverity, IssueStatus, ZoneStatus

# --- Identity ---


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class MeResponse(BaseModel):
    id: UUID
    role: Role
    org_id: UUID


class UserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: Role = Role.viewer


class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool


# --- Projects ---


class ProjectCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    currency: str = Field(default="USD", min_length=3, max_length=3)


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    status: ProjectStatus | None = None


class ProjectResponse(BaseModel):
    id: UUID
    code: str
    name: str
    description: str | None
    currency: str
    status: ProjectStatus


# --- IFC models ---


class ModelVersionResponse(BaseModel):
    id: UUID
    project_id: UUID
    version_no: int
    original_filename: str
    status: ModelStatus
    ifc_schema: IfcSchema
    size_bytes: int
    element_count: int
    parse_error: str | None = None
    parse_started_at: datetime | None = None
    parse_finished_at: datetime | None = None


# --- Takeoff (elements / quantities) ---


class QuantityResponse(BaseModel):
    kind: QuantityKind
    name: str
    value: float
    unit: str
    source: QuantitySource


class ElementResponse(BaseModel):
    id: UUID
    ifc_guid: str
    ifc_type: str
    name: str | None
    predefined_type: str | None
    storey: str | None
    material: str | None
    quantities: list[QuantityResponse]


class ElementPage(BaseModel):
    items: list[ElementResponse]
    total: int
    limit: int
    offset: int


# --- Classification ---


class ClassificationSystemResponse(BaseModel):
    id: UUID
    name: str
    version: str
    is_default: bool


class ClassificationCodeResponse(BaseModel):
    id: UUID
    code: str
    title: str
    parent_id: UUID | None


# --- BOQ ---


class BoqGenerateRequest(BaseModel):
    model_version_id: UUID
    classification_system_id: UUID
    name: str = Field(min_length=1, max_length=255)


class BoqResponse(BaseModel):
    id: UUID
    project_id: UUID
    model_version_id: UUID
    classification_system_id: UUID
    name: str
    status: BoqStatus
    currency: str
    item_count: int
    overhead_pct: float
    profit_pct: float
    contingency_pct: float
    rate_card_id: UUID | None


class BoqItemResponse(BaseModel):
    id: UUID
    classification_code: str
    classification_title: str
    description: str
    unit: str
    quantity_kind: QuantityKind
    source_quantity: float
    quantity: float
    is_overridden: bool
    override_reason: str | None
    rate: float | None
    amount: float | None
    labor_rate: float | None = None
    material_rate: float | None = None
    equipment_rate: float | None = None
    row_version: int


class BoqItemPage(BaseModel):
    items: list[BoqItemResponse]
    total: int
    limit: int
    offset: int


class BoqItemOverrideRequest(BaseModel):
    row_version: int
    override_reason: str = Field(min_length=1, max_length=2000)
    quantity: float | None = Field(default=None, ge=0)
    description: str | None = Field(default=None, max_length=1000)
    rate: float | None = Field(default=None, ge=0)


class ElementIdsResponse(BaseModel):
    element_ids: list[UUID]


class BoqTotalsResponse(BaseModel):
    currency: str
    direct_total: float
    contingency_amount: float
    overhead_amount: float
    profit_amount: float
    grand_total: float
    priced_item_count: int
    unpriced_item_count: int
    labor_total: float = 0.0
    material_total: float = 0.0
    equipment_total: float = 0.0
    unallocated_total: float = 0.0


class BoqDetailResponse(BoqResponse):
    totals: BoqTotalsResponse


class BoqMarkupRequest(BaseModel):
    overhead_pct: float = Field(ge=0, le=1000)
    profit_pct: float = Field(ge=0, le=1000)
    contingency_pct: float = Field(ge=0, le=1000)


class ApplyRateCardRequest(BaseModel):
    rate_card_id: UUID


class BoqApplyResultResponse(BaseModel):
    matched_items: int
    total_items: int
    boq: BoqDetailResponse


# --- Pricing / rate cards ---


class RateCardCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    version: str = Field(default="1.0", min_length=1, max_length=64)
    source: str | None = Field(default=None, max_length=255)


class RateCardResponse(BaseModel):
    id: UUID
    name: str
    currency: str
    version: str
    status: RateCardStatus
    is_default: bool
    source: str | None
    item_count: int


class RateCardItemInput(BaseModel):
    classification_code: str = Field(min_length=1, max_length=32)
    unit: str | None = Field(default=None, max_length=32)
    rate: float = Field(default=0, ge=0)  # flat total; ignored if L/M/E components are given
    labor: float = Field(default=0, ge=0)
    material: float = Field(default=0, ge=0)
    equipment: float = Field(default=0, ge=0)
    description: str | None = Field(default=None, max_length=1000)


class RateCardItemsCreateRequest(BaseModel):
    items: list[RateCardItemInput] = Field(min_length=1)


class RateCardItemResponse(BaseModel):
    id: UUID
    classification_code: str
    unit: str | None
    rate: float
    labor: float
    material: float
    equipment: float
    description: str | None


class RateCardDetailResponse(RateCardResponse):
    items: list[RateCardItemResponse]


class RateCardItemUpdateRequest(BaseModel):
    rate: float | None = Field(default=None, ge=0)
    labor: float | None = Field(default=None, ge=0)
    material: float | None = Field(default=None, ge=0)
    equipment: float | None = Field(default=None, ge=0)
    description: str | None = Field(default=None, max_length=1000)


# --- Cost Control (Milestone 3) ---


class CostControlCreateRequest(BaseModel):
    boq_id: UUID
    name: str = Field(min_length=1, max_length=255)


class CostControlResponse(BaseModel):
    id: UUID
    project_id: UUID
    boq_id: UUID
    name: str
    status: CostControlStatus
    currency: str
    line_count: int


class BudgetSplitResponse(BaseModel):
    labor: float
    material: float
    equipment: float
    unallocated: float
    total: float


class CostReportResponse(BaseModel):
    currency: str
    budget: BudgetSplitResponse
    actuals: BudgetSplitResponse
    committed: BudgetSplitResponse
    variations: BudgetSplitResponse
    budget_total: float
    variation_total: float
    revised_budget_total: float
    committed_total: float
    actual_total: float
    remaining_total: float
    forecast_total: float
    variance_total: float


class CostControlLineResponse(BaseModel):
    id: UUID
    classification_code: str
    description: str
    unit: str
    quantity: float
    budget: BudgetSplitResponse


class CostControlDetailResponse(CostControlResponse):
    report: CostReportResponse
    lines: list[CostControlLineResponse]


class CostEntryCreateRequest(BaseModel):
    cost_control_line_id: UUID
    category: CostCategory
    description: str = Field(default="", max_length=1000)
    amount: float = Field(ge=0)
    occurred_on: date | None = None


class CostEntryResponse(BaseModel):
    id: UUID
    cost_control_line_id: UUID
    category: CostCategory
    description: str
    amount: float
    occurred_on: date | None


class MaterialIssueCreateRequest(BaseModel):
    """Issue stock to a budget line (ADR-026): consumes inventory at moving-avg cost and books a
    material Cost Control actual for that value."""

    cost_control_line_id: UUID
    item_id: UUID
    warehouse_id: UUID
    quantity: float = Field(gt=0)
    occurred_on: date | None = None
    note: str = Field(default="", max_length=1000)


class MaterialIssueResponse(BaseModel):
    cost_entry: CostEntryResponse
    item_id: UUID
    warehouse_id: UUID
    quantity: float
    unit_cost: float
    amount: float


class CommitmentLineInput(BaseModel):
    cost_control_line_id: UUID
    category: CostCategory
    description: str = Field(default="", max_length=1000)
    amount: float = Field(ge=0)


class CommitmentCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    vendor: str = Field(default="", max_length=255)
    status: CommitmentStatus = CommitmentStatus.issued
    committed_on: date | None = None
    lines: list[CommitmentLineInput] = Field(min_length=1)


class CommitmentResponse(BaseModel):
    id: UUID
    code: str
    vendor: str
    status: CommitmentStatus
    committed_on: date | None
    line_count: int
    total: float


class VariationLineInput(BaseModel):
    cost_control_line_id: UUID | None = None  # null = new scope
    category: CostCategory
    description: str = Field(default="", max_length=1000)
    amount: float  # may be negative (a credit / omission)


class VariationCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=1000)
    status: VariationStatus = VariationStatus.approved
    approved_on: date | None = None
    lines: list[VariationLineInput] = Field(min_length=1)


class VariationResponse(BaseModel):
    id: UUID
    code: str
    description: str
    status: VariationStatus
    approved_on: date | None
    line_count: int
    total: float


# --- Procurement (Milestone 4) ---


class SupplierCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(default=None, max_length=64)


class SupplierUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(default=None, max_length=64)
    status: SupplierStatus | None = None


class SupplierResponse(BaseModel):
    id: UUID
    code: str
    name: str
    contact_email: str | None
    contact_phone: str | None
    status: SupplierStatus


class RfqCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=255)


class RfqLineInput(BaseModel):
    description: str = Field(min_length=1, max_length=1000)
    quantity: float = Field(gt=0)
    unit: str = Field(min_length=1, max_length=32)


class RfqStatusUpdateRequest(BaseModel):
    status: RfqStatus


class RfqResponse(BaseModel):
    id: UUID
    project_id: UUID
    code: str
    title: str
    status: RfqStatus
    line_count: int


class RfqLineResponse(BaseModel):
    id: UUID
    description: str
    quantity: float
    unit: str


class RfqDetailResponse(RfqResponse):
    lines: list[RfqLineResponse]


class QuoteLineInput(BaseModel):
    rfq_line_id: UUID
    rate: float = Field(ge=0)


class QuoteCreateRequest(BaseModel):
    supplier_id: UUID
    lines: list[QuoteLineInput] = Field(min_length=1)


class QuoteResponse(BaseModel):
    id: UUID
    rfq_id: UUID
    supplier_id: UUID
    supplier_name: str
    status: QuoteStatus
    line_count: int
    total: float


class QuoteLineResponse(BaseModel):
    id: UUID
    rfq_line_id: UUID
    rate: float
    amount: float


class QuoteDetailResponse(QuoteResponse):
    lines: list[QuoteLineResponse]


class GoodsReceiptCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    amount: float = Field(ge=0)
    received_on: date | None = None
    note: str = Field(default="", max_length=1000)
    # Optional auto stock-in (M5.3): supply all three to post a receipt move (unit cost amount/qty).
    item_id: UUID | None = None
    quantity: float | None = Field(default=None, gt=0)
    warehouse_id: UUID | None = None

    @model_validator(mode="after")
    def _check_stock_in(self) -> GoodsReceiptCreateRequest:
        provided = (
            self.item_id is not None,
            self.quantity is not None,
            self.warehouse_id is not None,
        )
        if any(provided) and not all(provided):
            raise ValueError("auto stock-in requires item_id, quantity and warehouse_id together")
        return self


class GoodsReceiptResponse(BaseModel):
    id: UUID
    commitment_id: UUID
    commitment_code: str
    code: str
    amount: float
    received_on: date | None
    note: str
    item_id: UUID | None
    quantity: float | None
    warehouse_id: UUID | None


class SupplierInvoiceCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    amount: float = Field(ge=0)
    invoice_date: date | None = None
    note: str = Field(default="", max_length=1000)
    # Thai AP withholding (percent of amount); reduces cash paid, not the cost booked.
    withholding_tax_rate: float = Field(default=0, ge=0, le=100)
    retention_rate: float = Field(default=0, ge=0, le=100)


class SupplierInvoiceResponse(BaseModel):
    id: UUID
    commitment_id: UUID
    commitment_code: str
    code: str
    amount: float
    status: SupplierInvoiceStatus
    invoice_date: date | None
    note: str
    withholding_tax_rate: float
    retention_rate: float
    withholding_tax_amount: float
    retention_amount: float
    net_payable: float
    created_by: UUID | None
    paid_total: float
    payable_total: float
    outstanding: float
    fully_paid: bool


class SupplierPaymentCreateRequest(BaseModel):
    """Cash paid against an approved invoice (ADR-027): a net payment or a retention release."""

    kind: PaymentKind = PaymentKind.payment
    amount: float = Field(gt=0)
    paid_on: date | None = None
    note: str = Field(default="", max_length=1000)


class SupplierPaymentResponse(BaseModel):
    id: UUID
    supplier_invoice_id: UUID
    kind: PaymentKind
    amount: float
    paid_on: date | None
    note: str


class ProgressClaimCreateRequest(BaseModel):
    """A subcontract progress claim (ADR-028). `cumulative_pct` is the work claimed to date."""

    period: str = Field(default="", max_length=64)
    cumulative_pct: float = Field(gt=0, le=100)
    retention_rate: float = Field(default=0, ge=0, le=100)


class ProgressClaimResponse(BaseModel):
    id: UUID
    commitment_id: UUID
    commitment_code: str
    period: str
    cumulative_pct: float
    gross_amount: float
    retention_rate: float
    retention_amount: float
    net_amount: float
    status: ProgressClaimStatus
    approved_on: date | None


class EarnedValueResponse(BaseModel):
    """Earned Value joining Digital Twin progress + baseline with Cost Control (ADR-030)."""

    overall_progress: float
    planned_progress: float
    budget: float
    earned_value: float
    planned_value: float
    actual_cost: float
    cost_variance: float
    schedule_variance: float
    cpi: float | None
    spi: float | None
    currency: str


class BaselinePointInput(BaseModel):
    planned_on: date
    planned_pct: float = Field(ge=0, le=100)


class BaselineSetRequest(BaseModel):
    """Replace the project's planned-progress baseline (ADR-030)."""

    points: list[BaselinePointInput]


class BaselinePointResponse(BaseModel):
    id: UUID
    planned_on: date
    planned_pct: float


class DashboardResponse(BaseModel):
    """Org-level portfolio rollup (ADR-029)."""

    project_count: int
    currency: str
    budget_total: float
    committed_total: float
    actual_total: float
    variance_total: float
    inventory_value: float
    ap_outstanding_total: float
    open_invoice_count: int


# --- Inventory (Milestone 5) ---


class ItemCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    unit: str = Field(min_length=1, max_length=32)


class ItemUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    unit: str | None = Field(default=None, min_length=1, max_length=32)
    status: InventoryStatus | None = None


class ItemResponse(BaseModel):
    id: UUID
    code: str
    name: str
    unit: str
    status: InventoryStatus


class WarehouseCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)


class WarehouseUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    status: InventoryStatus | None = None


class WarehouseResponse(BaseModel):
    id: UUID
    code: str
    name: str
    status: InventoryStatus


class StockMoveCreateRequest(BaseModel):
    warehouse_id: UUID
    # Manual kinds only; transfers go through POST /inventory/transfers.
    kind: Literal["receipt", "issue", "adjustment"]
    # Receipt/issue are positive magnitudes (the service applies the sign); an adjustment is a
    # signed correction (negative allowed). Zero is never a valid move.
    quantity: float
    unit_cost: float | None = Field(default=None, ge=0)
    occurred_on: date | None = None
    note: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def _check_quantity(self) -> StockMoveCreateRequest:
        if self.quantity == 0:
            raise ValueError("quantity must be non-zero")
        if self.kind in ("receipt", "issue") and self.quantity < 0:
            raise ValueError(f"{self.kind} quantity must be positive")
        return self


class StockTransferCreateRequest(BaseModel):
    item_id: UUID
    from_warehouse_id: UUID
    to_warehouse_id: UUID
    quantity: float = Field(gt=0)
    occurred_on: date | None = None
    note: str = Field(default="", max_length=1000)


class StockMoveResponse(BaseModel):
    id: UUID
    item_id: UUID
    warehouse_id: UUID
    kind: StockMoveKind
    quantity: float
    unit_cost: float | None
    occurred_on: date | None
    reference: str
    note: str


class StockLevelResponse(BaseModel):
    item_id: UUID
    item_code: str
    item_name: str
    unit: str
    warehouse_id: UUID
    warehouse_code: str
    warehouse_name: str
    on_hand: float
    avg_cost: float
    value: float


# --- Digital Twin (Milestone 6) ---


class ZoneResponse(BaseModel):
    id: UUID
    name: str
    progress_percent: float
    status: ZoneStatus


class ZoneProgressUpdateRequest(BaseModel):
    progress_percent: float = Field(ge=0, le=100)


class IssueCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=2000)
    severity: IssueSeverity = IssueSeverity.medium
    zone_id: UUID | None = None
    element_guid: str | None = Field(default=None, max_length=255)
    raised_on: date | None = None


class IssueUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    severity: IssueSeverity | None = None
    status: IssueStatus | None = None


class IssueResponse(BaseModel):
    id: UUID
    zone_id: UUID | None
    zone_name: str | None
    element_guid: str | None
    title: str
    description: str
    severity: IssueSeverity
    status: IssueStatus
    raised_on: date | None


class TwinSummaryResponse(BaseModel):
    project_id: UUID
    zone_count: int
    overall_progress: float
    open_issue_count: int
    open_by_severity: dict[IssueSeverity, int]


class ElementStatusResponse(BaseModel):
    guid: str
    zone_name: str
    status: ZoneStatus
    progress: float


class HeatmapResponse(BaseModel):
    model_version_id: UUID | None
    elements: list[ElementStatusResponse]
    issue_guids: list[str]


class SnapshotCaptureRequest(BaseModel):
    captured_on: date | None = None  # defaults to today (presentation layer)


class SnapshotResponse(BaseModel):
    id: UUID
    captured_on: date
    overall_progress: float
    zone_count: int


class InsightResponse(BaseModel):
    category: InsightCategory
    severity: InsightSeverity
    title: str
    detail: str
    link: str


# --- AI assistant (Milestone 7.2) ---


class AssistantStatusResponse(BaseModel):
    configured: bool
    provider: str
    model: str


class AssistantAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class AssistantAnswerResponse(BaseModel):
    answer: str
