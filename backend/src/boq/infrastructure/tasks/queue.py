"""TaskQueuePort adapters. Imported by the API; never pulls in the worker/Redis at import."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import structlog

_log = structlog.get_logger("queue")

PARSE_TASK = "parse_model"


class NullTaskQueue:
    """Used when no Redis is configured (local dev/tests): logs instead of enqueuing."""

    async def enqueue_parse(self, model_version_id: UUID) -> None:
        _log.warning(
            "parse_not_enqueued",
            reason="no Redis configured (BOQ_REDIS_URL unset)",
            model_version_id=str(model_version_id),
        )


class ArqTaskQueue:
    """TaskQueuePort backed by an Arq Redis pool."""

    def __init__(self, pool: Any) -> None:
        self._pool = pool

    async def enqueue_parse(self, model_version_id: UUID) -> None:
        await self._pool.enqueue_job(PARSE_TASK, str(model_version_id))
