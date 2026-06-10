"""Application factory and ASGI entrypoint."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response

import boq.infrastructure.boq  # noqa: F401 — register tables on Base.metadata
import boq.infrastructure.identity.models  # noqa: F401
import boq.infrastructure.models  # noqa: F401
import boq.infrastructure.pricing  # noqa: F401
import boq.infrastructure.projects  # noqa: F401
import boq.infrastructure.takeoff  # noqa: F401
from boq import __version__
from boq.core.config import get_settings
from boq.core.errors import register_exception_handlers
from boq.core.logging import configure_logging
from boq.core.observability import ObservabilityMiddleware, metrics_response
from boq.infrastructure.classification import seed_classification
from boq.infrastructure.db.base import Base
from boq.infrastructure.db.session import Database
from boq.infrastructure.health import HealthRegistry
from boq.infrastructure.identity.bootstrap import bootstrap_admin
from boq.infrastructure.storage import LocalFileStorage
from boq.presentation.api import health
from boq.presentation.api.v1 import router as v1_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    db: Database = app.state.db
    # Dev/test convenience: create schema for SQLite. Production uses Alembic migrations.
    if settings.database_url.startswith("sqlite"):
        async with db.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    await bootstrap_admin(db, settings)
    await seed_classification(db)
    if settings.redis_url:
        from arq import create_pool
        from arq.connections import RedisSettings

        app.state.arq_pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    yield
    pool = getattr(app.state, "arq_pool", None)
    if pool is not None:
        await pool.close()
    await db.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(level=settings.log_level, json_logs=settings.log_json)

    app = FastAPI(
        title="AI-Native Construction Platform — BOQ API",
        version=__version__,
        docs_url=f"{settings.api_v1_prefix}/docs",
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        lifespan=lifespan,
    )

    app.state.db = Database(settings.database_url, echo=settings.db_echo)
    app.state.storage = LocalFileStorage(settings.storage_local_path)
    app.state.health = HealthRegistry()
    app.state.health.register("database", app.state.db.ping)

    app.add_middleware(ObservabilityMiddleware)
    register_exception_handlers(app)

    if settings.cors_origins:
        from fastapi.middleware.cors import CORSMiddleware

        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.include_router(health.router)
    app.include_router(v1_router.router, prefix=settings.api_v1_prefix)

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        return metrics_response()

    return app


app = create_app()
