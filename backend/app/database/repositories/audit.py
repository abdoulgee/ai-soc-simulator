from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import redact
from app.database.models import AuditLog


class AuditRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def record(self, event: str, **details: Any) -> None:
        self._session.add(AuditLog(event=event, details=redact(details)))
