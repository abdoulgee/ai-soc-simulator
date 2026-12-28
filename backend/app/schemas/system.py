from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class DatabaseHealth(BaseModel):
    status: Literal["ok", "error"]
    message: str
    schema_revision: str | None
    expected_revision: str | None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    checked_at: datetime
    database: DatabaseHealth


class IntegrationStatus(BaseModel):
    # Phase 2 adds the states that need a real connection test.
    status: Literal["not_configured"]


class Integrations(BaseModel):
    wazuh_manager: IntegrationStatus
    wazuh_indexer: IntegrationStatus
    ai_provider: IntegrationStatus


class SystemInfoResponse(BaseModel):
    name: str
    version: str
    started_at: datetime
    python_version: str
    platform: str
    sqlite_version: str
    listen_address: str
    data_dir: str
    database_path: str
    integrations: Integrations


class SetupStatusResponse(BaseModel):
    completed: bool
