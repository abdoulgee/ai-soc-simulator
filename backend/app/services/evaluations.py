"""Scores submitted investigations and keeps the results."""

import threading
from typing import cast

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.database.database import Database
from app.database.models import Evaluation as Row
from app.database.models import Exercise, Investigation, utc_now
from app.database.repositories.audit import AuditRepository
from app.database.repositories.exercises import ExerciseRepository
from app.engine.scenario_schema import Scenario
from app.engine.scoring import Record, Source, evaluate
from app.schemas.evaluations import Evaluation
from app.schemas.exercises import synthetic_records


class EvaluationService:
    """Methods block, so call them from a worker thread."""

    def __init__(self, database: Database) -> None:
        self._database = database
        self._lock = threading.Lock()  # two first requests must not store two results

    def get(self, exercise_id: str) -> Evaluation:
        with self._lock, self._database.session() as session:
            exercise = ExerciseRepository(session).get(exercise_id)
            if exercise is None:
                raise AppError("not_found", "This exercise does not exist.", 404)
            investigation = exercise.investigation
            if investigation is None or investigation.submitted_at is None:
                raise AppError(
                    "not_submitted",
                    "Submit your findings first to see the results.",
                    409,
                )
            # Investigations from before scoring existed are scored when they are first opened.
            row = exercise.evaluation or store_evaluation(session, exercise, investigation)
            return Evaluation.model_validate(row.result | {"evaluated_at": row.evaluated_at})


def store_evaluation(session: Session, exercise: Exercise, investigation: Investigation) -> Row:
    """Score the submitted work once. The stored result is never calculated again."""
    result = evaluate(
        Scenario.model_validate(exercise.scenario),
        cast(dict[str, list[str] | str], investigation.answers),
        {(link["source"], link["id"]) for link in investigation.evidence},
        exercise_records(session, exercise),
    )
    row = Row(
        score=result.score,
        rules_version=result.rules_version,
        result=result.model_dump(mode="json"),
        evaluated_at=utc_now(),
    )
    exercise.evaluation = row
    AuditRepository(session).record(
        "investigation.scored",
        exercise=exercise.id,
        score=result.score,
        rules_version=result.rules_version,
    )
    session.flush()
    return row


def exercise_records(session: Session, exercise: Exercise) -> list[Record]:
    scenario = Scenario.model_validate(exercise.scenario)
    records = [
        Record("synthetic", record.id, record.title, record.timestamp)
        for record in synthetic_records(scenario, exercise.started_at)
    ]
    for alert in ExerciseRepository(session).alerts(exercise.id):
        rule = alert.source.get("rule")
        rule = rule if isinstance(rule, dict) else {}
        rule_id = str(rule.get("id", ""))
        label = str(rule.get("description") or "Alert without a description")
        records.append(
            Record(
                cast(Source, alert.origin),
                str(alert.id),
                f"{label} (rule {rule_id})",
                alert.alert_time,
                rule_id,
            )
        )
    return records
