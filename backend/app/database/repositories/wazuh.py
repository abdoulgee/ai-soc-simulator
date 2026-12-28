from sqlalchemy.orm import Session

from app.database.models import WazuhConnection


class WazuhConnectionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, kind: str) -> WazuhConnection | None:
        return self._session.get(WazuhConnection, kind)

    def add(self, connection: WazuhConnection) -> None:
        self._session.add(connection)

    def delete(self, connection: WazuhConnection) -> None:
        self._session.delete(connection)
