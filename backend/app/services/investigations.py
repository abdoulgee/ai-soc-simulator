"""The analyst's work on one exercise: evidence, notes, answers and the final submission."""

import threading
from typing import cast

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.database.database import Database
from app.database.models import Exercise, utc_now
from app.database.models import Investigation as Row
from app.database.repositories.audit import AuditRepository
from app.database.repositories.exercises import ExerciseRepository
from app.engine.scenario_schema import ChoiceTask, Scenario
from app.schemas.investigations import (
    EvidenceLink,
    Investigation,
    InvestigationInput,
    Note,
    investigation_status,
)
from app.schemas.scenarios import TaskOutput
from app.services.evaluations import store_evaluation


class InvestigationService:
    """Methods block, so call them from a worker thread."""

    def __init__(self, database: Database) -> None:
        self._database = database
        self._lock = threading.Lock()  # makes "check the revision, then write" one step

    def get(self, exercise_id: str) -> Investigation:
        with self._database.session() as session:
            return _output(_require_started(session, exercise_id))

    def save(self, exercise_id: str, data: InvestigationInput) -> Investigation:
        with self._lock, self._database.session() as session:
            exercise = _require_started(session, exercise_id)
            row = _editable(exercise, data.revision)
            scenario = Scenario.model_validate(exercise.scenario)
            _check_answers(scenario, data.answers)
            _check_evidence(session, exercise, scenario, data.evidence)
            if len({note.id for note in data.notes}) != len(data.notes):
                raise AppError("invalid_investigation", "Two notes have the same ID.", 422)

            now = utc_now()
            if row is None:
                row = Row(revision=0, notes=[])
                exercise.investigation = row
            created = {note["id"]: note["created_at"] for note in row.notes}
            row.notes = [
                note.model_dump() | {"created_at": created.get(note.id, now.isoformat())}
                for note in data.notes
            ]
            row.answers = {task: answer for task, answer in data.answers.items() if answer}
            row.evidence = [link.model_dump() for link in data.evidence]
            row.affected_systems = data.affected_systems
            row.revision += 1
            row.updated_at = now
            session.flush()
            return _output(exercise)

    def submit(self, exercise_id: str, revision: int) -> Investigation:
        """Final. The submitted revision is exactly what the analyst had on the screen."""
        with self._lock, self._database.session() as session:
            exercise = _require_started(session, exercise_id)
            row = _editable(exercise, revision)
            if exercise.status != "completed":
                raise AppError(
                    "simulation_not_finished",
                    "Findings can be submitted only after the simulation has finished normally.",
                    409,
                )
            if row is None:
                raise AppError("empty_investigation", "There are no findings to submit yet.", 409)
            row.submitted_at = utc_now()
            AuditRepository(session).record(
                "investigation.submitted", exercise=exercise_id, revision=row.revision
            )
            store_evaluation(session, exercise, row)
            return _output(exercise)


def _require_started(session: Session, exercise_id: str) -> Exercise:
    exercise = ExerciseRepository(session).get(exercise_id)
    if exercise is None:
        raise AppError("not_found", "This exercise does not exist.", 404)
    if exercise.started_at is None:
        raise AppError("invalid_state", "This exercise has not started.", 409)
    return exercise


def _editable(exercise: Exercise, revision: int) -> Row | None:
    row = exercise.investigation
    if row is not None and row.submitted_at is not None:
        raise AppError("already_submitted", "This investigation was already submitted.", 409)
    if (row.revision if row else 0) != revision:
        raise AppError(
            "revision_conflict",
            "This investigation was changed in another window. Reload the page to continue.",
            409,
        )
    return row


def _check_answers(scenario: Scenario, answers: dict[str, list[str] | str]) -> None:
    tasks = {task.id: task for task in scenario.analyst_tasks}
    for task_id, answer in answers.items():
        task = tasks.get(task_id)
        if task is None:
            raise AppError("invalid_investigation", f"There is no question {task_id}.", 422)
        if isinstance(task, ChoiceTask):
            is_valid = (
                isinstance(answer, list)
                and len(set(answer)) == len(answer)
                and set(answer) <= {option.id for option in task.options}
                and (task.type == "multiple_choice" or len(answer) <= 1)
            )
        else:
            is_valid = isinstance(answer, str)
        if not is_valid:
            raise AppError(
                "invalid_investigation", f"The answer to {task_id} does not fit the question.", 422
            )


def _check_evidence(
    session: Session, exercise: Exercise, scenario: Scenario, links: list[EvidenceLink]
) -> None:
    alerts = ExerciseRepository(session).alerts(exercise.id)
    known = {(alert.origin, str(alert.id)) for alert in alerts}
    known |= {("synthetic", event.id) for event in scenario.synthetic_events}
    keys = [(link.source, link.id) for link in links]
    if not set(keys) <= known:
        raise AppError("invalid_investigation", "This evidence is not part of the exercise.", 422)
    if len(set(keys)) != len(keys):
        raise AppError("invalid_investigation", "A record is marked as evidence twice.", 422)


def _output(exercise: Exercise) -> Investigation:
    row = exercise.investigation
    tasks = [
        TaskOutput.from_task(task)
        for task in Scenario.model_validate(exercise.scenario).analyst_tasks
    ]
    status = investigation_status(exercise)
    if row is None:
        return Investigation(
            status=status, revision=0, answers={}, evidence=[], notes=[], affected_systems="",
            updated_at=None, submitted_at=None, tasks=tasks,
            can_submit=exercise.status == "completed",
        )  # fmt: skip
    return Investigation(
        status=status,
        revision=row.revision,
        answers=cast(dict[str, list[str] | str], row.answers),
        evidence=[EvidenceLink.model_validate(link) for link in row.evidence],
        notes=[Note.model_validate(note) for note in row.notes],
        affected_systems=row.affected_systems,
        updated_at=row.updated_at,
        submitted_at=row.submitted_at,
        tasks=tasks,
        can_submit=exercise.status == "completed" and status != "submitted",
    )
