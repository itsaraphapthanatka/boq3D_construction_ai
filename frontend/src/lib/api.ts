import type {
  Dashboard,
  EarnedValue,
  AssistantStatus,
  BaselinePoint,
  BaselinePointInput,
  Boq,
  BoqApplyResult,
  BoqDetail,
  BoqItem,
  BoqItemPage,
  ClassificationSystem,
  Commitment,
  CostControl,
  CostControlDetail,
  CostEntry,
  ElementPage,
  GoodsReceipt,
  Heatmap,
  Insight,
  InventoryItem,
  Issue,
  IssueSeverity,
  IssueStatus,
  ManualMoveKind,
  PaymentKind,
  ProgressClaim,
  ProgressSnapshot,
  Quote,
  StockLevel,
  StockMove,
  SupplierInvoice,
  SupplierPayment,
  TwinSummary,
  Warehouse,
  Zone,
  Rfq,
  RfqDetail,
  RfqLine,
  Supplier,
  Variation,
  Me,
  ModelVersion,
  Project,
  RateCard,
  RateCardDetail,
  RateCardItem,
  TokenResponse,
} from "@/types"

const BASE = (import.meta.env.VITE_API_BASE_URL ?? "") + "/api/v1"

let accessToken: string | null = null
let refreshToken: string | null = null
let onSessionRefreshed: ((tokens: TokenResponse) => void) | null = null
let onSessionExpired: (() => void) | null = null
let refreshInFlight: Promise<boolean> | null = null

export function setAccessToken(token: string | null): void {
  accessToken = token
}

export function setRefreshToken(token: string | null): void {
  refreshToken = token
}

/** Register session callbacks: persist rotated tokens, and react to an unrecoverable 401. */
export function configureAuth(opts: {
  onSessionRefreshed?: (tokens: TokenResponse) => void
  onSessionExpired?: () => void
}): void {
  onSessionRefreshed = opts.onSessionRefreshed ?? null
  onSessionExpired = opts.onSessionExpired ?? null
}

/** Exchange the (rotating) refresh token for a new access token. Single-flight. */
function refreshSession(): Promise<boolean> {
  if (!refreshToken) return Promise.resolve(false)
  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      try {
        const res = await fetch(`${BASE}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        })
        if (!res.ok) return false
        const tokens = (await res.json()) as TokenResponse
        accessToken = tokens.access_token
        refreshToken = tokens.refresh_token
        onSessionRefreshed?.(tokens)
        return true
      } catch {
        return false
      } finally {
        refreshInFlight = null
      }
    })()
  }
  return refreshInFlight
}

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message)
    this.name = "ApiError"
  }
}

function errorDetail(data: unknown, fallback: string): string {
  if (data && typeof data === "object") {
    const record = data as Record<string, unknown>
    if (typeof record.detail === "string") return record.detail
    if (typeof record.title === "string") return record.title
  }
  return fallback
}

function authHeaders(): Record<string, string> {
  return accessToken ? { Authorization: `Bearer ${accessToken}` } : {}
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  form?: FormData,
  retried = false,
): Promise<T> {
  const headers: Record<string, string> = { ...authHeaders() }
  let payload: BodyInit | undefined
  if (form) {
    payload = form
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json"
    payload = JSON.stringify(body)
  }
  const res = await fetch(`${BASE}${path}`, { method, headers, body: payload })
  // Access tokens are short-lived (15 min). On 401, try a one-shot refresh, then retry once.
  // (Exclude login/refresh themselves — a 401 there is bad creds / a dead refresh token, not expiry.)
  if (res.status === 401 && !retried && path !== "/auth/login" && path !== "/auth/refresh") {
    if (await refreshSession()) {
      return request<T>(method, path, body, form, true)
    }
    onSessionExpired?.()
  }
  if (res.status === 204) return undefined as T
  const text = await res.text()
  const data: unknown = text ? JSON.parse(text) : null
  if (!res.ok) {
    throw new ApiError(res.status, errorDetail(data, res.statusText))
  }
  return data as T
}

export interface ProjectInput {
  code: string
  name: string
  description?: string
  currency: string
}

export interface BoqGenerateInput {
  model_version_id: string
  classification_system_id: string
  name: string
}

export interface OverrideInput {
  row_version: number
  override_reason: string
  quantity?: number
  description?: string
  rate?: number
}

export interface MarkupInput {
  overhead_pct: number
  profit_pct: number
  contingency_pct: number
}

export interface RateCardInput {
  name: string
  currency: string
  version: string
  source?: string
}

export interface RateLineInput {
  classification_code: string
  unit?: string | null
  rate?: number
  labor?: number
  material?: number
  equipment?: number
  description?: string | null
}

export interface CostControlCreateInput {
  boq_id: string
  name: string
}

export interface CostEntryCreateInput {
  cost_control_line_id: string
  category: "labor" | "material" | "equipment" | "other"
  description?: string
  amount: number
  occurred_on?: string | null
}

export interface MaterialIssueInput {
  cost_control_line_id: string
  item_id: string
  warehouse_id: string
  quantity: number
  occurred_on?: string | null
  note?: string
}

export interface MaterialIssueResult {
  cost_entry: CostEntry
  item_id: string
  warehouse_id: string
  quantity: number
  unit_cost: number
  amount: number
}

export interface CommitmentCreateInput {
  code: string
  vendor?: string
  status?: "draft" | "issued" | "closed"
  committed_on?: string | null
  lines: {
    cost_control_line_id: string
    category: "labor" | "material" | "equipment" | "other"
    description?: string
    amount: number
  }[]
}

export interface VariationCreateInput {
  code: string
  description?: string
  status?: "draft" | "approved" | "rejected"
  approved_on?: string | null
  lines: {
    cost_control_line_id?: string | null
    category: "labor" | "material" | "equipment" | "other"
    description?: string
    amount: number
  }[]
}

export interface SupplierCreateInput {
  code: string
  name: string
  contact_email?: string | null
  contact_phone?: string | null
}

export interface SupplierUpdateInput {
  name?: string
  contact_email?: string | null
  contact_phone?: string | null
  status?: "active" | "archived"
}

export interface RfqCreateInput {
  code: string
  title: string
}

export interface RfqLineInput {
  description: string
  quantity: number
  unit: string
}

export interface QuoteCreateInput {
  supplier_id: string
  lines: { rfq_line_id: string; rate: number }[]
}

export interface GoodsReceiptCreateInput {
  code: string
  amount: number
  received_on?: string | null
  note?: string
  // Optional auto stock-in (M5.3): supply all three to post a receipt stock move.
  item_id?: string
  quantity?: number
  warehouse_id?: string
}

export interface SupplierInvoiceCreateInput {
  code: string
  amount: number
  invoice_date?: string | null
  note?: string
  withholding_tax_rate?: number
  retention_rate?: number
}

export interface SupplierPaymentInput {
  kind: PaymentKind
  amount: number
  paid_on?: string | null
  note?: string
}

export interface ProgressClaimInput {
  period?: string
  cumulative_pct: number
  retention_rate?: number
}

export interface ItemCreateInput {
  code: string
  name: string
  unit: string
}

export interface WarehouseCreateInput {
  code: string
  name: string
}

export type InventoryUpdateInput = {
  name?: string
  unit?: string
  status?: "active" | "archived"
}

export interface StockMoveInput {
  warehouse_id: string
  kind: ManualMoveKind
  quantity: number
  unit_cost?: number | null
  occurred_on?: string | null
  note?: string
}

export interface StockTransferInput {
  item_id: string
  from_warehouse_id: string
  to_warehouse_id: string
  quantity: number
  occurred_on?: string | null
  note?: string
}

export interface TwinIssueCreateInput {
  title: string
  description?: string
  severity?: IssueSeverity
  zone_id?: string
  element_guid?: string
  raised_on?: string | null
}

export interface TwinIssueUpdateInput {
  title?: string
  description?: string
  severity?: IssueSeverity
  status?: IssueStatus
}

export const api = {
  login: (email: string, password: string) =>
    request<TokenResponse>("POST", "/auth/login", { email, password }),
  me: () => request<Me>("GET", "/auth/me"),
  listProjects: () => request<Project[]>("GET", "/projects"),
  createProject: (input: ProjectInput) => request<Project>("POST", "/projects", input),
  getProject: (id: string) => request<Project>("GET", `/projects/${id}`),
  listModels: (projectId: string) =>
    request<ModelVersion[]>("GET", `/projects/${projectId}/models`),
  uploadModel: (projectId: string, file: File) => {
    const form = new FormData()
    form.append("file", file)
    return request<ModelVersion>("POST", `/projects/${projectId}/models`, undefined, form)
  },
  getModel: (id: string) => request<ModelVersion>("GET", `/models/${id}`),
  getModelFile: async (id: string): Promise<ArrayBuffer> => {
    const res = await fetch(`${BASE}/models/${id}/file`, { headers: authHeaders() })
    if (!res.ok) throw new ApiError(res.status, "Failed to load IFC file")
    return res.arrayBuffer()
  },
  listElements: (id: string, limit = 50, offset = 0) =>
    request<ElementPage>("GET", `/models/${id}/elements?limit=${limit}&offset=${offset}`),
  listSystems: () => request<ClassificationSystem[]>("GET", "/classification-systems"),
  listBoqs: (projectId: string) => request<Boq[]>("GET", `/projects/${projectId}/boqs`),
  generateBoq: (projectId: string, input: BoqGenerateInput) =>
    request<Boq>("POST", `/projects/${projectId}/boqs`, input),
  getBoq: (id: string) => request<BoqDetail>("GET", `/boqs/${id}`),
  listBoqItems: (id: string, limit = 500, offset = 0) =>
    request<BoqItemPage>("GET", `/boqs/${id}/items?limit=${limit}&offset=${offset}`),
  overrideItem: (boqId: string, itemId: string, input: OverrideInput) =>
    request<BoqItem>("PATCH", `/boqs/${boqId}/items/${itemId}`, input),
  applyRateCard: (boqId: string, rateCardId: string) =>
    request<BoqApplyResult>("POST", `/boqs/${boqId}/apply-rate-card`, {
      rate_card_id: rateCardId,
    }),
  setMarkup: (boqId: string, input: MarkupInput) =>
    request<BoqDetail>("PATCH", `/boqs/${boqId}/markup`, input),
  finalizeBoq: (id: string) => request<Boq>("POST", `/boqs/${id}/finalize`),
  deleteBoq: (id: string) => request<void>("DELETE", `/boqs/${id}`),
  listRateCards: () => request<RateCard[]>("GET", "/rate-cards"),
  createRateCard: (input: RateCardInput) => request<RateCard>("POST", "/rate-cards", input),
  getRateCard: (id: string) => request<RateCardDetail>("GET", `/rate-cards/${id}`),
  addRateCardItems: (id: string, items: RateLineInput[]) =>
    request<RateCardItem[]>("POST", `/rate-cards/${id}/items`, { items }),
  updateRateCardItem: (
    cardId: string,
    itemId: string,
    input: { rate?: number; labor?: number; material?: number; equipment?: number; description?: string },
  ) => request<RateCardItem>("PATCH", `/rate-cards/${cardId}/items/${itemId}`, input),
  deleteRateCardItem: (cardId: string, itemId: string) =>
    request<void>("DELETE", `/rate-cards/${cardId}/items/${itemId}`),
  listCostControls: (projectId: string) =>
    request<CostControl[]>("GET", `/projects/${projectId}/cost-controls`),
  createCostControl: (projectId: string, input: CostControlCreateInput) =>
    request<CostControl>("POST", `/projects/${projectId}/cost-controls`, input),
  getCostControl: (id: string) => request<CostControlDetail>("GET", `/cost-controls/${id}`),
  listCostEntries: (id: string) =>
    request<CostEntry[]>("GET", `/cost-controls/${id}/cost-entries`),
  recordCostEntry: (id: string, input: CostEntryCreateInput) =>
    request<CostEntry>("POST", `/cost-controls/${id}/cost-entries`, input),
  issueMaterial: (id: string, input: MaterialIssueInput) =>
    request<MaterialIssueResult>("POST", `/cost-controls/${id}/material-issues`, input),
  listCommitments: (id: string) =>
    request<Commitment[]>("GET", `/cost-controls/${id}/commitments`),
  recordCommitment: (id: string, input: CommitmentCreateInput) =>
    request<Commitment>("POST", `/cost-controls/${id}/commitments`, input),
  listVariations: (id: string) =>
    request<Variation[]>("GET", `/cost-controls/${id}/variations`),
  recordVariation: (id: string, input: VariationCreateInput) =>
    request<Variation>("POST", `/cost-controls/${id}/variations`, input),
  listSuppliers: () => request<Supplier[]>("GET", "/suppliers"),
  createSupplier: (input: SupplierCreateInput) => request<Supplier>("POST", "/suppliers", input),
  updateSupplier: (id: string, input: SupplierUpdateInput) =>
    request<Supplier>("PATCH", `/suppliers/${id}`, input),
  listRfqs: (projectId: string) => request<Rfq[]>("GET", `/projects/${projectId}/rfqs`),
  createRfq: (projectId: string, input: RfqCreateInput) =>
    request<Rfq>("POST", `/projects/${projectId}/rfqs`, input),
  getRfq: (id: string) => request<RfqDetail>("GET", `/rfqs/${id}`),
  addRfqLine: (id: string, input: RfqLineInput) =>
    request<RfqLine>("POST", `/rfqs/${id}/lines`, input),
  updateRfqStatus: (id: string, status: "draft" | "sent" | "closed") =>
    request<Rfq>("PATCH", `/rfqs/${id}`, { status }),
  listQuotes: (rfqId: string) => request<Quote[]>("GET", `/rfqs/${rfqId}/quotes`),
  createQuote: (rfqId: string, input: QuoteCreateInput) =>
    request<Quote>("POST", `/rfqs/${rfqId}/quotes`, input),
  awardQuote: (quoteId: string) => request<Quote>("POST", `/quotes/${quoteId}/award`),
  listGoodsReceipts: (costControlId: string) =>
    request<GoodsReceipt[]>("GET", `/cost-controls/${costControlId}/goods-receipts`),
  recordGoodsReceipt: (commitmentId: string, input: GoodsReceiptCreateInput) =>
    request<GoodsReceipt>("POST", `/commitments/${commitmentId}/goods-receipts`, input),
  listSupplierInvoices: (costControlId: string) =>
    request<SupplierInvoice[]>("GET", `/cost-controls/${costControlId}/supplier-invoices`),
  recordSupplierInvoice: (commitmentId: string, input: SupplierInvoiceCreateInput) =>
    request<SupplierInvoice>("POST", `/commitments/${commitmentId}/supplier-invoices`, input),
  approveSupplierInvoice: (id: string) =>
    request<SupplierInvoice>("POST", `/supplier-invoices/${id}/approve`),
  rejectSupplierInvoice: (id: string) =>
    request<SupplierInvoice>("POST", `/supplier-invoices/${id}/reject`),
  recordSupplierPayment: (invoiceId: string, input: SupplierPaymentInput) =>
    request<SupplierPayment>("POST", `/supplier-invoices/${invoiceId}/payments`, input),
  listProjectProgressClaims: (projectId: string) =>
    request<ProgressClaim[]>("GET", `/projects/${projectId}/progress-claims`),
  recordProgressClaim: (commitmentId: string, input: ProgressClaimInput) =>
    request<ProgressClaim>("POST", `/commitments/${commitmentId}/progress-claims`, input),
  approveProgressClaim: (id: string) =>
    request<ProgressClaim>("POST", `/progress-claims/${id}/approve`),
  rejectProgressClaim: (id: string) =>
    request<ProgressClaim>("POST", `/progress-claims/${id}/reject`),
  getDashboard: () => request<Dashboard>("GET", "/dashboard"),
  // Project-scoped procurement worklists (ADR-025 Phase 2) — span all the project's cost controls.
  listProjectCommitments: (projectId: string) =>
    request<Commitment[]>("GET", `/projects/${projectId}/commitments`),
  listProjectGoodsReceipts: (projectId: string) =>
    request<GoodsReceipt[]>("GET", `/projects/${projectId}/goods-receipts`),
  listProjectSupplierInvoices: (projectId: string) =>
    request<SupplierInvoice[]>("GET", `/projects/${projectId}/supplier-invoices`),
  listInventoryItems: () => request<InventoryItem[]>("GET", "/inventory/items"),
  createInventoryItem: (input: ItemCreateInput) =>
    request<InventoryItem>("POST", "/inventory/items", input),
  updateInventoryItem: (id: string, input: InventoryUpdateInput) =>
    request<InventoryItem>("PATCH", `/inventory/items/${id}`, input),
  listWarehouses: () => request<Warehouse[]>("GET", "/inventory/warehouses"),
  createWarehouse: (input: WarehouseCreateInput) =>
    request<Warehouse>("POST", "/inventory/warehouses", input),
  updateWarehouse: (id: string, input: { name?: string; status?: "active" | "archived" }) =>
    request<Warehouse>("PATCH", `/inventory/warehouses/${id}`, input),
  recordStockMove: (itemId: string, input: StockMoveInput) =>
    request<StockMove>("POST", `/inventory/items/${itemId}/moves`, input),
  listStockMoves: (itemId: string) =>
    request<StockMove[]>("GET", `/inventory/items/${itemId}/moves`),
  recordTransfer: (input: StockTransferInput) =>
    request<StockMove[]>("POST", "/inventory/transfers", input),
  stockReport: () => request<StockLevel[]>("GET", "/inventory/stock"),
  syncZones: (projectId: string) =>
    request<Zone[]>("POST", `/projects/${projectId}/twin/zones/sync`),
  listZones: (projectId: string) => request<Zone[]>("GET", `/projects/${projectId}/twin/zones`),
  updateZoneProgress: (projectId: string, zoneId: string, progress: number) =>
    request<Zone>("PATCH", `/projects/${projectId}/twin/zones/${zoneId}`, {
      progress_percent: progress,
    }),
  listTwinIssues: (projectId: string) =>
    request<Issue[]>("GET", `/projects/${projectId}/twin/issues`),
  createTwinIssue: (projectId: string, input: TwinIssueCreateInput) =>
    request<Issue>("POST", `/projects/${projectId}/twin/issues`, input),
  updateTwinIssue: (projectId: string, issueId: string, input: TwinIssueUpdateInput) =>
    request<Issue>("PATCH", `/projects/${projectId}/twin/issues/${issueId}`, input),
  twinSummary: (projectId: string) =>
    request<TwinSummary>("GET", `/projects/${projectId}/twin`),
  twinEarnedValue: (projectId: string) =>
    request<EarnedValue>("GET", `/projects/${projectId}/twin/earned-value`),
  projectInsights: (projectId: string) =>
    request<Insight[]>("GET", `/projects/${projectId}/insights`),
  assistantStatus: (projectId: string) =>
    request<AssistantStatus>("GET", `/projects/${projectId}/assistant/status`),
  assistantAsk: (projectId: string, question: string) =>
    request<{ answer: string }>("POST", `/projects/${projectId}/assistant/ask`, { question }),
  twinHeatmap: (projectId: string) =>
    request<Heatmap>("GET", `/projects/${projectId}/twin/heatmap`),
  captureSnapshot: (projectId: string) =>
    request<ProgressSnapshot>("POST", `/projects/${projectId}/twin/snapshots`, {}),
  listSnapshots: (projectId: string) =>
    request<ProgressSnapshot[]>("GET", `/projects/${projectId}/twin/snapshots`),
  twinBaseline: (projectId: string) =>
    request<BaselinePoint[]>("GET", `/projects/${projectId}/twin/baseline`),
  setTwinBaseline: (projectId: string, points: BaselinePointInput[]) =>
    request<BaselinePoint[]>("PUT", `/projects/${projectId}/twin/baseline`, { points }),
  exportBoq: async (id: string, fmt: "xlsx" | "csv"): Promise<Blob> => {
    const res = await fetch(`${BASE}/boqs/${id}/export?format=${fmt}`, { headers: authHeaders() })
    if (!res.ok) throw new ApiError(res.status, "Export failed")
    return res.blob()
  },
}
