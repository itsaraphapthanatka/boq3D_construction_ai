"""AI agent workforce endpoints: the project attention feed (Milestone 7.1)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from boq.application.insights import InsightService
from boq.domain.insights import Insight
from boq.domain.projects import ProjectNotFound
from boq.presentation.api.v1.schemas import InsightResponse
from boq.presentation.dependencies import CurrentUser, get_current_user, get_insight_service

router = APIRouter(tags=["insights"])

_NOT_FOUND = status.HTTP_404_NOT_FOUND


def _insight_response(i: Insight) -> InsightResponse:
    return InsightResponse(
        category=i.category, severity=i.severity, title=i.title, detail=i.detail, link=i.link
    )


@router.get(
    "/projects/{project_id}/insights",
    response_model=list[InsightResponse],
    summary="Cross-domain attention feed: ranked cost / quality / procurement / schedule insights",
)
async def attention_feed(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: InsightService = Depends(get_insight_service),
) -> list[InsightResponse]:
    try:
        insights = await service.attention_feed(org_id=user.org_id, project_id=project_id)
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    return [_insight_response(i) for i in insights]
