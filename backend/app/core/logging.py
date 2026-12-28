"""Structured (JSON lines) logging with redaction of sensitive fields."""

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

REDACTED = "[redacted]"
_SENSITIVE_MARKERS = (
    "password", "passwd", "secret", "token", "api_key", "apikey",
    "authorization", "cookie", "credential", "private_key",
)  # fmt: skip
_STANDARD_ATTRIBUTES = frozenset(vars(logging.makeLogRecord({}))) | {
    "message", "asctime", "taskName", "color_message",
}  # fmt: skip


def redact(value: Any) -> Any:
    """Replace values stored under sensitive-looking keys, at any depth."""
    if isinstance(value, dict):
        return {
            key: REDACTED if _is_sensitive(str(key)) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple):
        return [redact(item) for item in value]
    return value


def _is_sensitive(key: str) -> bool:
    normalised = key.lower().replace("-", "_")
    return any(marker in normalised for marker in _SENSITIVE_MARKERS)


class JsonFormatter(logging.Formatter):
    """Fields passed through ``extra`` are redacted by key; message text is not inspected.

    Never interpolate credentials into a log message.
    """

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra = {k: v for k, v in vars(record).items() if k not in _STANDARD_ATTRIBUTES}
        entry.update(redact(extra))
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # These log every request at INFO or DEBUG, which could include prompts.
    for name in ("httpx", "httpx2", "anthropic"):
        logging.getLogger(name).setLevel(logging.WARNING)
    # Alembic logs at INFO each time the schema revision is read, which every health check does.
    logging.getLogger("alembic.runtime.migration").setLevel(logging.WARNING)
