"""HTTP observability: request-id propagation, access logging, Prometheus metrics."""

from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable

import structlog
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

REQUEST_ID_HEADER = "X-Request-ID"

http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ("method", "path", "status"),
)
http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ("method", "path"),
)

_log = structlog.get_logger("http")


def _route_path(request: Request) -> str:
    """Templated route path (low metric cardinality), falling back to the raw path."""
    route = request.scope.get("route")
    return getattr(route, "path", request.url.path)


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """Bind a request id, emit an access log, and record request metrics."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        structlog.contextvars.clear_contextvars()
        request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid.uuid4())
        structlog.contextvars.bind_contextvars(request_id=request_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration = time.perf_counter() - start
            path = _route_path(request)
            http_request_duration_seconds.labels(request.method, path).observe(duration)
            http_requests_total.labels(request.method, path, "500").inc()
            _log.exception("request_failed", method=request.method, path=path)
            raise

        duration = time.perf_counter() - start
        path = _route_path(request)
        http_request_duration_seconds.labels(request.method, path).observe(duration)
        http_requests_total.labels(request.method, path, str(response.status_code)).inc()
        response.headers[REQUEST_ID_HEADER] = request_id
        _log.info(
            "request",
            method=request.method,
            path=path,
            status=response.status_code,
            duration_ms=round(duration * 1000, 2),
        )
        return response


def metrics_response() -> Response:
    """Render the Prometheus exposition format."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
