"""Convert indexed Wazuh documents into the application's alert model.

Fields that Wazuh did not send stay empty. Nothing is guessed, and the original document is kept
unchanged for the detail view.
"""

import logging
from datetime import UTC, datetime
from typing import Any

from app.integrations.wazuh.indexer_client import SEVERITY_LEVELS, Severity
from app.schemas.alerts import Alert, AlertAgent, AlertDetail, AlertRule

logger = logging.getLogger(__name__)


def normalise(hit: dict[str, Any]) -> Alert | None:
    """Return None when the document has no identity, because it could not be referenced."""
    source = _dict(hit.get("_source"))
    index, document_id = _text(hit.get("_index")), _text(hit.get("_id"))
    if index is None or document_id is None:
        logger.warning("Skipped an indexed document without an index or ID")
        return None

    rule, agent = _dict(source.get("rule")), _dict(source.get("agent"))
    mitre = _dict(rule.get("mitre"))
    level = _level(rule.get("level"))
    return Alert(
        index=index,
        document_id=document_id,
        alert_id=_text(source.get("id")),
        timestamp=_time(source.get("timestamp")) or _time(source.get("@timestamp")),
        severity=severity_for(level),
        rule=AlertRule(
            id=_text(rule.get("id")),
            level=level,
            description=_text(rule.get("description")),
            groups=_texts(rule.get("groups")),
            mitre_ids=_texts(mitre.get("id")),
            mitre_tactics=_texts(mitre.get("tactic")),
            mitre_techniques=_texts(mitre.get("technique")),
        ),
        agent=AlertAgent(
            id=_text(agent.get("id")), name=_text(agent.get("name")), ip=_text(agent.get("ip"))
        ),
        manager=_text(_dict(source.get("manager")).get("name")),
        decoder=_text(_dict(source.get("decoder")).get("name")),
        location=_text(source.get("location")),
        source_ip=_text(_dict(source.get("data")).get("srcip")),
    )


def normalise_detail(hit: dict[str, Any]) -> AlertDetail | None:
    alert = normalise(hit)
    if alert is None:
        return None
    source = _dict(hit.get("_source"))
    return AlertDetail(**dict(alert), full_log=_text(source.get("full_log")), raw=source)


def severity_for(level: int | None) -> Severity | None:
    for name, (low, high) in SEVERITY_LEVELS.items():
        if level is not None and low <= level <= high:
            return name
    return None


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _text(value: Any) -> str | None:
    if isinstance(value, bool) or not isinstance(value, str | int | float):
        return None
    return str(value) or None


def _texts(value: Any) -> list[str]:
    items = value if isinstance(value, list) else [value]
    return [text for item in items if (text := _text(item)) is not None]


def _level(value: Any) -> int | None:
    try:
        return int(value) if not isinstance(value, bool) else None
    except (TypeError, ValueError):
        return None


def _time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)
