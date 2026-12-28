"""Puts reports together from what an exercise stored. Nothing is scored or changed here."""

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.database.database import Database
from app.database.models import CoachingReport, Exercise, Investigation
from app.database.repositories.exercises import ExerciseRepository
from app.engine.action_catalog import ActionCatalogue
from app.engine.scenario_schema import ChoiceTask, Scenario
from app.schemas.ai import Coaching
from app.schemas.exercises import telemetry_source
from app.schemas.investigations import Note
from app.schemas.reports import (
    Report,
    ReportAction,
    ReportAnswer,
    ReportSummary,
    ReviewedEvidence,
)
from app.services.evaluations import EvaluationService, exercise_records


class ReportService:
    """Methods block, so call them from a worker thread."""

    def __init__(
        self, database: Database, evaluations: EvaluationService, catalogue: ActionCatalogue
    ) -> None:
        self._database = database
        self._evaluations = evaluations
        self._catalogue = catalogue

    def summaries(self) -> list[ReportSummary]:
        """All reports, newest first."""
        with self._database.session() as session:
            unscored = ExerciseRepository(session).unscored()
        for exercise_id in unscored:  # submitted before scoring existed
            self._evaluations.get(exercise_id)
        with self._database.session() as session:
            return [
                ReportSummary(
                    **{name: row[name] for name in row if name != "result"},
                    duration_seconds=int((row["submitted_at"] - row["started_at"]).total_seconds()),
                    level=row["result"]["level"],
                    categories=row["result"]["categories"],
                )
                for row in ExerciseRepository(session).report_rows()
            ]

    def get(self, exercise_id: str) -> Report:
        evaluation = self._evaluations.get(exercise_id)  # refuses before the submission
        with self._database.session() as session:
            exercise = ExerciseRepository(session).get(exercise_id)
            work = exercise.investigation if exercise else None
            if exercise is None or exercise.started_at is None or work is None:
                raise AppError("not_found", "This report does not exist.", 404)
            submitted_at = work.submitted_at or evaluation.evaluated_at
            scenario = Scenario.model_validate(exercise.scenario)
            coaching = session.get(CoachingReport, exercise_id)
            return Report(
                exercise_id=exercise.id,
                scenario_id=exercise.scenario_id,
                scenario_name=exercise.scenario_name,
                scenario_version=exercise.scenario_version,
                category=scenario.category,
                difficulty=scenario.difficulty,
                telemetry_mode=scenario.telemetry_mode,
                telemetry_source=telemetry_source(exercise),
                started_at=exercise.started_at,
                submitted_at=submitted_at,
                duration_seconds=int((submitted_at - exercise.started_at).total_seconds()),
                score=evaluation.score,
                level=evaluation.level,
                rules_version=evaluation.rules_version,
                categories=evaluation.categories,
                scenario_description=scenario.description,
                simulation_ended_at=exercise.ended_at,
                approval_mode="manual" if exercise.approval_mode == "manual" else "automatic",
                planned_by="ai" if exercise.planned_by == "ai" else "scenario",
                plan_summary=exercise.plan_summary,
                agent_name=exercise.agent_name,
                evaluation=evaluation,
                answers=_answers(scenario, work),
                affected_systems=work.affected_systems,
                evidence=_evidence(session, exercise, work),
                notes=[Note.model_validate(note) for note in work.notes],
                actions=self._actions(exercise),
                ai_explanation=(
                    Coaching(
                        **coaching.content, model=coaching.model, created_at=coaching.created_at
                    )
                    if coaching
                    else None
                ),
            )

    def _actions(self, exercise: Exercise) -> list[ReportAction]:
        actions = []
        for action in exercise.actions:
            definition = self._catalogue.get(action.action_id)
            actions.append(
                ReportAction(
                    description=definition.description if definition else "Unknown action",
                    **{
                        name: getattr(action, name)
                        for name in ReportAction.model_fields
                        if name != "description"
                    },
                )
            )
        return actions


def _answers(scenario: Scenario, work: Investigation) -> list[ReportAnswer]:
    answers = []
    for task in scenario.analyst_tasks:
        given = work.answers.get(task.id) or []
        if isinstance(task, ChoiceTask):
            given = [option.label for option in task.options if option.id in given]
        else:
            given = [str(given)] if given else []
        answers.append(ReportAnswer(question=task.prompt, answer=given))
    return answers


def _evidence(session: Session, exercise: Exercise, work: Investigation) -> list[ReviewedEvidence]:
    """In order of time, which is how the evidence tells the story."""
    records = {(r.source, r.id): r for r in exercise_records(session, exercise)}
    items = []
    for link in work.evidence:
        record = records.get((link["source"], link["id"]))
        items.append(
            ReviewedEvidence(
                source=link["source"],
                id=link["id"],
                label=record.label if record else "Unknown record",
                time=record.time if record else None,
                comment=link["comment"],
            )
        )
    return sorted(items, key=lambda item: (item.time is None, item.time or exercise.created_at))
