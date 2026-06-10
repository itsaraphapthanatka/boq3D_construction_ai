"""Aggregate router for API v1."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from boq import __version__
from boq.presentation.api.v1 import (
    assistant,
    auth,
    boq,
    classification,
    cost_control,
    dashboard,
    insights,
    inventory,
    models,
    procurement,
    projects,
    rate_cards,
    twin,
    users,
)

router = APIRouter()


class ApiInfo(BaseModel):
    name: str
    version: str
    docs: str


@router.get("", response_model=ApiInfo, summary="API v1 root")
async def api_root() -> ApiInfo:
    return ApiInfo(name="boq-backend", version=__version__, docs="/api/v1/docs")


router.include_router(auth.router)
router.include_router(users.router)
router.include_router(projects.router)
router.include_router(models.router)
router.include_router(classification.router)
router.include_router(boq.router)
router.include_router(rate_cards.router)
router.include_router(cost_control.router)
router.include_router(procurement.router)
router.include_router(inventory.router)
router.include_router(twin.router)
router.include_router(insights.router)
router.include_router(assistant.router)
router.include_router(dashboard.router)
