"""Built-in scenarios, loaded once at startup."""

import logging
from dataclasses import dataclass
from pathlib import Path

from app.engine.action_catalog import ActionCatalogue
from app.engine.scenario_schema import Scenario
from app.engine.scenario_validator import ScenarioInvalid, ScenarioProblem, load_scenario

logger = logging.getLogger(__name__)

BUILT_IN_DIRECTORY = Path(__file__).resolve().parents[1] / "scenarios"
_DIFFICULTY_ORDER = {"beginner": 0, "intermediate": 1, "advanced": 2}


@dataclass(frozen=True)
class RejectedFile:
    file: str
    problems: list[ScenarioProblem]


class ScenarioRegistry:
    """A broken file is left out and reported. It never prevents the application from starting."""

    def __init__(self, catalogue: ActionCatalogue, directory: Path = BUILT_IN_DIRECTORY) -> None:
        self.catalogue = catalogue
        self.rejected: list[RejectedFile] = []
        self._scenarios: dict[str, Scenario] = {}
        for path in sorted(directory.glob("*.yaml")):
            try:
                scenario = load_scenario(path.read_text(encoding="utf-8"), catalogue)
                if scenario.id != path.stem:
                    raise ScenarioInvalid(
                        [ScenarioProblem("id", f"The ID must match the file name, {path.stem}.")]
                    )
            except ScenarioInvalid as error:
                self._reject(path, error.problems)
            except (OSError, UnicodeDecodeError):
                self._reject(path, [ScenarioProblem("", "The file cannot be read.")])
            else:
                self._scenarios[scenario.id] = scenario
        logger.info("Scenarios loaded", extra={"scenario_count": len(self._scenarios)})

    def _reject(self, path: Path, problems: list[ScenarioProblem]) -> None:
        self.rejected.append(RejectedFile(path.name, problems))
        logger.error(
            "Scenario file rejected",
            extra={"file": path.name, "problems": [f"{p.location}: {p.message}" for p in problems]},
        )

    def all(self) -> list[Scenario]:
        return sorted(
            self._scenarios.values(), key=lambda s: (_DIFFICULTY_ORDER[s.difficulty], s.name)
        )

    def get(self, scenario_id: str) -> Scenario | None:
        return self._scenarios.get(scenario_id)
