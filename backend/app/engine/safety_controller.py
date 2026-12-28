"""The mandatory check between a proposed action and its execution.

A proposal is untrusted, whether it comes from a scenario file or, later, from an AI agent.
"""

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from app.engine.action_catalog import ActionCatalogue, ActionDefinition, ActionParameters
from app.engine.scenario_schema import Scenario

_RISK_ORDER = {"none": 0, "low": 1, "medium": 2}


class ActionProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    action_id: str
    target_id: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ExecutionContext:
    scenario: Scenario
    authorised_targets: frozenset[str]  # targets the user confirmed for this exercise
    actions_started: int
    seconds_remaining: float


@dataclass(frozen=True)
class Approved:
    definition: ActionDefinition[Any]
    parameters: ActionParameters


@dataclass(frozen=True)
class Rejected:
    code: str
    reason: str


class SafetyController:
    def __init__(self, catalogue: ActionCatalogue) -> None:
        self._catalogue = catalogue

    def evaluate(self, proposal: object, context: ExecutionContext) -> Approved | Rejected:
        """Every check must pass. The first failure rejects the proposal."""
        # 1. Shape of the proposal.
        try:
            request = ActionProposal.model_validate(proposal)
        except ValidationError:
            return Rejected("invalid_proposal", "The proposal is malformed.")

        # 2. Only registered actions exist.
        definition = self._catalogue.get(request.action_id)
        if definition is None:
            return Rejected("unknown_action", "The action is not registered.")

        # 3. The scenario must permit the action.
        scenario = context.scenario
        if definition.id not in scenario.allowed_action_ids:
            return Rejected("action_not_permitted", "The scenario does not permit this action.")

        # 4. The user must have authorised the target, and the action must be made for it.
        if (
            request.target_id not in context.authorised_targets
            or request.target_id != definition.target
        ):
            return Rejected("target_not_authorised", "The target is not authorised.")

        # 5. Parameters must match the action's own strict schema.
        try:
            parameters = definition.parameters.model_validate(request.parameters)
        except ValidationError:
            return Rejected("invalid_parameters", "The parameters are not allowed.")

        # 6. Limits of the exercise.
        if context.actions_started >= scenario.execution_limits.maximum_actions:
            return Rejected("action_limit", "The action limit of the exercise is reached.")
        if context.seconds_remaining <= 0:
            return Rejected("time_limit", "The time limit of the exercise is reached.")

        # 7. Risk must not exceed what the user was shown.
        if _RISK_ORDER[definition.risk_level] > _RISK_ORDER[scenario.risk_level]:
            return Rejected("risk_too_high", "The action is riskier than the scenario allows.")

        return Approved(definition, parameters)
