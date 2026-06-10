"""FastAPI dependency wiring: DB session, services, auth/RBAC, across all contexts."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.assistant import AssistantService, LlmPort
from boq.application.boq import (
    AuditLogRepository,
    BoqItemRepository,
    BoqRepository,
    BoqService,
)
from boq.application.classification import ClassificationRepository, ClassificationService
from boq.application.cost_control import CostControlRepository, CostControlService
from boq.application.dashboard import DashboardService
from boq.application.earned_value import EarnedValueService
from boq.application.identity.ports import (
    PasswordHasher,
    RefreshTokenRepository,
    TokenService,
    UserRepository,
)
from boq.application.identity.services import AuthService, UserService
from boq.application.insights import InsightService
from boq.application.inventory import (
    InventoryItemRepository,
    InventoryService,
    StockMoveRepository,
    StockService,
    WarehouseRepository,
)
from boq.application.material_issue import MaterialIssueService
from boq.application.models import (
    ModelUploadService,
    ModelVersionRepository,
    StoragePort,
    TaskQueuePort,
)
from boq.application.pricing import PricingService, RateCardRepository
from boq.application.procurement import (
    GoodsReceiptRepository,
    GoodsReceiptService,
    ProgressClaimRepository,
    ProgressClaimService,
    QuoteRepository,
    QuoteService,
    RfqRepository,
    RfqService,
    SupplierInvoiceRepository,
    SupplierInvoiceService,
    SupplierPaymentRepository,
    SupplierPaymentService,
    SupplierRepository,
    SupplierService,
)
from boq.application.projects import ProjectRepository, ProjectService
from boq.application.takeoff import ElementRepository
from boq.application.twin import (
    BaselineRepository,
    IssueRepository,
    SnapshotRepository,
    TwinService,
    ZoneRepository,
)
from boq.core.config import Settings, get_settings
from boq.domain.identity.entities import Role
from boq.infrastructure.boq import (
    SqlAlchemyAuditLogRepository,
    SqlAlchemyBoqItemRepository,
    SqlAlchemyBoqRepository,
)
from boq.infrastructure.classification import SqlAlchemyClassificationRepository
from boq.infrastructure.cost_control import SqlAlchemyCostControlRepository
from boq.infrastructure.export import BoqExporter
from boq.infrastructure.identity.repositories import (
    SqlAlchemyRefreshTokenRepository,
    SqlAlchemyUserRepository,
)
from boq.infrastructure.inventory import (
    SqlAlchemyInventoryItemRepository,
    SqlAlchemyStockMoveRepository,
    SqlAlchemyWarehouseRepository,
)
from boq.infrastructure.llm import GeminiLlmAdapter, NullLlmAdapter, OpenAiLlmAdapter
from boq.infrastructure.models import SqlAlchemyModelVersionRepository
from boq.infrastructure.pricing import SqlAlchemyRateCardRepository
from boq.infrastructure.procurement import (
    SqlAlchemyGoodsReceiptRepository,
    SqlAlchemyProgressClaimRepository,
    SqlAlchemyQuoteRepository,
    SqlAlchemyRfqRepository,
    SqlAlchemySupplierInvoiceRepository,
    SqlAlchemySupplierPaymentRepository,
    SqlAlchemySupplierRepository,
)
from boq.infrastructure.projects import SqlAlchemyProjectRepository
from boq.infrastructure.security.hasher import Argon2PasswordHasher
from boq.infrastructure.security.jwt import JwtTokenService
from boq.infrastructure.takeoff import SqlAlchemyElementRepository
from boq.infrastructure.tasks.queue import ArqTaskQueue, NullTaskQueue
from boq.infrastructure.twin import (
    SqlAlchemyBaselineRepository,
    SqlAlchemyIssueRepository,
    SqlAlchemySnapshotRepository,
    SqlAlchemyZoneRepository,
)


@dataclass(slots=True)
class CurrentUser:
    id: UUID
    role: Role
    org_id: UUID


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield a request-scoped session; commit on success, roll back on error."""
    db = request.app.state.db
    async with db.sessionmaker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def get_settings_dep() -> Settings:
    return get_settings()


# --- Identity ---


def get_password_hasher() -> PasswordHasher:
    return Argon2PasswordHasher()


def get_token_service(settings: Settings = Depends(get_settings_dep)) -> TokenService:
    return JwtTokenService(
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
        access_ttl_seconds=settings.access_token_ttl_seconds,
        refresh_ttl_seconds=settings.refresh_token_ttl_seconds,
    )


def get_user_repository(session: AsyncSession = Depends(get_session)) -> UserRepository:
    return SqlAlchemyUserRepository(session)


def get_refresh_repository(
    session: AsyncSession = Depends(get_session),
) -> RefreshTokenRepository:
    return SqlAlchemyRefreshTokenRepository(session)


def get_auth_service(
    users: UserRepository = Depends(get_user_repository),
    refresh_tokens: RefreshTokenRepository = Depends(get_refresh_repository),
    hasher: PasswordHasher = Depends(get_password_hasher),
    tokens: TokenService = Depends(get_token_service),
    settings: Settings = Depends(get_settings_dep),
) -> AuthService:
    return AuthService(
        users=users,
        refresh_tokens=refresh_tokens,
        hasher=hasher,
        tokens=tokens,
        access_ttl_seconds=settings.access_token_ttl_seconds,
    )


def get_user_service(
    users: UserRepository = Depends(get_user_repository),
    hasher: PasswordHasher = Depends(get_password_hasher),
) -> UserService:
    return UserService(users=users, hasher=hasher)


# --- Projects / models / takeoff ---


def get_storage(request: Request) -> StoragePort:
    storage: StoragePort = request.app.state.storage
    return storage


def get_task_queue(request: Request) -> TaskQueuePort:
    pool = getattr(request.app.state, "arq_pool", None)
    return ArqTaskQueue(pool) if pool is not None else NullTaskQueue()


def get_project_repository(session: AsyncSession = Depends(get_session)) -> ProjectRepository:
    return SqlAlchemyProjectRepository(session)


def get_project_service(
    projects: ProjectRepository = Depends(get_project_repository),
) -> ProjectService:
    return ProjectService(projects=projects)


def get_model_repository(session: AsyncSession = Depends(get_session)) -> ModelVersionRepository:
    return SqlAlchemyModelVersionRepository(session)


def get_element_repository(session: AsyncSession = Depends(get_session)) -> ElementRepository:
    return SqlAlchemyElementRepository(session)


def get_model_upload_service(
    models: ModelVersionRepository = Depends(get_model_repository),
    projects: ProjectRepository = Depends(get_project_repository),
    storage: StoragePort = Depends(get_storage),
    queue: TaskQueuePort = Depends(get_task_queue),
) -> ModelUploadService:
    return ModelUploadService(models=models, projects=projects, storage=storage, queue=queue)


# --- Classification / BOQ ---


def get_classification_repository(
    session: AsyncSession = Depends(get_session),
) -> ClassificationRepository:
    return SqlAlchemyClassificationRepository(session)


def get_classification_service(
    classification: ClassificationRepository = Depends(get_classification_repository),
) -> ClassificationService:
    return ClassificationService(classification=classification)


def get_rate_card_repository(
    session: AsyncSession = Depends(get_session),
) -> RateCardRepository:
    return SqlAlchemyRateCardRepository(session)


def get_pricing_service(
    rate_cards: RateCardRepository = Depends(get_rate_card_repository),
) -> PricingService:
    return PricingService(rate_cards=rate_cards)


def get_boq_repository(session: AsyncSession = Depends(get_session)) -> BoqRepository:
    return SqlAlchemyBoqRepository(session)


def get_boq_item_repository(session: AsyncSession = Depends(get_session)) -> BoqItemRepository:
    return SqlAlchemyBoqItemRepository(session)


def get_audit_repository(session: AsyncSession = Depends(get_session)) -> AuditLogRepository:
    return SqlAlchemyAuditLogRepository(session)


def get_boq_service(
    boqs: BoqRepository = Depends(get_boq_repository),
    items: BoqItemRepository = Depends(get_boq_item_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
    projects: ProjectRepository = Depends(get_project_repository),
    models: ModelVersionRepository = Depends(get_model_repository),
    elements: ElementRepository = Depends(get_element_repository),
    classification: ClassificationRepository = Depends(get_classification_repository),
    rate_cards: RateCardRepository = Depends(get_rate_card_repository),
) -> BoqService:
    return BoqService(
        boqs=boqs,
        items=items,
        audit=audit,
        projects=projects,
        models=models,
        elements=elements,
        classification=classification,
        rate_cards=rate_cards,
    )


def get_boq_exporter() -> BoqExporter:
    return BoqExporter()


# --- Cost Control ---


def get_cost_control_repository(
    session: AsyncSession = Depends(get_session),
) -> CostControlRepository:
    return SqlAlchemyCostControlRepository(session)


def get_cost_control_service(
    cost_controls: CostControlRepository = Depends(get_cost_control_repository),
    boqs: BoqRepository = Depends(get_boq_repository),
    items: BoqItemRepository = Depends(get_boq_item_repository),
    projects: ProjectRepository = Depends(get_project_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> CostControlService:
    return CostControlService(
        cost_controls=cost_controls, boqs=boqs, items=items, projects=projects, audit=audit
    )


# --- Procurement ---


def get_supplier_repository(session: AsyncSession = Depends(get_session)) -> SupplierRepository:
    return SqlAlchemySupplierRepository(session)


def get_supplier_service(
    suppliers: SupplierRepository = Depends(get_supplier_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> SupplierService:
    return SupplierService(suppliers=suppliers, audit=audit)


def get_rfq_repository(session: AsyncSession = Depends(get_session)) -> RfqRepository:
    return SqlAlchemyRfqRepository(session)


def get_rfq_service(
    rfqs: RfqRepository = Depends(get_rfq_repository),
    projects: ProjectRepository = Depends(get_project_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> RfqService:
    return RfqService(rfqs=rfqs, projects=projects, audit=audit)


def get_quote_repository(session: AsyncSession = Depends(get_session)) -> QuoteRepository:
    return SqlAlchemyQuoteRepository(session)


def get_quote_service(
    quotes: QuoteRepository = Depends(get_quote_repository),
    rfqs: RfqRepository = Depends(get_rfq_repository),
    suppliers: SupplierRepository = Depends(get_supplier_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> QuoteService:
    return QuoteService(quotes=quotes, rfqs=rfqs, suppliers=suppliers, audit=audit)


def get_goods_receipt_repository(
    session: AsyncSession = Depends(get_session),
) -> GoodsReceiptRepository:
    return SqlAlchemyGoodsReceiptRepository(session)


def get_supplier_invoice_repository(
    session: AsyncSession = Depends(get_session),
) -> SupplierInvoiceRepository:
    return SqlAlchemySupplierInvoiceRepository(session)


def get_supplier_invoice_service(
    invoices: SupplierInvoiceRepository = Depends(get_supplier_invoice_repository),
    cost_controls: CostControlRepository = Depends(get_cost_control_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> SupplierInvoiceService:
    return SupplierInvoiceService(invoices=invoices, cost_controls=cost_controls, audit=audit)


def get_supplier_payment_repository(
    session: AsyncSession = Depends(get_session),
) -> SupplierPaymentRepository:
    return SqlAlchemySupplierPaymentRepository(session)


def get_supplier_payment_service(
    payments: SupplierPaymentRepository = Depends(get_supplier_payment_repository),
    invoices: SupplierInvoiceRepository = Depends(get_supplier_invoice_repository),
    cost_controls: CostControlRepository = Depends(get_cost_control_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> SupplierPaymentService:
    return SupplierPaymentService(
        payments=payments, invoices=invoices, cost_controls=cost_controls, audit=audit
    )


def get_progress_claim_repository(
    session: AsyncSession = Depends(get_session),
) -> ProgressClaimRepository:
    return SqlAlchemyProgressClaimRepository(session)


def get_progress_claim_service(
    claims: ProgressClaimRepository = Depends(get_progress_claim_repository),
    cost_controls: CostControlRepository = Depends(get_cost_control_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> ProgressClaimService:
    return ProgressClaimService(claims=claims, cost_controls=cost_controls, audit=audit)


# --- Inventory ---


def get_inventory_item_repository(
    session: AsyncSession = Depends(get_session),
) -> InventoryItemRepository:
    return SqlAlchemyInventoryItemRepository(session)


def get_warehouse_repository(session: AsyncSession = Depends(get_session)) -> WarehouseRepository:
    return SqlAlchemyWarehouseRepository(session)


def get_inventory_service(
    items: InventoryItemRepository = Depends(get_inventory_item_repository),
    warehouses: WarehouseRepository = Depends(get_warehouse_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> InventoryService:
    return InventoryService(items=items, warehouses=warehouses, audit=audit)


def get_stock_move_repository(
    session: AsyncSession = Depends(get_session),
) -> StockMoveRepository:
    return SqlAlchemyStockMoveRepository(session)


def get_stock_service(
    stock_moves: StockMoveRepository = Depends(get_stock_move_repository),
    items: InventoryItemRepository = Depends(get_inventory_item_repository),
    warehouses: WarehouseRepository = Depends(get_warehouse_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> StockService:
    return StockService(
        stock_moves=stock_moves, items=items, warehouses=warehouses, audit=audit
    )


# Defined here (after the inventory providers) because a goods receipt can auto-post a stock move
# via StockService — the procure-to-inventory link (M5.3).
def get_goods_receipt_service(
    goods_receipts: GoodsReceiptRepository = Depends(get_goods_receipt_repository),
    cost_controls: CostControlRepository = Depends(get_cost_control_repository),
    stock: StockService = Depends(get_stock_service),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> GoodsReceiptService:
    return GoodsReceiptService(
        goods_receipts=goods_receipts,
        cost_controls=cost_controls,
        stock=stock,
        audit=audit,
    )


# Material issue → cost (ADR-026): draws stock down and books a Cost Control actual at moving-avg.
def get_material_issue_service(
    stock: StockService = Depends(get_stock_service),
    cost_controls: CostControlRepository = Depends(get_cost_control_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> MaterialIssueService:
    return MaterialIssueService(stock=stock, cost_controls=cost_controls, audit=audit)


# --- Digital Twin ---


def get_zone_repository(session: AsyncSession = Depends(get_session)) -> ZoneRepository:
    return SqlAlchemyZoneRepository(session)


def get_issue_repository(session: AsyncSession = Depends(get_session)) -> IssueRepository:
    return SqlAlchemyIssueRepository(session)


def get_snapshot_repository(session: AsyncSession = Depends(get_session)) -> SnapshotRepository:
    return SqlAlchemySnapshotRepository(session)


def get_baseline_repository(session: AsyncSession = Depends(get_session)) -> BaselineRepository:
    return SqlAlchemyBaselineRepository(session)


def get_twin_service(
    projects: ProjectRepository = Depends(get_project_repository),
    zones: ZoneRepository = Depends(get_zone_repository),
    issues: IssueRepository = Depends(get_issue_repository),
    snapshots: SnapshotRepository = Depends(get_snapshot_repository),
    baseline: BaselineRepository = Depends(get_baseline_repository),
    audit: AuditLogRepository = Depends(get_audit_repository),
) -> TwinService:
    return TwinService(
        projects=projects,
        zones=zones,
        issues=issues,
        snapshots=snapshots,
        baseline=baseline,
        audit=audit,
    )


# --- AI agent workforce (insights) ---


def get_insight_service(
    cost_control: CostControlService = Depends(get_cost_control_service),
    twin: TwinService = Depends(get_twin_service),
    invoices: SupplierInvoiceService = Depends(get_supplier_invoice_service),
) -> InsightService:
    return InsightService(cost_control=cost_control, twin=twin, invoices=invoices)


def get_llm_port(settings: Settings = Depends(get_settings_dep)) -> LlmPort:
    # A real adapter only when a provider key is set; otherwise the assistant is "not configured".
    # llm_base_url is an optional override; when unset each adapter uses its own default endpoint.
    key = settings.llm_api_key
    if key and settings.llm_provider == "openai":
        return OpenAiLlmAdapter(
            api_key=key,
            model=settings.llm_model,
            base_url=settings.llm_base_url or "https://api.openai.com",
            timeout=settings.llm_timeout_seconds,
        )
    if key and settings.llm_provider == "gemini":
        return GeminiLlmAdapter(
            api_key=key,
            model=settings.llm_model,
            base_url=settings.llm_base_url or "https://generativelanguage.googleapis.com",
            timeout=settings.llm_timeout_seconds,
        )
    return NullLlmAdapter(provider=settings.llm_provider, model=settings.llm_model)


def get_assistant_service(
    llm: LlmPort = Depends(get_llm_port),
    insights: InsightService = Depends(get_insight_service),
    twin: TwinService = Depends(get_twin_service),
    cost_control: CostControlService = Depends(get_cost_control_service),
    projects: ProjectRepository = Depends(get_project_repository),
) -> AssistantService:
    return AssistantService(
        llm=llm, insights=insights, twin=twin, cost_control=cost_control, projects=projects
    )


# --- Authentication / authorization ---

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    tokens: TokenService = Depends(get_token_service),
) -> CurrentUser:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = tokens.decode(credentials.credentials)
    except Exception as exc:  # noqa: BLE001 — any decode failure means unauthenticated
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        ) from exc
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
    try:
        return CurrentUser(
            id=UUID(str(payload["sub"])),
            role=Role(str(payload["role"])),
            org_id=UUID(str(payload["org"])),
        )
    except (KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token"
        ) from exc


def require_roles(*roles: Role) -> Callable[[CurrentUser], CurrentUser]:
    """Build a dependency that allows only the given roles."""

    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role"
            )
        return user

    return checker


# Portfolio dashboard (ADR-029): read-only org rollup composing cost / inventory / AP. Defined last,
# after the stock + cost-control + invoice providers it depends on.
def get_dashboard_service(
    projects: ProjectRepository = Depends(get_project_repository),
    cost_control: CostControlService = Depends(get_cost_control_service),
    stock: StockService = Depends(get_stock_service),
    invoices: SupplierInvoiceRepository = Depends(get_supplier_invoice_repository),
) -> DashboardService:
    return DashboardService(
        projects=projects, cost_control=cost_control, stock=stock, invoices=invoices
    )


# Earned Value (ADR-030): joins Digital Twin progress with Cost Control budget/actuals.
def get_earned_value_service(
    twin: TwinService = Depends(get_twin_service),
    cost_control: CostControlService = Depends(get_cost_control_service),
) -> EarnedValueService:
    return EarnedValueService(twin=twin, cost_control=cost_control)
