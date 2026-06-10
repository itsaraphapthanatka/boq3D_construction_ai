"""AI assistant endpoints: project copilot status + grounded Q&A (Milestone 7.2)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from boq.application.assistant import AssistantService, AssistantUnavailable
from boq.domain.projects import ProjectNotFound
from boq.presentation.api.v1.schemas import (
    AssistantAnswerResponse,
    AssistantAskRequest,
    AssistantStatusResponse,
)
from boq.presentation.dependencies import CurrentUser, get_assistant_service, get_current_user

router = APIRouter(tags=["assistant"])

_NOT_FOUND = status.HTTP_404_NOT_FOUND
_UNAVAILABLE = status.HTTP_503_SERVICE_UNAVAILABLE


@router.get(
    "/projects/{project_id}/assistant/status",
    response_model=AssistantStatusResponse,
    summary="Whether the LLM assistant is configured (provider + model)",
)
async def assistant_status(
    project_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    service: AssistantService = Depends(get_assistant_service),
) -> AssistantStatusResponse:
    s = service.status()
    return AssistantStatusResponse(configured=s.configured, provider=s.provider, model=s.model)


@router.post(
    "/projects/{project_id}/assistant/ask",
    response_model=AssistantAnswerResponse,
    summary="Ask the project assistant a question grounded in the project's live data",
)
async def assistant_ask(
    project_id: UUID,
    body: AssistantAskRequest,
    user: CurrentUser = Depends(get_current_user),
    service: AssistantService = Depends(get_assistant_service),
) -> AssistantAnswerResponse:
    try:
        answer = await service.ask(
            org_id=user.org_id, project_id=project_id, question=body.question
        )
    except ProjectNotFound as exc:
        raise HTTPException(status_code=_NOT_FOUND, detail="Project not found") from exc
    except AssistantUnavailable as exc:
        raise HTTPException(status_code=_UNAVAILABLE, detail=str(exc)) from exc
    return AssistantAnswerResponse(answer=answer)
