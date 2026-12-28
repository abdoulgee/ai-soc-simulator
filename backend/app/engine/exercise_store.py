"""All database changes of an exercise. Every status change is checked and audited here."""

import uuid
from collections.abc import Sequence
from typing import Any, Literal, cast

from app.core.exceptions import AppError
from app.database.database import Database
from app.database.models import Exercise, SimulationAction, utc_now
from app.database.repositories.audit import AuditRepository
from app.database.repositories.exercises import ExerciseRepository
from app.engine.lifecycle import (
    ACTIVE_STATUSES,
    OPEN_ACTION_STATUSES,
    ActionStatus,
    ExerciseStatus,
    can_change,
)
from app.engine.scenario_schema import Scenario

ApprovalMode = Literal["automatic", "manual"]


class ExerciseStore:
    """Methods block, so call them from a worker thread."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def create(self, scenario: Scenario, approval_mode: ApprovalMode) -> str:
        exercise_id = uuid.uuid4().hex
        with self._database.session() as session:
            ExerciseRepository(session).add(
                Exercise(
                    id=exercise_id,
                    scenario_id=scenario.id,
                    scenario_name=scenario.name,
                    scenario_version=scenario.version,
                    scenario=scenario.model_dump(mode="json"),
                    status="ready",
                    approval_mode=approval_mode,
                )
            )
            AuditRepository(session).record(
                "exercise.created", exercise=exercise_id, scenario=scenario.id
            )
        return exercise_id

    def get(self, exercise_id: str) -> Exercise:
        with self._database.session() as session:
            exercise = _require(ExerciseRepository(session), exercise_id)
            _ = exercise.actions  # load before the session closes
            return exercise

    def recent(self, limit: int) -> Sequence[Exercise]:
        with self._database.session() as session:
            exercises = ExerciseRepository(session).recent(limit)
            for exercise in exercises:
                _ = exercise.actions
            return exercises

    def interrupted(self) -> list[str]:
        """Exercises that were active when the application ended without stopping them."""
        with self._database.session() as session:
            return [e.id for e in ExerciseRepository(session).with_status(ACTIVE_STATUSES)]

    def change_status(
        self,
        exercise_id: str,
        status: ExerciseStatus,
        *,
        code: str | None = None,
        message: str | None = None,
        authorised: bool = False,
    ) -> None:
        with self._database.session() as session:
            exercise = _require(ExerciseRepository(session), exercise_id)
            current = cast(ExerciseStatus, exercise.status)
            if not can_change(current, status):
                raise AppError(
                    "invalid_state", f"This is not possible while the exercise is {current}.", 409
                )
            now = utc_now()
            exercise.status = status
            if current == "ready" and status == "running":
                exercise.started_at = now
                exercise.authorised_at = now if authorised else None
            if status in ("completed", "failed", "cancelled"):
                exercise.ended_at = now
                exercise.end_code, exercise.end_message = code, message
                for action in exercise.actions:
                    if action.status in OPEN_ACTION_STATUSES:
                        action.status, action.ended_at = "cancelled", now
                        action.code = code or "exercise_ended"
            AuditRepository(session).record(
                f"exercise.{status}", exercise=exercise_id, previous=current, code=code
            )

    def propose(
        self, exercise_id: str, sequence: int, proposal: dict[str, Any], proposed_by: str
    ) -> int:
        with self._database.session() as session:
            exercise = _require(ExerciseRepository(session), exercise_id)
            action = SimulationAction(
                sequence=sequence, proposed_by=proposed_by, status="proposed", **proposal
            )
            exercise.actions.append(action)
            session.flush()
            return action.id

    def change_action(
        self,
        action_pk: int,
        expected: ActionStatus,
        status: ActionStatus,
        *,
        code: str | None = None,
        message: str | None = None,
    ) -> None:
        """``expected`` guards against running one action twice."""
        with self._database.session() as session:
            action = ExerciseRepository(session).action(action_pk)
            if action is None or action.status != expected:
                raise RuntimeError(f"action {action_pk} is not {expected}")
            action.status, action.code, action.message = status, code, message
            if status == "running":
                action.started_at = utc_now()
            if status not in OPEN_ACTION_STATUSES:
                action.ended_at = utc_now()
            AuditRepository(session).record(
                f"action.{status}", exercise=action.exercise_id, action=action.action_id,
                sequence=action.sequence, code=code,
            )  # fmt: skip

    def executed_actions(self, exercise_id: str) -> list[tuple[str, dict[str, Any]]]:
        """Actions that changed something, or may have been interrupted while doing so."""
        return [
            (action.action_id, action.parameters)
            for action in self.get(exercise_id).actions
            if action.status == "completed"
            or action.status == "running"
            or (action.status in ("failed", "cancelled") and action.code in ("timeout", "stopped"))
        ]


def _require(repository: ExerciseRepository, exercise_id: str) -> Exercise:
    exercise = repository.get(exercise_id)
    if exercise is None:
        raise AppError("not_found", "This exercise does not exist.", 404)
    return exercise
