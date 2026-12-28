from datetime import datetime, timedelta
from typing import Any, Literal, Self, cast

from pydantic import BaseModel, Field

from app.database.models import Exercise
from app.engine.action_catalog import ActionCatalogue
from app.engine.correlation import Confidence, Reason
from app.engine.lifecycle import ActionStatus, ExerciseStatus
from app.engine.scenario_schema import Scenario, Severity, TelemetryMode, TelemetrySource
from app.schemas.alerts import AlertDetail
from app.schemas.investigations import InvestigationStatus, investigation_status

PlannedBy = Literal["scenario", "ai"]


class ExerciseInput(BaseModel):
    scenario_id: str = Field(max_length=64)
    # "manual" asks the user before every single action.
    approval_mode: Literal["automatic", "manual"] = "automatic"
    # "ai" lets the AI provider vary the plan within the scenario's rules.
    planned_by: PlannedBy = "scenario"
    # Who detects the activity. Without a choice, the scenario's first possibility.
    telemetry_source: TelemetrySource | None = None


class StartInput(BaseModel):
    # The user has read the safety notes and allows activity on this computer.
    confirm_local_activity: bool = False


class ExerciseSummary(BaseModel):
    id: str
    scenario_id: str
    scenario_name: str
    status: ExerciseStatus
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None
    end_message: str | None
    investigation_status: InvestigationStatus
    score: int | None  # null until the investigation is submitted and scored

    @classmethod
    def from_exercise(cls, exercise: Exercise) -> Self:
        names = ExerciseSummary.model_fields.keys() - {"investigation_status", "score"}
        return cls(
            **{name: getattr(exercise, name) for name in names},
            investigation_status=investigation_status(exercise),
            score=exercise.evaluation.score if exercise.evaluation else None,
        )


class ActionOutput(BaseModel):
    id: int
    sequence: int
    action_id: str
    description: str
    parameters: dict[str, Any]
    status: ActionStatus
    message: str | None
    proposed_at: datetime
    started_at: datetime | None
    ended_at: datetime | None


class SyntheticRecord(BaseModel):
    """An invented record. It has no Wazuh identifiers and says what it is."""

    origin: Literal["synthetic"] = "synthetic"
    id: str
    timestamp: datetime
    severity: Severity
    title: str
    host: str
    log: str


class RelatedAlert(BaseModel):
    id: int
    alert: AlertDetail  # from the stored, unchanged copy
    confidence: Confidence
    reasons: list[Reason]


class ExerciseAlerts(BaseModel):
    origin: TelemetrySource
    agent_id: str | None  # only with Wazuh
    agent_name: str | None
    window_start: datetime
    window_end: datetime
    is_open: bool  # more alerts may still arrive
    checked_at: datetime | None
    is_complete: bool
    items: list[RelatedAlert]


class ExerciseDetail(ExerciseSummary):
    description: str
    telemetry_mode: TelemetryMode
    telemetry_source: TelemetrySource | None
    approval_mode: Literal["automatic", "manual"]
    planned_by: PlannedBy
    plan_summary: str | None  # the AI model's own words
    planned_actions: int
    actions: list[ActionOutput]
    synthetic_records: list[SyntheticRecord]

    @classmethod
    def build(cls, exercise: Exercise, catalogue: ActionCatalogue) -> Self:
        scenario = Scenario.model_validate(exercise.scenario)
        actions = []
        for action in exercise.actions:
            definition = catalogue.get(action.action_id)
            actions.append(
                ActionOutput(
                    description=definition.description if definition else "Unknown action",
                    **{
                        name: getattr(action, name)
                        for name in ActionOutput.model_fields
                        if name != "description"
                    },
                )
            )
        return cls(
            **dict(ExerciseSummary.from_exercise(exercise)),
            description=scenario.description,
            telemetry_mode=scenario.telemetry_mode,
            telemetry_source=telemetry_source(exercise),
            approval_mode="manual" if exercise.approval_mode == "manual" else "automatic",
            planned_by="ai" if exercise.planned_by == "ai" else "scenario",
            plan_summary=exercise.plan_summary,
            planned_actions=len(scenario.action_plan),
            actions=actions,
            synthetic_records=synthetic_records(scenario, exercise.started_at),
        )


def telemetry_source(exercise: Exercise) -> TelemetrySource | None:
    return cast(TelemetrySource | None, exercise.telemetry_source)


def synthetic_records(scenario: Scenario, started_at: datetime | None) -> list[SyntheticRecord]:
    """The records describe a past incident, so the last one ends when the exercise starts."""
    if started_at is None or not scenario.synthetic_events:
        return []
    begin = started_at - timedelta(seconds=max(e.offset_seconds for e in scenario.synthetic_events))
    return [
        SyntheticRecord(
            timestamp=begin + timedelta(seconds=event.offset_seconds),
            **event.model_dump(exclude={"offset_seconds"}),
        )
        for event in sorted(scenario.synthetic_events, key=lambda e: e.offset_seconds)
    ]
