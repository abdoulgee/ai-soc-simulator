"""What the analyst may see before an exercise.

These models list fields explicitly. The rubric, Wazuh rule IDs and synthetic records are ground
truth and must not be added.
"""

from typing import Any, Literal, Self

from pydantic import BaseModel, Field

from app.engine.action_catalog import ActionCatalogue
from app.engine.scenario_schema import (
    Category,
    ChoiceTask,
    Difficulty,
    RiskLevel,
    Scenario,
    Task,
    TelemetryMode,
    TelemetrySource,
    WazuhEvidence,
)


class ScenarioSummary(BaseModel):
    id: str
    version: int
    name: str
    summary: str
    category: Category
    difficulty: Difficulty
    estimated_minutes: int
    telemetry_mode: TelemetryMode
    risk_level: RiskLevel
    objectives: list[str]
    # Who can detect the activity, the default first. Empty for synthetic scenarios.
    telemetry_sources: list[TelemetrySource]
    requires_wazuh: bool

    @classmethod
    def from_scenario(cls, scenario: Scenario) -> Self:
        return cls(**_summary_fields(scenario))


class EvidencePreview(BaseModel):
    sources: list[Literal["wazuh", "local", "synthetic"]]
    description: str


class TaskOption(BaseModel):
    id: str
    label: str


class TaskOutput(BaseModel):
    id: str
    type: Literal["single_choice", "multiple_choice", "text"]
    prompt: str
    options: list[TaskOption]

    @classmethod
    def from_task(cls, task: Task) -> Self:
        options = task.options if isinstance(task, ChoiceTask) else []
        return cls(
            id=task.id,
            type=task.type,
            prompt=task.prompt,
            options=[TaskOption(id=option.id, label=option.label) for option in options],
        )


class PermittedAction(BaseModel):
    id: str
    description: str


class ScenarioDetail(ScenarioSummary):
    description: str
    setup: list[str]  # only with Wazuh
    local_setup: list[str]  # only with local telemetry
    required_wazuh_sources: list[str]
    permitted_actions: list[PermittedAction]
    maximum_duration_seconds: int
    maximum_actions: int
    supports_ai_planning: bool
    safety_notes: list[str]
    cleanup: str
    expected_evidence: list[EvidencePreview]
    tasks: list[TaskOutput]

    @classmethod
    def from_scenario(  # type: ignore[override]
        cls, scenario: Scenario, catalogue: ActionCatalogue
    ) -> Self:
        target = scenario.target_requirements
        return cls(
            **_summary_fields(scenario),
            description=scenario.description,
            setup=target.setup if target else [],
            local_setup=target.local_setup if target else [],
            required_wazuh_sources=scenario.required_wazuh_sources,
            permitted_actions=[
                PermittedAction(id=definition.id, description=definition.description)
                for action_id in scenario.allowed_action_ids
                if (definition := catalogue.get(action_id)) is not None
            ],
            maximum_duration_seconds=scenario.execution_limits.maximum_duration_seconds,
            maximum_actions=scenario.execution_limits.maximum_actions,
            supports_ai_planning=scenario.ai_planning is not None,
            safety_notes=scenario.safety_notes,
            cleanup=scenario.cleanup_policy.description,
            expected_evidence=[
                EvidencePreview(
                    sources=[*scenario.telemetry_sources]
                    if isinstance(item, WazuhEvidence)
                    else ["synthetic"],
                    description=item.description,
                )
                for item in scenario.expected_evidence
            ],
            tasks=[TaskOutput.from_task(task) for task in scenario.analyst_tasks],
        )


def _summary_fields(scenario: Scenario) -> dict[str, Any]:
    names = ScenarioSummary.model_fields.keys() - {"requires_wazuh"}
    return {name: getattr(scenario, name) for name in names} | {
        "requires_wazuh": scenario.telemetry_sources == ["wazuh"]
    }


class ScenarioProblemOutput(BaseModel):
    location: str
    message: str


class RejectedScenario(BaseModel):
    file: str
    problems: list[ScenarioProblemOutput]


class ScenarioList(BaseModel):
    items: list[ScenarioSummary]
    rejected: list[RejectedScenario]


class ScenarioValidationInput(BaseModel):
    content: str = Field(min_length=1, max_length=500_000)


class ScenarioValidationOutput(BaseModel):
    valid: bool
    problems: list[ScenarioProblemOutput]
