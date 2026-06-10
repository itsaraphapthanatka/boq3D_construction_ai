"""Health probes (root-mounted, unversioned — for infrastructure)."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

from boq import __version__

router = APIRouter(tags=["health"])


class LivenessResponse(BaseModel):
    status: str
    version: str


class ReadinessResponse(BaseModel):
    status: str
    checks: dict[str, bool]


@router.get("/health", response_model=LivenessResponse, summary="Liveness probe")
async def health() -> LivenessResponse:
    return LivenessResponse(status="ok", version=__version__)


@router.get("/health/ready", response_model=ReadinessResponse, summary="Readiness probe")
async def health_ready(request: Request, response: Response) -> ReadinessResponse:
    checks = await request.app.state.health.run()
    ready = all(checks.values()) if checks else True
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(status="ready" if ready else "not_ready", checks=checks)
