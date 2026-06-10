"""Insights bounded context — the AI agent workforce's deterministic 'attention feed'.

Milestone 7.1 (see [[ADR-022]]). Specialized agents analyze the existing M1–M6 data and emit
``Insight`` values; the feed is ranked by severity and computed on demand (no stored state). The
LLM RAG copilot (M7.2) layers on top of the same agents.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass


class InsightCategory(enum.StrEnum):
    cost = "cost"
    quality = "quality"
    procurement = "procurement"
    schedule = "schedule"


class InsightSeverity(enum.StrEnum):
    info = "info"
    warning = "warning"
    critical = "critical"


@dataclass(slots=True)
class Insight:
    """One thing competing for the user's attention, with a link to where to act on it."""

    category: InsightCategory
    severity: InsightSeverity
    title: str
    detail: str
    link: str


_SEVERITY_ORDER = {
    InsightSeverity.critical: 0,
    InsightSeverity.warning: 1,
    InsightSeverity.info: 2,
}


def rank(insights: list[Insight]) -> list[Insight]:
    """Most-urgent first (critical → warning → info); stable within a severity."""
    return sorted(insights, key=lambda i: _SEVERITY_ORDER[i.severity])
