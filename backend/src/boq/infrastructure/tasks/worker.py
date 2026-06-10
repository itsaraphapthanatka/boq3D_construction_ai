"""Arq worker entrypoint. Run with: ``arq boq.infrastructure.tasks.worker.WorkerSettings``.

Only the worker process imports this module, so building RedisSettings at class-definition
time is safe (the worker container always has BOQ_REDIS_URL).
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

import structlog
from arq.connections import RedisSettings

from boq.application.takeoff import ParseModelService
from boq.core.config import get_settings
from boq.core.logging import configure_logging
from boq.infrastructure.db.session import Database
from boq.infrastructure.ifc import IfcOpenShellParser
from boq.infrastructure.models import SqlAlchemyModelVersionRepository
from boq.infrastructure.storage import LocalFileStorage
from boq.infrastructure.takeoff import SqlAlchemyElementRepository

_log = structlog.get_logger("worker")


async def parse_model(ctx: dict[str, Any], model_version_id: str) -> None:
    mvid = UUID(model_version_id)
    db: Database = ctx["db"]
    storage = ctx["storage"]
    parser = ctx["parser"]

    async with db.sessionmaker() as session:
        models = SqlAlchemyModelVersionRepository(session)
        model_version = await models.get_by_id(mvid)
        if model_version is None:
            _log.warning("parse_model_missing", model_version_id=model_version_id)
            return
        await models.mark_parsing(mvid)
        await session.commit()
        try:
            service = ParseModelService(
                elements=SqlAlchemyElementRepository(session), storage=storage, parser=parser
            )
            result = await service.parse(model_version)
            await models.mark_ready(
                mvid, ifc_schema=result.ifc_schema, element_count=result.element_count
            )
            await session.commit()
            _log.info(
                "parse_model_done", model_version_id=model_version_id, elements=result.element_count
            )
        except Exception:
            await session.rollback()
            async with db.sessionmaker() as failure_session:
                import traceback

                await SqlAlchemyModelVersionRepository(failure_session).mark_failed(
                    mvid, error=traceback.format_exc()
                )
                await failure_session.commit()
            _log.exception("parse_model_failed", model_version_id=model_version_id)
            raise


async def _on_startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    configure_logging(level=settings.log_level, json_logs=settings.log_json)
    ctx["db"] = Database(settings.database_url, echo=settings.db_echo)
    ctx["storage"] = LocalFileStorage(settings.storage_local_path)
    ctx["parser"] = IfcOpenShellParser()


async def _on_shutdown(ctx: dict[str, Any]) -> None:
    db = ctx.get("db")
    if db is not None:
        await db.dispose()


class WorkerSettings:
    functions = [parse_model]
    on_startup = _on_startup
    on_shutdown = _on_shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url or "redis://localhost:6379/0")
