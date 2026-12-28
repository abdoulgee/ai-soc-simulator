"""Exercise states and the only permitted changes between them."""

from typing import Literal

ExerciseStatus = Literal[
    "ready", "running", "paused", "stopping", "completed", "failed", "cancelled"
]
ActionStatus = Literal[
    "proposed", "awaiting_approval", "approved", "running",
    "completed", "rejected", "failed", "cancelled",
]  # fmt: skip

# Final states have no way out, so an exercise can never be resumed after it ended.
TRANSITIONS: dict[ExerciseStatus, frozenset[ExerciseStatus]] = {
    "ready": frozenset({"running", "cancelled"}),
    "running": frozenset({"paused", "stopping", "completed", "failed"}),
    "paused": frozenset({"running", "stopping", "failed"}),
    "stopping": frozenset({"cancelled", "failed"}),
    "completed": frozenset(),
    "failed": frozenset(),
    "cancelled": frozenset(),
}
ACTIVE_STATUSES: tuple[ExerciseStatus, ...] = ("running", "paused", "stopping")
OPEN_ACTION_STATUSES: tuple[ActionStatus, ...] = (
    "proposed", "awaiting_approval", "approved", "running",
)  # fmt: skip


def can_change(current: ExerciseStatus, new: ExerciseStatus) -> bool:
    return new in TRANSITIONS[current]
