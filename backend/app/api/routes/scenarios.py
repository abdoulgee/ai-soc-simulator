from dataclasses import asdict

from fastapi import APIRouter

from app.api.dependencies import ScenarioRegistryDep
from app.core.exceptions import AppError
from app.engine.scenario_validator import ScenarioInvalid, load_scenario
from app.schemas.scenarios import (
    RejectedScenario,
    ScenarioDetail,
    ScenarioList,
    ScenarioProblemOutput,
    ScenarioSummary,
    ScenarioValidationInput,
    ScenarioValidationOutput,
)

router = APIRouter(prefix="/scenarios", tags=["scenarios"])


@router.get("")
def list_scenarios(registry: ScenarioRegistryDep) -> ScenarioList:
    return ScenarioList(
        items=[ScenarioSummary.from_scenario(scenario) for scenario in registry.all()],
        rejected=[RejectedScenario.model_validate(asdict(item)) for item in registry.rejected],
    )


@router.post("/validate")
def validate_scenario(
    data: ScenarioValidationInput, registry: ScenarioRegistryDep
) -> ScenarioValidationOutput:
    """Check a scenario file for its author. Nothing is stored."""
    try:
        load_scenario(data.content, registry.catalogue)
    except ScenarioInvalid as error:
        problems = [ScenarioProblemOutput(**asdict(problem)) for problem in error.problems]
        return ScenarioValidationOutput(valid=False, problems=problems)
    return ScenarioValidationOutput(valid=True, problems=[])


@router.get("/{scenario_id}")
def get_scenario(scenario_id: str, registry: ScenarioRegistryDep) -> ScenarioDetail:
    scenario = registry.get(scenario_id)
    if scenario is None:
        raise AppError("not_found", "This scenario does not exist.", 404)
    return ScenarioDetail.from_scenario(scenario, registry.catalogue)
