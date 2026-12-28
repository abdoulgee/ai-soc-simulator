from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models import Exercise, ExerciseAlert, SimulationAction


class ExerciseRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, exercise_id: str) -> Exercise | None:
        return self._session.get(Exercise, exercise_id)

    def add(self, exercise: Exercise) -> None:
        self._session.add(exercise)

    def recent(self, limit: int) -> Sequence[Exercise]:
        return self._session.scalars(
            select(Exercise).order_by(Exercise.created_at.desc()).limit(limit)
        ).all()

    def with_status(self, statuses: Sequence[str]) -> Sequence[Exercise]:
        return self._session.scalars(select(Exercise).where(Exercise.status.in_(statuses))).all()

    def action(self, action_id: int) -> SimulationAction | None:
        return self._session.get(SimulationAction, action_id)

    def next_wazuh_start(self, after: datetime) -> datetime | None:
        return self._session.scalar(
            select(func.min(Exercise.started_at)).where(
                Exercise.started_at > after, Exercise.agent_id.is_not(None)
            )
        )

    def alerts(self, exercise_id: str) -> Sequence[ExerciseAlert]:
        return self._session.scalars(
            select(ExerciseAlert)
            .where(ExerciseAlert.exercise_id == exercise_id)
            .order_by(ExerciseAlert.alert_time, ExerciseAlert.id)
        ).all()

    def add_alert(self, alert: ExerciseAlert) -> None:
        self._session.add(alert)
