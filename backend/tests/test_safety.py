from typing import Any

import pytest

from app.engine.action_catalog import ActionCatalogue, ActionDefinition, ActionParameters
from app.engine.safety_controller import Approved, ExecutionContext, Rejected, SafetyController
from tests.test_scenarios import CATALOGUE, NATIVE, REGISTRY

SCENARIO = REGISTRY.get(NATIVE)
assert SCENARIO is not None
PROPOSAL = {
    "action_id": "linux.ssh_invalid_user_login",
    "target_id": "local_endpoint",
    "parameters": {"username": "training-admin"},
}


def context(**changes: Any) -> ExecutionContext:
    values: dict[str, Any] = {
        "scenario": SCENARIO,
        "authorised_targets": frozenset({"local_endpoint"}),
        "actions_started": 0,
        "seconds_remaining": 60.0,
    }
    return ExecutionContext(**(values | changes))


def test_valid_proposal_is_approved() -> None:
    verdict = SafetyController(CATALOGUE).evaluate(PROPOSAL, context())
    assert isinstance(verdict, Approved)
    assert verdict.parameters.model_dump() == {"username": "training-admin"}


@pytest.mark.parametrize(
    ("proposal", "changes", "code"),
    [
        ("rm -rf /", {}, "invalid_proposal"),
        (None, {}, "invalid_proposal"),
        ({"action_id": "linux.ssh_invalid_user_login"}, {}, "invalid_proposal"),
        (PROPOSAL | {"command": "id"}, {}, "invalid_proposal"),
        (PROPOSAL | {"action_id": "linux.shell"}, {}, "unknown_action"),
        (PROPOSAL | {"action_id": "linux.training_file_create"}, {}, "action_not_permitted"),
        (PROPOSAL | {"target_id": "192.168.1.5"}, {}, "target_not_authorised"),
        (PROPOSAL, {"authorised_targets": frozenset()}, "target_not_authorised"),
        # Even an authorised target must be the one the action was made for.
        (PROPOSAL | {"target_id": "x"}, {"authorised_targets": frozenset({"x"})},
         "target_not_authorised"),
        (PROPOSAL | {"parameters": {}}, {}, "invalid_parameters"),
        (PROPOSAL | {"parameters": {"username": "root"}}, {}, "invalid_parameters"),
        (PROPOSAL | {"parameters": {"username": "training-a b"}}, {}, "invalid_parameters"),
        (PROPOSAL | {"parameters": {"username": "training-a\n"}}, {}, "invalid_parameters"),
        (PROPOSAL | {"parameters": {"username": "training-a;id"}}, {}, "invalid_parameters"),
        (PROPOSAL | {"parameters": {"username": ["training-a"]}}, {}, "invalid_parameters"),
        (PROPOSAL | {"parameters": {"username": "training-a", "host": "10.0.0.1"}}, {},
         "invalid_parameters"),
        (PROPOSAL, {"actions_started": 12}, "action_limit"),
        (PROPOSAL, {"seconds_remaining": 0.0}, "time_limit"),
    ],
)  # fmt: skip
def test_rejections(proposal: object, changes: dict[str, Any], code: str) -> None:
    verdict = SafetyController(CATALOGUE).evaluate(proposal, context(**changes))
    assert isinstance(verdict, Rejected)
    assert verdict.code == code


def test_risk_above_the_scenario_is_rejected() -> None:
    async def run(_: ActionParameters) -> str:
        raise AssertionError

    risky = ActionDefinition(
        id="linux.ssh_invalid_user_login", description="", parameters=ActionParameters,
        risk_level="medium", target="local_endpoint", timeout_seconds=1, cancellation="",
        cleanup_description="", run=run,
    )  # fmt: skip
    verdict = SafetyController(ActionCatalogue([risky])).evaluate(
        PROPOSAL | {"parameters": {}}, context()
    )
    assert isinstance(verdict, Rejected)
    assert verdict.code == "risk_too_high"


def test_every_registered_action_is_fully_described() -> None:
    for action in CATALOGUE.all():
        assert action.description and action.cancellation and action.cleanup_description
        assert 0 < action.timeout_seconds <= 30
        assert action.parameters.model_config["extra"] == "forbid"
