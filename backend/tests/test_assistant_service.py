from __future__ import annotations

import json
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.assistant import (
    AssistantService,
    AssistantUnavailable,
    LlmPort,
    build_context,
)
from boq.application.cost_control import CostControlService
from boq.application.insights import InsightService
from boq.application.procurement import SupplierInvoiceService
from boq.application.twin import IssueDraft, TwinService
from boq.core.config import Settings
from boq.domain.insights import Insight, InsightCategory, InsightSeverity
from boq.domain.projects import ProjectNotFound
from boq.domain.twin import IssueSeverity, TwinSummary
from boq.infrastructure.boq import (
    SqlAlchemyAuditLogRepository,
    SqlAlchemyBoqItemRepository,
    SqlAlchemyBoqRepository,
)
from boq.infrastructure.cost_control import SqlAlchemyCostControlRepository
from boq.infrastructure.db.session import Database
from boq.infrastructure.llm import GeminiLlmAdapter, NullLlmAdapter, OpenAiLlmAdapter
from boq.infrastructure.procurement import SqlAlchemySupplierInvoiceRepository
from boq.infrastructure.projects import ProjectModel, SqlAlchemyProjectRepository
from boq.infrastructure.twin import (
    SqlAlchemyBaselineRepository,
    SqlAlchemyIssueRepository,
    SqlAlchemySnapshotRepository,
    SqlAlchemyZoneRepository,
)
from boq.presentation.dependencies import get_llm_port


class _FakeLlm(LlmPort):
    def __init__(self, *, available: bool = True, answer: str = "ANSWER") -> None:
        self._available = available
        self._answer = answer
        self.last_system: str | None = None
        self.last_prompt: str | None = None

    @property
    def available(self) -> bool:
        return self._available

    @property
    def provider(self) -> str:
        return "fake"

    @property
    def model(self) -> str:
        return "fake-1"

    async def complete(self, *, system: str, prompt: str) -> str:
        self.last_system = system
        self.last_prompt = prompt
        return self._answer


# --- build_context (pure) ---


def test_build_context_includes_facts() -> None:
    pid = uuid4()
    summary = TwinSummary(
        project_id=pid, zone_count=2, overall_progress=50.0, open_issue_count=1, open_by_severity={}
    )
    feed = [
        Insight(
            InsightCategory.quality,
            InsightSeverity.critical,
            "Open QC issue: Crack",
            "critical severity",
            "/x",
        )
    ]
    ctx = build_context(
        project_name="Tower",
        project_code="P1",
        currency="USD",
        summary=summary,
        feed=feed,
        cost_reports=[],
    )
    assert "Tower (P1)" in ctx
    assert "50%" in ctx
    assert "Open QC issue: Crack" in ctx


# --- AssistantService (real services over the DB + a fake LLM) ---


def _assistant(session: AsyncSession, llm: LlmPort) -> AssistantService:
    audit = SqlAlchemyAuditLogRepository(session)
    cost = CostControlService(
        cost_controls=SqlAlchemyCostControlRepository(session),
        boqs=SqlAlchemyBoqRepository(session),
        items=SqlAlchemyBoqItemRepository(session),
        projects=SqlAlchemyProjectRepository(session),
        audit=audit,
    )
    twin = TwinService(
        projects=SqlAlchemyProjectRepository(session),
        zones=SqlAlchemyZoneRepository(session),
        issues=SqlAlchemyIssueRepository(session),
        snapshots=SqlAlchemySnapshotRepository(session),
        baseline=SqlAlchemyBaselineRepository(session),
        audit=audit,
    )
    invoices = SupplierInvoiceService(
        invoices=SqlAlchemySupplierInvoiceRepository(session),
        cost_controls=SqlAlchemyCostControlRepository(session),
        audit=audit,
    )
    insights = InsightService(cost_control=cost, twin=twin, invoices=invoices)
    return AssistantService(
        llm=llm,
        insights=insights,
        twin=twin,
        cost_control=cost,
        projects=SqlAlchemyProjectRepository(session),
    )


async def _make_project(database: Database, org_id: UUID) -> UUID:
    async with database.sessionmaker() as session:
        project = ProjectModel(
            id=uuid4(),
            org_id=org_id,
            code="P1",
            name="Demo Tower",
            description=None,
            currency="USD",
        )
        session.add(project)
        await session.commit()
        return project.id


async def test_status_reflects_availability(database: Database) -> None:
    async with database.sessionmaker() as session:
        st = _assistant(session, _FakeLlm(available=True)).status()
    assert st.configured is True
    assert st.provider == "fake" and st.model == "fake-1"


async def test_ask_grounds_prompt_and_returns_answer(database: Database) -> None:
    org_id, actor = uuid4(), uuid4()
    project_id = await _make_project(database, org_id)
    async with database.sessionmaker() as session:
        await _assistant(session, _FakeLlm())._twin.create_issue(
            org_id=org_id,
            project_id=project_id,
            draft=IssueDraft(title="Crack", description="", severity=IssueSeverity.critical),
            actor_id=actor,
        )
        await session.commit()
    llm = _FakeLlm(answer="There is a critical crack.")
    async with database.sessionmaker() as session:
        answer = await _assistant(session, llm).ask(
            org_id=org_id, project_id=project_id, question="Any issues?"
        )
    assert answer == "There is a critical crack."
    # The grounding context + question were passed to the LLM.
    assert llm.last_prompt is not None
    assert "Demo Tower (P1)" in llm.last_prompt
    assert "Open QC issue: Crack" in llm.last_prompt
    assert "Question: Any issues?" in llm.last_prompt


async def test_ask_unconfigured_raises(database: Database) -> None:
    org_id = uuid4()
    project_id = await _make_project(database, org_id)
    async with database.sessionmaker() as session:
        with pytest.raises(AssistantUnavailable):
            await _assistant(session, _FakeLlm(available=False)).ask(
                org_id=org_id, project_id=project_id, question="hi"
            )


async def test_ask_unknown_project_raises(database: Database) -> None:
    async with database.sessionmaker() as session:
        with pytest.raises(ProjectNotFound):
            await _assistant(session, _FakeLlm()).ask(
                org_id=uuid4(), project_id=uuid4(), question="hi"
            )


# --- GeminiLlmAdapter (httpx MockTransport — no network) ---


async def test_gemini_adapter_builds_request_and_parses_answer() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["key"] = request.url.params.get("key")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": "Hi there"}]}}]}
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = GeminiLlmAdapter(api_key="secret-key", model="gemini-1.5-flash", client=client)
    try:
        answer = await adapter.complete(system="be terse", prompt="hello?")
    finally:
        await client.aclose()
    assert answer == "Hi there"
    assert captured["path"] == "/v1beta/models/gemini-1.5-flash:generateContent"
    assert captured["key"] == "secret-key"
    body = captured["body"]
    assert isinstance(body, dict)
    assert body["system_instruction"]["parts"][0]["text"] == "be terse"
    assert body["contents"][0]["parts"][0]["text"] == "hello?"


async def test_gemini_adapter_http_error_hides_key() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(500, text="boom"))
    )
    adapter = GeminiLlmAdapter(api_key="secret-key", model="m", client=client)
    try:
        with pytest.raises(AssistantUnavailable) as exc:
            await adapter.complete(system="s", prompt="p")
    finally:
        await client.aclose()
    assert "secret-key" not in str(exc.value)
    assert "500" in str(exc.value)


async def test_gemini_adapter_maps_status_to_actionable_message() -> None:
    cases = {
        429: "quota",  # rate limit / quota
        401: "BOQ_LLM_API_KEY",  # auth → point at the key
    }
    for status_code, needle in cases.items():
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda req, sc=status_code: httpx.Response(sc, text="x"))
        )
        adapter = GeminiLlmAdapter(api_key="secret-key", model="m", client=client)
        try:
            with pytest.raises(AssistantUnavailable) as exc:
                await adapter.complete(system="s", prompt="p")
        finally:
            await client.aclose()
        assert needle in str(exc.value)
        assert "secret-key" not in str(exc.value)


async def test_gemini_adapter_empty_candidates_raises() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"candidates": []}))
    )
    adapter = GeminiLlmAdapter(api_key="k", model="m", client=client)
    try:
        with pytest.raises(AssistantUnavailable):
            await adapter.complete(system="s", prompt="p")
    finally:
        await client.aclose()


# --- OpenAiLlmAdapter (httpx MockTransport — no network) ---


async def test_openai_adapter_builds_request_and_parses_answer() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "Hi there"}}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAiLlmAdapter(api_key="secret-key", model="gpt-4o-mini", client=client)
    try:
        answer = await adapter.complete(system="be terse", prompt="hello?")
    finally:
        await client.aclose()
    assert answer == "Hi there"
    assert adapter.provider == "openai"
    assert captured["path"] == "/v1/chat/completions"
    assert captured["auth"] == "Bearer secret-key"  # key in header, not URL
    body = captured["body"]
    assert isinstance(body, dict)
    assert body["model"] == "gpt-4o-mini"
    assert body["messages"] == [
        {"role": "system", "content": "be terse"},
        {"role": "user", "content": "hello?"},
    ]


async def test_openai_adapter_http_error_hides_key() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(500, text="boom"))
    )
    adapter = OpenAiLlmAdapter(api_key="secret-key", model="m", client=client)
    try:
        with pytest.raises(AssistantUnavailable) as exc:
            await adapter.complete(system="s", prompt="p")
    finally:
        await client.aclose()
    assert "secret-key" not in str(exc.value)
    assert "500" in str(exc.value)


async def test_openai_adapter_maps_status_to_actionable_message() -> None:
    cases = {
        429: "quota",  # rate limit / quota
        401: "BOQ_LLM_API_KEY",  # auth → point at the key
    }
    for status_code, needle in cases.items():
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda req, sc=status_code: httpx.Response(sc, text="x"))
        )
        adapter = OpenAiLlmAdapter(api_key="secret-key", model="m", client=client)
        try:
            with pytest.raises(AssistantUnavailable) as exc:
                await adapter.complete(system="s", prompt="p")
        finally:
            await client.aclose()
        assert needle in str(exc.value)
        assert "secret-key" not in str(exc.value)


async def test_openai_adapter_empty_choices_raises() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"choices": []}))
    )
    adapter = OpenAiLlmAdapter(api_key="k", model="m", client=client)
    try:
        with pytest.raises(AssistantUnavailable):
            await adapter.complete(system="s", prompt="p")
    finally:
        await client.aclose()


# --- get_llm_port provider selection (the wiring) ---


def test_get_llm_port_selects_adapter_by_provider() -> None:
    # explicit kwargs override any ambient env/.env values
    openai_port = get_llm_port(settings=Settings(llm_api_key="k", llm_provider="openai"))
    assert isinstance(openai_port, OpenAiLlmAdapter)
    assert openai_port.provider == "openai"

    gemini_port = get_llm_port(settings=Settings(llm_api_key="k", llm_provider="gemini"))
    assert isinstance(gemini_port, GeminiLlmAdapter)

    # no key ⇒ Null adapter regardless of provider (assistant "not configured")
    assert isinstance(
        get_llm_port(settings=Settings(llm_api_key=None, llm_provider="openai")), NullLlmAdapter
    )
    # unknown provider with a key ⇒ Null adapter (no matching real adapter)
    assert isinstance(
        get_llm_port(settings=Settings(llm_api_key="k", llm_provider="anthropic")), NullLlmAdapter
    )
