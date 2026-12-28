from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import RowMapping, func, select
from sqlalchemy.orm import Session, load_only, selectinload

from app.database.models import Evaluation, Exercise, ExerciseAlert, Investigation, SimulationAction


class ExerciseRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, exercise_id: str) -> Exercise | None:
        return self._session.get(Exercise, exercise_id)

    def add(self, exercise: Exercise) -> None:
        self._session.add(exercise)

    def summaries(self) -> Sequence[Exercise]:
        """Every exercise, newest first, with only the columns that a list needs."""
        return self._session.scalars(
            select(Exercise)
            .order_by(Exercise.created_at.desc())
            .options(
                load_only(
                    Exercise.scenario_id,
                    Exercise.scenario_name,
                    Exercise.status,
                    Exercise.created_at,
                    Exercise.started_at,
                    Exercise.ended_at,
                    Exercise.end_message,
                ),
                selectinload(Exercise.investigation).load_only(Investigation.submitted_at),
                selectinload(Exercise.evaluation).load_only(Evaluation.score),
            )
        ).all()

    def unscored(self) -> Sequence[str]:
        """Submitted exercises without a stored result."""
        return self._session.scalars(
            select(Investigation.exercise_id)
            .outerjoin(Evaluation, Evaluation.exercise_id == Investigation.exercise_id)
            .where(Investigation.submitted_at.is_not(None), Evaluation.exercise_id.is_(None))
        ).all()

    def report_rows(self) -> Sequence[RowMapping]:
        """One row for each scored investigation, newest first."""
        scenario = Exercise.scenario
        return (
            self._session.execute(
                select(
                    Exercise.id.label("exercise_id"),
                    Exercise.scenario_id,
                    Exercise.scenario_name,
                    Exercise.scenario_version,
                    scenario["category"].as_string().label("category"),
                    scenario["difficulty"].as_string().label("difficulty"),
                    scenario["telemetry_mode"].as_string().label("telemetry_mode"),
                    Exercise.telemetry_source,
                    Exercise.started_at,
                    Investigation.submitted_at,
                    Evaluation.score,
                    Evaluation.rules_version,
                    Evaluation.result,
                )
                .join(Investigation, Investigation.exercise_id == Exercise.id)
                .join(Evaluation, Evaluation.exercise_id == Exercise.id)
                .order_by(Investigation.submitted_at.desc())
            )
            .mappings()
            .all()
        )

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
