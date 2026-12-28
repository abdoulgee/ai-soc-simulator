from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

SeverityName = Literal["low", "medium", "high", "critical"]


class AlertRule(BaseModel):
    id: str | None
    level: int | None
    description: str | None
    groups: list[str]
    mitre_ids: list[str]
    mitre_tactics: list[str]
    mitre_techniques: list[str]


class AlertAgent(BaseModel):
    id: str | None
    name: str | None
    ip: str | None


class Alert(BaseModel):
    # Who detected it: the user's Wazuh, or this application. Synthetic records are not alerts.
    origin: Literal["wazuh", "local"] = "wazuh"
    index: str
    document_id: str
    alert_id: str | None
    timestamp: datetime | None
    severity: SeverityName | None
    rule: AlertRule
    agent: AlertAgent
    manager: str | None
    decoder: str | None
    location: str | None
    source_ip: str | None


class AlertDetail(Alert):
    full_log: str | None
    raw: dict[str, Any]


class SeverityCounts(BaseModel):
    low: int
    medium: int
    high: int
    critical: int


class AlertPage(BaseModel):
    items: list[Alert]
    offset: int
    limit: int
    total: int
    total_is_exact: bool
    severity_counts: SeverityCounts
