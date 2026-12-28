from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.wazuh import ConnectionCheck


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


class AiProviderStatus(BaseModel):
    state: Literal["not_configured", "not_checked", "check_passed", "check_failed", "disabled"]
    checked_at: datetime | None = None
    last_success_at: datetime | None = None
    error_code: str | None = None
    message: str | None = None
    version: str | None = None


class Integrations(BaseModel):
    wazuh_manager: ConnectionCheck
    wazuh_indexer: ConnectionCheck
    ai_provider: AiProviderStatus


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
    # True once both Wazuh connections have worked with their current details.
    completed: bool
