export type Role = "admin" | "commercial_lead" | "viewer"
export type ModelStatus = "uploaded" | "parsing" | "ready" | "failed"
export type BoqStatus = "draft" | "final"

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface Me {
  id: string
  role: Role
  org_id: string
}

export interface Project {
  id: string
  code: string
  name: string
  description: string | null
  currency: string
  status: "active" | "archived"
}

export interface ModelVersion {
  id: string
  project_id: string
  version_no: number
  original_filename: string
  status: ModelStatus
  ifc_schema: string
  size_bytes: number
  element_count: number
  parse_error: string | null
}

export interface Quantity {
  kind: string
  name: string
  value: number
  unit: string
  source: string
}

export interface ElementRow {
  id: string
  ifc_guid: string
  ifc_type: string
  name: string | null
  predefined_type: string | null
  storey: string | null
  material: string | null
  quantities: Quantity[]
}

export interface ElementPage {
  items: ElementRow[]
  total: number
  limit: number
  offset: number
}

export interface ClassificationSystem {
  id: string
  name: string
  version: string
  is_default: boolean
}

export interface Boq {
  id: string
  project_id: string
  model_version_id: string
  classification_system_id: string
  name: string
  status: BoqStatus
  currency: string
  item_count: number
  overhead_pct: number
  profit_pct: number
  contingency_pct: number
  rate_card_id: string | null
}

export interface BoqItem {
  id: string
  classification_code: string
  classification_title: string
  description: string
  unit: string
  quantity_kind: string
  source_quantity: number
  quantity: number
  is_overridden: boolean
  override_reason: string | null
  rate: number | null
  amount: number | null
  labor_rate: number | null
  material_rate: number | null
  equipment_rate: number | null
  row_version: number
}

export interface BoqItemPage {
  items: BoqItem[]
  total: number
  limit: number
  offset: number
}

export interface BoqTotals {
  currency: string
  direct_total: number
  contingency_amount: number
  overhead_amount: number
  profit_amount: number
  grand_total: number
  priced_item_count: number
  unpriced_item_count: number
  labor_total: number
  material_total: number
  equipment_total: number
  unallocated_total: number
}

export interface BoqDetail extends Boq {
  totals: BoqTotals
}

export interface BoqApplyResult {
  matched_items: number
  total_items: number
  boq: BoqDetail
}

export type RateCardStatus = "active" | "archived"

export interface RateCard {
  id: string
  name: string
  currency: string
  version: string
  status: RateCardStatus
  is_default: boolean
  source: string | null
  item_count: number
}

export interface RateCardItem {
  id: string
  classification_code: string
  unit: string | null
  rate: number
  labor: number
  material: number
  equipment: number
  description: string | null
}

export interface RateCardDetail extends RateCard {
  items: RateCardItem[]
}

export type CostControlStatus = "open" | "closed"

export interface CostControl {
  id: string
  project_id: string
  boq_id: string
  name: string
  status: CostControlStatus
  currency: string
  line_count: number
}

export interface BudgetSplit {
  labor: number
  material: number
  equipment: number
  unallocated: number
  total: number
}

export interface CostReport {
  currency: string
  budget: BudgetSplit
  actuals: BudgetSplit
  committed: BudgetSplit
  variations: BudgetSplit
  budget_total: number
  variation_total: number
  revised_budget_total: number
  committed_total: number
  actual_total: number
  remaining_total: number
  forecast_total: number
  variance_total: number
}

export type CostCategory = "labor" | "material" | "equipment" | "other"

export interface CostEntry {
  id: string
  cost_control_line_id: string
  category: CostCategory
  description: string
  amount: number
  occurred_on: string | null
}

export type CommitmentStatus = "draft" | "issued" | "closed"

export interface Commitment {
  id: string
  code: string
  vendor: string
  status: CommitmentStatus
  committed_on: string | null
  line_count: number
  total: number
}

export type VariationStatus = "draft" | "approved" | "rejected"

export interface Variation {
  id: string
  code: string
  description: string
  status: VariationStatus
  approved_on: string | null
  line_count: number
  total: number
}

export type SupplierStatus = "active" | "archived"

export interface Supplier {
  id: string
  code: string
  name: string
  contact_email: string | null
  contact_phone: string | null
  status: SupplierStatus
}

export type RfqStatus = "draft" | "sent" | "closed"

export interface Rfq {
  id: string
  project_id: string
  code: string
  title: string
  status: RfqStatus
  line_count: number
}

export interface RfqLine {
  id: string
  description: string
  quantity: number
  unit: string
}

export interface RfqDetail extends Rfq {
  lines: RfqLine[]
}

export type QuoteStatus = "received" | "awarded" | "rejected"

export interface Quote {
  id: string
  rfq_id: string
  supplier_id: string
  supplier_name: string
  status: QuoteStatus
  line_count: number
  total: number
}

export interface QuoteLine {
  id: string
  rfq_line_id: string
  rate: number
  amount: number
}

export interface QuoteDetail extends Quote {
  lines: QuoteLine[]
}

export interface GoodsReceipt {
  id: string
  commitment_id: string
  commitment_code: string
  code: string
  amount: number
  received_on: string | null
  note: string
  item_id: string | null
  quantity: number | null
  warehouse_id: string | null
}

export type SupplierInvoiceStatus = "received" | "approved" | "rejected"

export interface SupplierInvoice {
  id: string
  commitment_id: string
  commitment_code: string
  code: string
  amount: number
  status: SupplierInvoiceStatus
  invoice_date: string | null
  note: string
  withholding_tax_rate: number
  retention_rate: number
  withholding_tax_amount: number
  retention_amount: number
  net_payable: number
  created_by: string | null
  paid_total: number
  payable_total: number
  outstanding: number
  fully_paid: boolean
}

export type PaymentKind = "payment" | "retention_release"

export interface SupplierPayment {
  id: string
  supplier_invoice_id: string
  kind: PaymentKind
  amount: number
  paid_on: string | null
  note: string
}

export interface EarnedValue {
  overall_progress: number
  planned_progress: number
  budget: number
  earned_value: number
  planned_value: number
  actual_cost: number
  cost_variance: number
  schedule_variance: number
  cpi: number | null
  spi: number | null
  currency: string
}

export interface BaselinePoint {
  id: string
  planned_on: string
  planned_pct: number
}

export interface BaselinePointInput {
  planned_on: string
  planned_pct: number
}

export interface Dashboard {
  project_count: number
  currency: string
  budget_total: number
  committed_total: number
  actual_total: number
  variance_total: number
  inventory_value: number
  ap_outstanding_total: number
  open_invoice_count: number
}

export type ProgressClaimStatus = "draft" | "approved" | "rejected"

export interface ProgressClaim {
  id: string
  commitment_id: string
  commitment_code: string
  period: string
  cumulative_pct: number
  gross_amount: number
  retention_rate: number
  retention_amount: number
  net_amount: number
  status: ProgressClaimStatus
  approved_on: string | null
}

export type InventoryStatus = "active" | "archived"

export interface InventoryItem {
  id: string
  code: string
  name: string
  unit: string
  status: InventoryStatus
}

export interface Warehouse {
  id: string
  code: string
  name: string
  status: InventoryStatus
}

export type StockMoveKind = "receipt" | "issue" | "adjustment" | "transfer_in" | "transfer_out"
export type ManualMoveKind = "receipt" | "issue" | "adjustment"

export interface StockMove {
  id: string
  item_id: string
  warehouse_id: string
  kind: StockMoveKind
  quantity: number
  unit_cost: number | null
  occurred_on: string | null
  reference: string
  note: string
}

export interface StockLevel {
  item_id: string
  item_code: string
  item_name: string
  unit: string
  warehouse_id: string
  warehouse_code: string
  warehouse_name: string
  on_hand: number
  avg_cost: number
  value: number
}

export interface CostControlLine {
  id: string
  classification_code: string
  description: string
  unit: string
  quantity: number
  budget: BudgetSplit
}

export interface CostControlDetail extends CostControl {
  report: CostReport
  lines: CostControlLine[]
}

// --- Digital Twin (Milestone 6) ---

export type ZoneStatus = "not_started" | "in_progress" | "complete"

export interface Zone {
  id: string
  name: string
  progress_percent: number
  status: ZoneStatus
}

export type IssueSeverity = "low" | "medium" | "high" | "critical"
export type IssueStatus = "open" | "in_progress" | "closed"

export interface Issue {
  id: string
  zone_id: string | null
  zone_name: string | null
  element_guid: string | null
  title: string
  description: string
  severity: IssueSeverity
  status: IssueStatus
  raised_on: string | null
}

export interface TwinSummary {
  project_id: string
  zone_count: number
  overall_progress: number
  open_issue_count: number
  open_by_severity: Record<string, number>
}

export interface ElementStatus {
  guid: string
  zone_name: string
  status: ZoneStatus
  progress: number
}

export interface Heatmap {
  model_version_id: string | null
  elements: ElementStatus[]
  issue_guids: string[]
}

export interface ProgressSnapshot {
  id: string
  captured_on: string
  overall_progress: number
  zone_count: number
}

// --- AI agent workforce / insights (Milestone 7) ---

export type InsightCategory = "cost" | "quality" | "procurement" | "schedule"
export type InsightSeverity = "info" | "warning" | "critical"

export interface Insight {
  category: InsightCategory
  severity: InsightSeverity
  title: string
  detail: string
  link: string
}

export interface AssistantStatus {
  configured: boolean
  provider: string
  model: string
}
