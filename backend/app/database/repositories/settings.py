from typing import Any

from sqlalchemy.orm import Session

from app.database.models import Setting


class SettingsRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, key: str, default: Any = None) -> Any:
        setting = self._session.get(Setting, key)
        return setting.value if setting is not None else default

    def set(self, key: str, value: Any) -> None:
        self._session.merge(Setting(key=key, value=value))
