"""The scenario file format. See docs/scenarios.md for the author's view.

A scenario contains its own ground truth, so nothing here may be sent to the analyst directly;
use the output models in app/schemas/scenarios.py.
"""

from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Difficulty = Literal["beginner", "intermediate", "advanced"]
Category = Literal["authentication", "privilege_escalation", "file_integrity", "process", "network"]
TelemetryMode = Literal["native", "synthetic", "mixed"]
# Who detects the native activity of an exercise.
TelemetrySource = Literal["local", "wazuh"]
RiskLevel = Literal["none", "low", "medium"]
Severity = Literal["low", "medium", "high", "critical"]
ScoreCategory = Literal[
    "threat_identification",
    "evidence_collection",
    "event_correlation",
    "attack_technique",
    "impact_assessment",
    "completeness",
    "response",
    "report_quality",
]

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=64)]
ActionId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]+(\.[a-z0-9_]+)+$", max_length=100)]
RuleId = Annotated[str, StringConstraints(pattern=r"^\d{1,10}$")]
LocalRuleId = Annotated[str, StringConstraints(pattern=r"^local(-[a-z0-9]+)+$", max_length=64)]


class Model(BaseModel):
    # Unknown keys are usually typing mistakes, so they are errors. No type coercion either.
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class TargetRequirements(Model):
    """What must be ready on the only permitted target, the user's own computer."""

    target: Literal["local_endpoint"]
    setup: list[Text] = Field(min_length=1, max_length=10)  # with Wazuh
    local_setup: list[Text] = Field(default=[], max_length=10)  # with local telemetry


class ExecutionLimits(Model):
    maximum_duration_seconds: int = Field(ge=60, le=3600)
    maximum_actions: int = Field(ge=0, le=50)


class PlannedAction(Model):
    action_id: ActionId
    parameters: dict[str, Any]  # checked against the action's own schema
    delay_seconds: float = Field(default=0, ge=0, le=600)  # wait before this action


class PlanningStep(Model):
    action_id: ActionId
    minimum: int = Field(ge=1, le=50)
    maximum: int = Field(ge=1, le=50)


class AiPlanning(Model):
    """What an AI model may vary. The ground truth must hold for every plan within these rules."""

    sequence: list[PlanningStep] = Field(min_length=1, max_length=10)
    parameters: Literal["same", "different"]
    minimum_delay_seconds: float = Field(ge=0, le=600)
    maximum_delay_seconds: float = Field(ge=0, le=600)
    guidance: Text


class CleanupPolicy(Model):
    mode: Literal["none", "automatic"]
    description: Text


class WazuhEvidence(Model):
    source: Literal["wazuh"]
    id: Slug
    description: Text  # shown before the exercise, so it must not give the answer away
    rule_ids: list[RuleId] = Field(min_length=1, max_length=20)
    # The application's own rules for the same activity. With them, Wazuh is not needed.
    local_rule_ids: list[LocalRuleId] = Field(default=[], max_length=20)


class SyntheticEvidence(Model):
    source: Literal["synthetic"]
    id: Slug
    description: Text
    event_ids: list[Slug] = Field(min_length=1, max_length=50)


Evidence = Annotated[WazuhEvidence | SyntheticEvidence, Field(discriminator="source")]


class SyntheticEvent(Model):
    """A made-up training record. It is never sent to Wazuh and never carries Wazuh identifiers."""

    id: Annotated[Slug, StringConstraints(pattern=r"^syn-")]
    offset_seconds: int = Field(ge=0, le=86_400)
    severity: Severity
    title: ShortText
    host: ShortText
    log: Text


class Option(Model):
    id: Slug
    label: ShortText


class ChoiceTask(Model):
    type: Literal["single_choice", "multiple_choice"]
    id: Slug
    prompt: Text
    options: list[Option] = Field(min_length=2, max_length=12)


class TextTask(Model):
    type: Literal["text"]
    id: Slug
    prompt: Text


Task = Annotated[ChoiceTask | TextTask, Field(discriminator="type")]


class Criterion(Model):
    id: Slug
    category: ScoreCategory
    importance: Literal["critical", "required", "optional"]
    points: int = Field(ge=1, le=100)
    explanation: Text  # shown in the report


class AnswerCriterion(Criterion):
    """The analyst must select exactly these options."""

    type: Literal["answer"]
    task_id: Slug
    correct: list[Slug] = Field(min_length=1, max_length=12)


class EvidenceCriterion(Criterion):
    """The analyst must link at least this many records that match an expected evidence item."""

    type: Literal["evidence"]
    evidence_id: Slug
    minimum: int = Field(ge=1, le=50)


class TextCriterion(Criterion):
    """The analyst must write something of substance. The content is not judged."""

    type: Literal["text"]
    task_id: Slug
    minimum_words: int = Field(ge=1, le=500)


AnyCriterion = Annotated[
    AnswerCriterion | EvidenceCriterion | TextCriterion, Field(discriminator="type")
]


class Penalty(Model):
    """Points lost for a harmful wrong conclusion."""

    task_id: Slug
    option_id: Slug
    points: int = Field(ge=1, le=50)
    reason: Text


class Rubric(Model):
    summary: Text  # what really happened
    criteria: list[AnyCriterion] = Field(min_length=1, max_length=50)
    penalties: list[Penalty] = Field(default=[], max_length=50)


class Scenario(Model):
    id: Slug
    version: int = Field(ge=1)
    name: ShortText
    summary: ShortText
    description: Text
    category: Category
    difficulty: Difficulty
    estimated_minutes: int = Field(ge=1, le=240)
    objectives: list[Text] = Field(min_length=1, max_length=10)
    telemetry_mode: TelemetryMode
    risk_level: RiskLevel
    safety_notes: list[Text] = Field(min_length=1, max_length=10)
    target_requirements: TargetRequirements | None = None
    required_wazuh_sources: list[Text] = Field(default=[], max_length=10)
    allowed_action_ids: list[ActionId] = Field(default=[], max_length=20)
    action_plan: list[PlannedAction] = Field(default=[], max_length=50)
    ai_planning: AiPlanning | None = None
    execution_limits: ExecutionLimits
    cleanup_policy: CleanupPolicy
    expected_evidence: list[Evidence] = Field(min_length=1, max_length=30)
    synthetic_events: list[SyntheticEvent] = Field(default=[], max_length=200)
    analyst_tasks: list[Task] = Field(min_length=1, max_length=20)
    evaluation_rubric: Rubric

    @property
    def telemetry_sources(self) -> list[TelemetrySource]:
        """The possible sources for native activity, the default first."""
        native = [item for item in self.expected_evidence if isinstance(item, WazuhEvidence)]
        if not native:
            return []
        return ["local", "wazuh"] if all(item.local_rule_ids for item in native) else ["wazuh"]

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        problems = [*self._mode_problems(), *self._evidence_problems(), *self._rubric_problems()]
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def _mode_problems(self) -> list[str]:
        problems = []
        if self.telemetry_mode == "synthetic":
            if self.allowed_action_ids or self.target_requirements or self.required_wazuh_sources:
                problems.append(
                    "a synthetic scenario cannot have actions, targets or Wazuh sources"
                )
            if self.action_plan:
                problems.append("a synthetic scenario cannot have an action_plan")
            if self.ai_planning:
                problems.append("a synthetic scenario cannot have ai_planning")
            if self.execution_limits.maximum_actions:
                problems.append("a synthetic scenario needs maximum_actions 0")
            if self.risk_level != "none":
                problems.append("a synthetic scenario needs risk_level none")
        else:
            if not self.allowed_action_ids:
                problems.append("allowed_action_ids is required for native activity")
            if self.target_requirements is None:
                problems.append("target_requirements is required for native activity")
            if not self.required_wazuh_sources:
                problems.append("required_wazuh_sources is required for native activity")
            if not self.execution_limits.maximum_actions:
                problems.append("maximum_actions must be at least 1 for native activity")
            if self.risk_level == "none":
                problems.append("native activity cannot have risk_level none")
            if not self.action_plan:
                problems.append("action_plan is required for native activity")
        if len(self.action_plan) > self.execution_limits.maximum_actions:
            problems.append("action_plan has more steps than maximum_actions")
        if (
            sum(step.delay_seconds for step in self.action_plan)
            >= self.execution_limits.maximum_duration_seconds
        ):
            problems.append("the delays in action_plan do not fit maximum_duration_seconds")
        problems += [
            f"action_plan uses {action_id}, which is not in allowed_action_ids"
            for action_id in sorted({step.action_id for step in self.action_plan})
            if action_id not in self.allowed_action_ids
        ]
        if self.telemetry_mode == "native" and self.synthetic_events:
            problems.append("a native scenario cannot contain synthetic_events")
        if self.telemetry_mode != "native" and not self.synthetic_events:
            problems.append("synthetic_events is required for synthetic telemetry")
        return problems

    def _evidence_problems(self) -> list[str]:
        event_ids = [event.id for event in self.synthetic_events]
        problems = [
            *_duplicates("synthetic event", event_ids),
            *_duplicates("evidence", [item.id for item in self.expected_evidence]),
            *_duplicates("action", self.allowed_action_ids),
        ]
        sources = {item.source for item in self.expected_evidence}
        wanted = {
            "native": {"wazuh"},
            "synthetic": {"synthetic"},
            "mixed": {"wazuh", "synthetic"},
        }[self.telemetry_mode]
        if sources != wanted:
            problems.append(f"expected_evidence must use: {', '.join(sorted(wanted))}")
        has_local = {
            bool(item.local_rule_ids)
            for item in self.expected_evidence
            if isinstance(item, WazuhEvidence)
        }
        if len(has_local) > 1:
            problems.append("give local_rule_ids for all Wazuh evidence or for none")
        for item in self.expected_evidence:
            if isinstance(item, SyntheticEvidence):
                problems += [
                    f"evidence {item.id} refers to the unknown event {event_id}"
                    for event_id in item.event_ids
                    if event_id not in event_ids
                ]
        return problems

    def _rubric_problems(self) -> list[str]:
        rubric = self.evaluation_rubric
        tasks = {task.id: task for task in self.analyst_tasks}
        evidence = {item.id: item for item in self.expected_evidence}
        problems = [
            *_duplicates("task", [task.id for task in self.analyst_tasks]),
            *_duplicates("criterion", [criterion.id for criterion in rubric.criteria]),
        ]
        for task in self.analyst_tasks:
            if isinstance(task, ChoiceTask):
                problems += _duplicates(f"option in task {task.id}", [o.id for o in task.options])

        total = sum(criterion.points for criterion in rubric.criteria)
        if total != 100:
            problems.append(f"the points of all criteria must add up to 100, not {total}")

        for criterion in rubric.criteria:
            name = f"criterion {criterion.id}"
            if isinstance(criterion, EvidenceCriterion):
                item = evidence.get(criterion.evidence_id)
                if item is None:
                    problems.append(f"{name} refers to unknown evidence {criterion.evidence_id}")
                elif isinstance(item, SyntheticEvidence) and criterion.minimum > len(
                    set(item.event_ids)
                ):
                    problems.append(f"{name} needs more records than {item.id} contains")
                continue
            found = tasks.get(criterion.task_id)
            if found is None:
                problems.append(f"{name} refers to the unknown task {criterion.task_id}")
            elif isinstance(criterion, TextCriterion) != isinstance(found, TextTask):
                problems.append(f"{name} does not fit the type of task {found.id}")
            elif isinstance(criterion, AnswerCriterion) and isinstance(found, ChoiceTask):
                options = {option.id for option in found.options}
                problems += [
                    f"{name} expects the unknown option {option}"
                    for option in criterion.correct
                    if option not in options
                ]
                problems += _duplicates(f"correct option in {name}", criterion.correct)
                if found.type == "single_choice" and len(criterion.correct) != 1:
                    problems.append(f"{name} needs exactly one correct option")

        correct = {
            (criterion.task_id, option)
            for criterion in rubric.criteria
            if isinstance(criterion, AnswerCriterion)
            for option in criterion.correct
        }
        for penalty in rubric.penalties:
            target = tasks.get(penalty.task_id)
            if not isinstance(target, ChoiceTask) or penalty.option_id not in {
                option.id for option in target.options
            }:
                problems.append(
                    f"a penalty refers to the unknown option {penalty.task_id}/{penalty.option_id}"
                )
            elif (penalty.task_id, penalty.option_id) in correct:
                problems.append(f"the correct option {penalty.option_id} cannot have a penalty")
        return problems


def plan_problems(steps: list[PlannedAction], rules: AiPlanning) -> list[str]:
    """Why a plan does not follow the scenario's planning rules."""
    problems = []
    position = 0
    for rule in rules.sequence:
        count = 0
        while position < len(steps) and steps[position].action_id == rule.action_id:
            position += 1
            count += 1
        if not rule.minimum <= count <= rule.maximum:
            problems.append(
                f"{rule.action_id} must run {rule.minimum} to {rule.maximum} times in its place"
            )
    if position != len(steps):
        problems.append("the actions are not in the required order")
    if any(
        not rules.minimum_delay_seconds <= step.delay_seconds <= rules.maximum_delay_seconds
        for step in steps[1:]
    ) or (steps and steps[0].delay_seconds > rules.maximum_delay_seconds):
        problems.append(
            "delay_seconds must be between "
            f"{rules.minimum_delay_seconds:g} and {rules.maximum_delay_seconds:g}"
        )
    distinct = {repr(sorted(step.parameters.items())) for step in steps}
    if rules.parameters == "same" and len(distinct) > 1:
        problems.append("all actions must have the same parameters")
    if rules.parameters == "different" and len(distinct) != len(steps):
        problems.append("every action must have different parameters")
    return problems


def _duplicates(kind: str, ids: list[str]) -> list[str]:
    return [f"duplicate {kind} {value}" for value in sorted(set(ids)) if ids.count(value) > 1]
