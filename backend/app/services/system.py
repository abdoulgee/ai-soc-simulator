"""Application health, runtime information and setup state."""

import logging
import platform
import sqlite3
from datetime import datetime

from sqlalchemy.exc import SQLAlchemyError

from app import APP_NAME, __version__
from app.core.config import Settings
from app.database.database import Database
from app.database.migrations import current_revision, head_revision
from app.database.models import utc_now
from app.database.repositories.settings import SettingsRepository
from app.schemas.system import (
    DatabaseHealth,
    HealthResponse,
    Integrations,
    IntegrationStatus,
    SetupStatusResponse,
    SystemInfoResponse,
)

logger = logging.getLogger(__name__)

SETUP_COMPLETED_KEY = "setup.completed"


class SystemService:
    def __init__(self, settings: Settings, database: Database, started_at: datetime) -> None:
        self._settings = settings
        self._database = database
        self._started_at = started_at
        self._expected_revision = head_revision()

    def health(self) -> HealthResponse:
        database = self._database_health()
        return HealthResponse(
            status="ok" if database.status == "ok" else "degraded",
            version=__version__,
            checked_at=utc_now(),
            database=database,
        )

    def _database_health(self) -> DatabaseHealth:
        revision: str | None = None
        try:
            with self._database.engine.connect() as connection:
                revision = current_revision(connection)
        except SQLAlchemyError:
            logger.exception("Database health check failed")
            message = "The database cannot be read. See the backend log."
        else:
            if revision == self._expected_revision:
                return DatabaseHealth(
                    status="ok",
                    message="Reachable, schema up to date.",
                    schema_revision=revision,
                    expected_revision=self._expected_revision,
                )
            message = "The database schema does not match this application version."
        return DatabaseHealth(
            status="error",
            message=message,
            schema_revision=revision,
            expected_revision=self._expected_revision,
        )

    def info(self) -> SystemInfoResponse:
        # No integration can be configured before Phase 2 (Wazuh) and Phase 8 (AI).
        not_configured = IntegrationStatus(status="not_configured")
        return SystemInfoResponse(
            name=APP_NAME,
            version=__version__,
            started_at=self._started_at,
            python_version=platform.python_version(),
            platform=platform.platform(),
            sqlite_version=sqlite3.sqlite_version,
            listen_address=f"{self._settings.host}:{self._settings.port}",
            data_dir=str(self._settings.data_dir),
            database_path=str(self._settings.database_path),
            integrations=Integrations(
                wazuh_manager=not_configured,
                wazuh_indexer=not_configured,
                ai_provider=not_configured,
            ),
        )

    def setup_status(self) -> SetupStatusResponse:
        with self._database.session() as session:
            completed = SettingsRepository(session).get(SETUP_COMPLETED_KEY, False)
        return SetupStatusResponse(completed=completed is True)
