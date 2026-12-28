"""Reports of submitted investigations. They reveal the ground truth, so only then do they exist."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from app.engine.lifecycle import ActionStatus
from app.engine.scenario_schema import Category, Difficulty, TelemetryMode, TelemetrySource
from app.engine.scoring import CategoryScore, Level, Source
from app.schemas.ai import Coaching
from app.schemas.evaluations import Evaluation
from app.schemas.exercises import PlannedBy
from app.schemas.investigations import Note


class ReportSummary(BaseModel):
    exercise_id: str
    scenario_id: str
    scenario_name: str
    scenario_version: int
    category: Category
    difficulty: Difficulty
    telemetry_mode: TelemetryMode
    telemetry_source: TelemetrySource | None
    started_at: datetime
    submitted_at: datetime
    duration_seconds: int  # from the start of the exercise to the submission
    score: int
    level: Level
    rules_version: int
    categories: list[CategoryScore]


class ReportAnswer(BaseModel):
    question: str
    answer: list[str]  # chosen options, or one written text


class ReviewedEvidence(BaseModel):
    source: Source  # "synthetic" records are invented and must be labelled
    id: str
    label: str
    time: datetime | None
    comment: str


class ReportAction(BaseModel):
    sequence: int
    action_id: str
    description: str
    parameters: dict[str, Any]
    status: ActionStatus
    message: str | None
    started_at: datetime | None


class Report(ReportSummary):
    scenario_description: str
    simulation_ended_at: datetime | None
    approval_mode: Literal["automatic", "manual"]
    planned_by: PlannedBy
    plan_summary: str | None  # the AI model's own words
    agent_name: str | None
    evaluation: Evaluation
    answers: list[ReportAnswer]
    affected_systems: str
    evidence: list[ReviewedEvidence]
    notes: list[Note]
    actions: list[ReportAction]
    ai_explanation: Coaching | None
