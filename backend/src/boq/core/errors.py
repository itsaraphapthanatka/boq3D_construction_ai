"""RFC 7807 (problem+json) error handling."""

from __future__ import annotations

from typing import Any, cast

import structlog
from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse

PROBLEM_CONTENT_TYPE = "application/problem+json"

_log = structlog.get_logger("error")


def problem(
    *, status: int, title: str, instance: str, detail: str | None = None, **extra: Any
) -> JSONResponse:
    """Build an RFC 7807 problem response."""
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": title,
        "status": status,
        "instance": instance,
    }
    if detail is not None:
        body["detail"] = detail
    body.update(extra)
    return JSONResponse(body, status_code=status, media_type=PROBLEM_CONTENT_TYPE)


# Handlers are typed (Request, Exception) to match Starlette's ExceptionHandler signature;
# the concrete type is guaranteed by the registration class and narrowed via cast.
async def _http_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    http_exc = cast(StarletteHTTPException, exc)
    detail = http_exc.detail if isinstance(http_exc.detail, str) else None
    return problem(
        status=http_exc.status_code,
        title="HTTP error",
        instance=request.url.path,
        detail=detail,
    )


async def _validation_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    validation_exc = cast(RequestValidationError, exc)
    return problem(
        status=422,
        title="Validation error",
        instance=request.url.path,
        detail="Request validation failed.",
        errors=jsonable_encoder(validation_exc.errors()),
    )


async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    _log.exception("unhandled_exception", path=request.url.path)
    return problem(
        status=500,
        title="Internal server error",
        instance=request.url.path,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach problem+json handlers to the application."""
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(RequestValidationError, _validation_exception_handler)
    app.add_exception_handler(Exception, _unhandled_exception_handler)
