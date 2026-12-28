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
from app.core.instance import single_instance
from app.core.logging import configure_logging
from app.core.secrets import create_secret_store
from app.core.security import (
    OriginGuardMiddleware,
    RequestContextMiddleware,
    RequestSizeLimitMiddleware,
)
from app.database.database import Database, make_private
from app.database.migrations import upgrade_to_head
from app.database.models import utc_now
from app.database.repositories.audit import AuditRepository
from app.engine.action_catalog import ActionCatalogue
from app.engine.actions import create_catalogue
from app.engine.exercise_store import ExerciseStore
from app.engine.local_telemetry import FILE_RULE_IDS, SSH_RULE_IDS, FileMonitor, Monitor
from app.engine.orchestrator import ExerciseOrchestrator
from app.engine.scenario_registry import ScenarioRegistry
from app.engine.ssh_monitor import SshMonitor
from app.services.ai import AiService
from app.services.correlation import CorrelationService
from app.services.evaluations import EvaluationService
from app.services.exercises import ExerciseService
from app.services.investigations import InvestigationService
from app.services.reports import ReportService
from app.services.system import SystemService
from app.services.wazuh import WazuhService

logger = logging.getLogger(__name__)


def _audit(database: Database, event: str) -> None:
    with database.session() as session:
        AuditRepository(session).record(event, version=__version__)


def create_monitors(settings: Settings, rules: frozenset[str]) -> list[Monitor]:
    """Only what the scenario needs is watched."""
    monitors: list[Monitor] = []
    if rules & FILE_RULE_IDS:
        monitors.append(FileMonitor(settings.training_dir))
    if rules & SSH_RULE_IDS:
        monitors.append(SshMonitor())
    return monitors


def create_app(
    settings: Settings | None = None, catalogue: ActionCatalogue | None = None
) -> FastAPI:
    """``catalogue`` lets tests replace the actions that touch the computer."""
    settings = settings or Settings()
    actions = catalogue or create_catalogue(settings)
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        settings.ensure_data_dir()
        with single_instance(settings.data_dir):
            async with services(app):
                yield

    @asynccontextmanager
    async def services(app: FastAPI) -> AsyncIterator[None]:
        await run_in_threadpool(make_private, settings.database_path)
        await run_in_threadpool(upgrade_to_head, settings.database_path)
        database = Database(settings.database_path)
        secrets = create_secret_store(settings)
        wazuh_service = WazuhService(database, secrets)
        scenarios = ScenarioRegistry(actions)
        app.state.scenario_registry = scenarios
        evaluations = EvaluationService(database)
        app.state.evaluation_service = evaluations
        ai_service = AiService(database, secrets, evaluations, actions)
        app.state.ai_service = ai_service
        store = ExerciseStore(database)
        orchestrator = ExerciseOrchestrator(
            store, actions, lambda rules: create_monitors(settings, rules)
        )
        app.state.exercise_service = ExerciseService(
            store, orchestrator, scenarios, wazuh_service, ai_service
        )
        app.state.correlation_service = CorrelationService(store, actions, wazuh_service)
        app.state.investigation_service = InvestigationService(database)
        app.state.report_service = ReportService(database, evaluations, actions)
        app.state.wazuh_service = wazuh_service
        app.state.system_service = SystemService(
            settings, database, wazuh_service, ai_service, utc_now()
        )
        await run_in_threadpool(_audit, database, "application.started")
        await orchestrator.recover()
        logger.info("Application started", extra={"data_dir": str(settings.data_dir)})
        try:
            yield
        finally:
            await orchestrator.shutdown()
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
