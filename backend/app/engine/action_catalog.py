"""The complete list of things the application can do to the local computer.

An action is reviewed code with typed parameters. There is no action that runs a command, and none
may be added: parameters select from narrow, validated values and never become shell text.
"""

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any, Final, Literal

from pydantic import BaseModel, ConfigDict

LOCAL_ENDPOINT: Final = "local_endpoint"


class ActionParameters(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class ActionFailed(Exception):
    """An action could not do its work. The message is shown to the user."""


@dataclass(frozen=True)
class ActionDefinition[P: ActionParameters]:
    id: str
    description: str  # shown to the user before the exercise
    parameters: type[P]
    risk_level: Literal["low", "medium"]
    target: Literal["local_endpoint"]
    timeout_seconds: float
    cancellation: str
    cleanup_description: str
    # Performs the action and returns a short result. Must stop promptly when cancelled.
    run: Callable[[P], Awaitable[str]]
    # Undoes completed or interrupted runs. Must be safe to call more than once.
    cleanup: Callable[[Sequence[P]], None] | None = None
    # Exact texts that a log entry about this action contains. Used to recognise its alerts.
    indicators: Callable[[P], tuple[str, ...]] = lambda _: ()


class ActionCatalogue:
    def __init__(self, definitions: Sequence[ActionDefinition[Any]]) -> None:
        self._definitions = {definition.id: definition for definition in definitions}
        if len(self._definitions) != len(definitions):
            raise ValueError("duplicate action ID")

    def get(self, action_id: str) -> ActionDefinition[Any] | None:
        return self._definitions.get(action_id)

    def all(self) -> list[ActionDefinition[Any]]:
        return list(self._definitions.values())
