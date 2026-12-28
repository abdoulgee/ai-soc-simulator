"""Asks an AI model for a variation of a scenario's action plan.

The answer is only a proposal. It must stay within the scenario's ``ai_planning`` rules, which keep
the ground truth correct, and pass the same checks as a scenario file. When the exercise runs, the
safety controller checks every action again.
"""

import json
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from app.ai.provider import AiError, AiProvider, Generation, object_schema
from app.engine.action_catalog import ActionCatalogue
from app.engine.scenario_schema import AiPlanning, PlannedAction, Scenario, plan_problems
from app.engine.scenario_validator import check_actions

ATTEMPTS = 2
MAX_SUMMARY = 1_000

SYSTEM = (
    "You plan the timing and details of a harmless exercise in a security training application. "
    "The exercise runs on the user's own computer, with the user's consent, so that a learner can "
    "practise reading the resulting log alerts. You choose only from the listed training actions. "
    "Each one is a small, fixed function that the application checks and runs itself."
)


@dataclass(frozen=True)
class Plan:
    steps: list[PlannedAction]
    summary: str
    model: str


async def create_plan(provider: AiProvider, scenario: Scenario, catalogue: ActionCatalogue) -> Plan:
    rules = scenario.ai_planning
    if rules is None:
        raise ValueError("the scenario does not support AI planning")
    schema = _schema(rules, catalogue)
    problems: list[str] = []
    for _ in range(ATTEMPTS):
        prompt = _prompt(scenario, rules, catalogue, problems)
        try:
            reply = await provider.generate(Generation(SYSTEM, prompt, "exercise_plan", schema))
        except AiError as error:
            if error.code != "invalid_response":
                raise
            problems = ["The answer was not complete, valid JSON."]
            continue
        steps, problems = check_plan(reply.data.get("steps"), scenario, catalogue)
        if not problems:
            summary = reply.data.get("summary")
            text = summary.strip()[:MAX_SUMMARY] if isinstance(summary, str) else ""
            return Plan(steps, text, reply.model)
    raise AiError(
        "invalid_plan",
        "The AI model did not produce a plan that this scenario permits. Nothing was run. "
        "Try again, or use the fixed plan.",
    )


def check_plan(
    proposal: object, scenario: Scenario, catalogue: ActionCatalogue
) -> tuple[list[PlannedAction], list[str]]:
    """Return the validated steps, or the reasons why the proposal is not acceptable."""
    if not isinstance(proposal, list) or not proposal:
        return [], ["steps must be a list with at least one action."]
    if len(proposal) > scenario.execution_limits.maximum_actions:
        return [], ["There are too many steps."]
    try:
        steps = [PlannedAction.model_validate(step) for step in proposal]
    except ValidationError:
        return [], ["A step has missing, unknown or invalid fields."]

    problems = plan_problems(steps, scenario.ai_planning) if scenario.ai_planning else []
    candidate = scenario.model_dump() | {"action_plan": [step.model_dump() for step in steps]}
    try:
        checked = Scenario.model_validate(candidate)
    except ValidationError as error:
        return [], problems + [item["msg"] for item in error.errors(include_input=False)]
    problems += [f"{p.location}: {p.message}" for p in check_actions(checked, catalogue)]
    return ([], problems) if problems else (steps, [])


def _prompt(
    scenario: Scenario, rules: AiPlanning, catalogue: ActionCatalogue, problems: list[str]
) -> str:
    actions = [
        {"action_id": definition.id, "effect": definition.description}
        for step in rules.sequence
        if (definition := catalogue.get(step.action_id)) is not None
    ]
    parts = [
        f"Scenario: {scenario.name}\n{scenario.description}",
        "Learning objectives:\n" + "\n".join(f"- {item}" for item in scenario.objectives),
        f"Available actions:\n{json.dumps(actions)}",
        "Rules:\n" + "\n".join(f"- {rule}" for rule in describe_rules(rules)),
        f"Guidance: {rules.guidance}",
        "Usual plan, as an example. Make a different one:\n"
        + json.dumps([step.model_dump() for step in scenario.action_plan]),
        "Also write a summary of one to three sentences that explains your choices. The learner "
        "reads it after the exercise.",
    ]
    if problems:
        parts.append(
            "Your previous plan was rejected. Correct these problems:\n"
            + "\n".join(f"- {problem}" for problem in problems[:10])
        )
    return "\n\n".join(parts)


def describe_rules(rules: AiPlanning) -> list[str]:
    order = ", then ".join(
        f"{step.minimum} to {step.maximum} times {step.action_id}"
        if step.minimum != step.maximum
        else f"{step.minimum} times {step.action_id}"
        for step in rules.sequence
    )
    return [
        f"Use exactly this order: {order}.",
        "delay_seconds is the pause before an action. It must be between "
        f"{rules.minimum_delay_seconds:g} and {rules.maximum_delay_seconds:g}.",
        "Every action must have different parameters."
        if rules.parameters == "different"
        else "All actions must have the same parameters.",
    ]


def _schema(rules: AiPlanning, catalogue: ActionCatalogue) -> dict[str, Any]:
    variants = []
    for action_id in dict.fromkeys(step.action_id for step in rules.sequence):
        definition = catalogue.get(action_id)
        if definition is None:
            raise ValueError(f"unknown action {action_id}")
        fields = definition.parameters.model_json_schema()["properties"]
        variants.append(
            object_schema(
                {
                    "action_id": {"type": "string", "enum": [action_id]},
                    "parameters": object_schema(
                        {name: _portable(field) for name, field in fields.items()}
                    ),
                    "delay_seconds": {"type": "number"},
                }
            )
        )
    items = variants[0] if len(variants) == 1 else {"anyOf": variants}
    return object_schema(
        {"steps": {"type": "array", "items": items}, "summary": {"type": "string"}}
    )


def _portable(field: dict[str, Any]) -> dict[str, Any]:
    """Not every provider accepts patterns, so they become text. They are enforced locally."""
    result = {"type": field["type"]}
    if "pattern" in field:
        result["description"] = f"Must match the regular expression {field['pattern']}"
    return result
