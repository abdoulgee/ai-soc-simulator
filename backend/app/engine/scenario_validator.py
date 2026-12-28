"""Parse and validate scenario files. Their content is treated as untrusted."""

from dataclasses import dataclass
from typing import Any

import yaml
from pydantic import ValidationError

from app.engine.action_catalog import ActionCatalogue
from app.engine.local_telemetry import LOCAL_RULE_IDS
from app.engine.safety_controller import ExecutionContext, Rejected, SafetyController
from app.engine.scenario_schema import Scenario, WazuhEvidence, plan_problems

MAX_FILE_BYTES = 256 * 1024


@dataclass(frozen=True)
class ScenarioProblem:
    location: str  # for example "analyst_tasks.0.prompt"; empty for the whole file
    message: str


class ScenarioInvalid(Exception):
    def __init__(self, problems: list[ScenarioProblem]) -> None:
        super().__init__(f"{len(problems)} problem(s)")
        self.problems = problems


class _Loader(yaml.SafeLoader):
    """Plain data only. Aliases (which can expand enormously) and repeated keys are errors."""

    def compose_node(self, parent: yaml.Node | None, index: Any) -> yaml.Node:
        if self.check_event(yaml.AliasEvent):
            mark = self.peek_event().start_mark  # type: ignore[no-untyped-call]
            raise yaml.constructor.ConstructorError(None, None, "aliases are not allowed", mark)
        return super().compose_node(parent, index)

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen = set()
        for key_node, _ in node.value:
            key = getattr(key_node, "value", None)
            if isinstance(key, str):
                if key in seen:
                    raise yaml.constructor.ConstructorError(
                        None, None, f"the key {key[:50]!r} appears twice", key_node.start_mark
                    )
                seen.add(key)
        return super().construct_mapping(node, deep)


def parse_scenario(content: str) -> Scenario:
    """Raise ScenarioInvalid with every problem found."""
    if len(content.encode()) > MAX_FILE_BYTES:
        raise ScenarioInvalid([ScenarioProblem("", "The file is too large.")])
    try:
        data = yaml.load(content, Loader=_Loader)  # noqa: S506 - derived from SafeLoader
    except yaml.MarkedYAMLError as error:
        mark = error.problem_mark
        where = f"line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        raise ScenarioInvalid(
            [ScenarioProblem(where, f"This is not valid YAML: {error.problem}")]
        ) from error
    except (yaml.YAMLError, ValueError, RecursionError) as error:
        raise ScenarioInvalid([ScenarioProblem("", "This is not valid YAML.")]) from error
    if not isinstance(data, dict):
        raise ScenarioInvalid([ScenarioProblem("", "The file must contain a mapping of fields.")])
    try:
        return Scenario.model_validate(data)
    except ValidationError as error:
        raise ScenarioInvalid(
            [
                ScenarioProblem(
                    ".".join(str(part) for part in item["loc"]),
                    item["msg"].removeprefix("Value error, "),
                )
                for item in error.errors(include_input=False, include_url=False)
            ]
        ) from error


def check_actions(scenario: Scenario, catalogue: ActionCatalogue) -> list[ScenarioProblem]:
    """Find steps that the safety controller would reject, before anybody starts the scenario."""
    problems = [
        ScenarioProblem("allowed_action_ids", f"{action_id} is not a registered action.")
        for action_id in scenario.allowed_action_ids
        if catalogue.get(action_id) is None
    ]
    problems += [
        ScenarioProblem(f"expected_evidence.{index}", f"{rule_id} is not a local rule.")
        for index, item in enumerate(scenario.expected_evidence)
        if isinstance(item, WazuhEvidence)
        for rule_id in item.local_rule_ids
        if rule_id not in LOCAL_RULE_IDS
    ]
    if problems:
        return problems
    target = scenario.target_requirements
    controller = SafetyController(catalogue)
    for index, step in enumerate(scenario.action_plan):
        verdict = controller.evaluate(
            {
                "action_id": step.action_id,
                "target_id": target.target if target else "",
                "parameters": step.parameters,
            },
            ExecutionContext(
                scenario=scenario,
                authorised_targets=frozenset({target.target} if target else ()),
                actions_started=index,
                seconds_remaining=1,
            ),
        )
        if isinstance(verdict, Rejected):
            problems.append(ScenarioProblem(f"action_plan.{index}", verdict.reason))
    if scenario.ai_planning:
        # The built-in plan must be one that the rules allow.
        problems += [
            ScenarioProblem("ai_planning", f"The action_plan does not follow the rules: {text}.")
            for text in plan_problems(scenario.action_plan, scenario.ai_planning)
        ]
    return problems


def load_scenario(content: str, catalogue: ActionCatalogue) -> Scenario:
    scenario = parse_scenario(content)
    if problems := check_actions(scenario, catalogue):
        raise ScenarioInvalid(problems)
    return scenario
