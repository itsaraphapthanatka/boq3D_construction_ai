"""AI assistant (M7.2): a project copilot grounded in live project data, behind a provider-agnostic
``LlmPort``. Context-assembly RAG — the grounding context is built from the existing services (no
vector store yet; Qdrant/embeddings vault-RAG is a later increment). Degrades gracefully when no LLM
provider key is configured. See [[ADR-022]]."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from boq.application.cost_control import CostControlService
from boq.application.insights import InsightService
from boq.application.projects import ProjectRepository
from boq.application.twin import TwinService
from boq.domain.cost_control import CostReport
from boq.domain.insights import Insight
from boq.domain.projects import ProjectNotFound
from boq.domain.twin import TwinSummary

_SYSTEM_PROMPT = (
    "You are the assistant for an AI-native construction management platform. "
    "Answer the user's question using ONLY the project context provided below. "
    "Be concise and specific, and cite figures from the context. "
    "If the context does not contain the answer, say you don't have that information; "
    "do not guess."
)


class AssistantUnavailable(Exception):
    """The assistant cannot answer because no LLM provider is configured (no API key) or the
    provider call failed."""


class LlmPort(ABC):
    """A provider-agnostic completion port. Adapters live in infrastructure (e.g. Gemini)."""

    @property
    @abstractmethod
    def available(self) -> bool: ...

    @property
    @abstractmethod
    def provider(self) -> str: ...

    @property
    @abstractmethod
    def model(self) -> str: ...

    @abstractmethod
    async def complete(self, *, system: str, prompt: str) -> str: ...


@dataclass(slots=True)
class AssistantStatus:
    configured: bool
    provider: str
    model: str


def build_context(
    *,
    project_name: str,
    project_code: str,
    currency: str,
    summary: TwinSummary,
    feed: list[Insight],
    cost_reports: list[tuple[str, CostReport]],
) -> str:
    """Assemble a compact, factual grounding context from the project's live data."""
    lines = [
        f"Project: {project_name} ({project_code}); currency {currency}.",
        (
            f"Overall progress: {summary.overall_progress:.0f}% across {summary.zone_count} zones; "
            f"{summary.open_issue_count} open QC issues."
        ),
    ]
    if cost_reports:
        lines.append("Cost controls:")
        for name, report in cost_reports:
            lines.append(
                f"  - {name}: revised budget {report.revised_budget_total:,.0f}, "
                f"forecast {report.forecast_total:,.0f}, "
                f"variance {report.variance_total:,.0f} {currency}."
            )
    if feed:
        lines.append("Attention items (most urgent first):")
        for insight in feed[:15]:
            lines.append(f"  - [{insight.severity.value}] {insight.title} — {insight.detail}")
    else:
        lines.append("No attention items are currently flagged.")
    return "\n".join(lines)


class AssistantService:
    def __init__(
        self,
        *,
        llm: LlmPort,
        insights: InsightService,
        twin: TwinService,
        cost_control: CostControlService,
        projects: ProjectRepository,
    ) -> None:
        self._llm = llm
        self._insights = insights
        self._twin = twin
        self._cost_control = cost_control
        self._projects = projects

    def status(self) -> AssistantStatus:
        return AssistantStatus(
            configured=self._llm.available,
            provider=self._llm.provider,
            model=self._llm.model,
        )

    async def ask(self, *, org_id: UUID, project_id: UUID, question: str) -> str:
        project = await self._projects.get(org_id=org_id, project_id=project_id)
        if project is None:
            raise ProjectNotFound
        if not self._llm.available:
            raise AssistantUnavailable("No LLM provider is configured (set BOQ_LLM_API_KEY).")

        summary = await self._twin.summary(org_id=org_id, project_id=project_id)
        feed = await self._insights.attention_feed(org_id=org_id, project_id=project_id)
        cost_controls = await self._cost_control.list_for_project(
            org_id=org_id, project_id=project_id
        )
        cost_reports = [
            (cc.name, await self._cost_control.report(org_id=org_id, cost_control_id=cc.id))
            for cc in cost_controls
        ]
        context = build_context(
            project_name=project.name,
            project_code=project.code,
            currency=project.currency,
            summary=summary,
            feed=feed,
            cost_reports=cost_reports,
        )
        prompt = f"Project context:\n{context}\n\nQuestion: {question}"
        return await self._llm.complete(system=_SYSTEM_PROMPT, prompt=prompt)
