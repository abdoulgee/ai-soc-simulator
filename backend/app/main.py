"""Application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import APP_NAME, __version__
from app.api.router import API_PREFIX, api_router
from app.core.config import Settings
from app.core.exceptions import register_exception_handlers
from app.core.frontend import FrontendFiles
from app.core.logging import configure_logging
from app.core.secrets import create_secret_store
from app.core.security import (
    OriginGuardMiddleware,
    RequestContextMiddleware,
    RequestSizeLimitMiddleware,
)
from app.database.database import Database
from app.database.migrations import upgrade_to_head
from app.database.models import utc_now
from app.database.repositories.audit import AuditRepository
from app.engine.scenario_registry import ScenarioRegistry
from app.services.system import SystemService
from app.services.wazuh import WazuhService

logger = logging.getLogger(__name__)


def _audit(database: Database, event: str) -> None:
    with database.session() as session:
        AuditRepository(session).record(event, version=__version__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        settings.ensure_data_dir()
        await run_in_threadpool(upgrade_to_head, settings.database_path)
        database = Database(settings.database_path)
        wazuh_service = WazuhService(database, create_secret_store(settings))
        app.state.scenario_registry = ScenarioRegistry()
        app.state.wazuh_service = wazuh_service
        app.state.system_service = SystemService(settings, database, wazuh_service, utc_now())
        await run_in_threadpool(_audit, database, "application.started")
        logger.info("Application started", extra={"data_dir": str(settings.data_dir)})
        try:
            yield
        finally:
            try:
                await run_in_threadpool(_audit, database, "application.stopped")
            except SQLAlchemyError:
                # An unwritable database must not prevent the rest of the shutdown.
                logger.exception("Could not record the application stop")
            database.dispose()
            logger.info("Application stopped")

    app = FastAPI(
        title=APP_NAME,
        version=__version__,
        lifespan=lifespan,
        openapi_url=f"{API_PREFIX}/openapi.json",
        # The bundled API browsers load scripts from a CDN, which a local-first app must not do.
        docs_url=None,
        redoc_url=None,
    )

    # The last middleware added runs first.
    app.add_middleware(RequestSizeLimitMiddleware)
    app.add_middleware(OriginGuardMiddleware, trusted_origins=settings.trusted_origins)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    # Blocks DNS rebinding: a hostile site resolving to 127.0.0.1 still sends its own Host.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(api_router)

    if (settings.frontend_dist / "index.html").is_file():
        app.mount("/", FrontendFiles(directory=settings.frontend_dist, html=True), name="frontend")
    else:
        logger.warning("Frontend build not found; serving the API only")

    return app
