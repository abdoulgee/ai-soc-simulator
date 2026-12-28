"""Parse and validate scenario files. Their content is treated as untrusted."""

from dataclasses import dataclass
from typing import Any

import yaml
from pydantic import ValidationError

from app.engine.scenario_schema import Scenario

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
