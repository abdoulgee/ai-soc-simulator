"""Runs an exercise: works through the plan, and handles approval, pause, stop and cleanup.

Stopping is cooperative. The run checks for it before every step and while waiting, and the executor
cancels a running handler. Database writes are never cut off halfway.
"""

import asyncio
import logging
import time
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from starlette.concurrency import run_in_threadpool

from app.core.exceptions import AppError
from app.engine.action_catalog import ActionCatalogue, ActionFailed
from app.engine.correlation import assess, executed_activities
from app.engine.executor import SimulationExecutor
from app.engine.exercise_store import ApprovalMode, ExerciseStore, FoundAlert
from app.engine.lifecycle import ACTIVE_STATUSES, ActionStatus, ExerciseStatus
from app.engine.local_telemetry import (
    INDEX,
    POLL_SECONDS,
    LocalAlert,
    Monitor,
    MonitorError,
    MonitorSession,
)
from app.engine.safety_controller import Approved, ExecutionContext, Rejected, SafetyController
from app.engine.scenario_schema import Scenario, WazuhEvidence

logger = logging.getLogger(__name__)

STOP_TIMEOUT_SECONDS = 10


class _Stopped(Exception):
    pass


class _Failed(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class _Run:
    exercise_id: str
    scenario: Scenario
    approval_mode: ApprovalMode
    planned_by: str
    uses_local_telemetry: bool
    authorised_targets: frozenset[str]
    deadline: float
    stop: asyncio.Event = field(default_factory=asyncio.Event)
    changed: asyncio.Event = field(default_factory=asyncio.Event)  # wakes a waiting run
    paused: bool = False
    awaiting: int | None = None  # action waiting for the user's decision
    decision: bool | None = None
    actions_started: int = 0
    stop_recorded: bool = False  # the "stopping" status is stored
    stop_code: str = "stopped_by_user"
    stop_message: str = "You stopped the exercise."
    task: asyncio.Task[None] | None = None


class ExerciseOrchestrator:
    """At most one exercise is active at a time."""

    def __init__(
        self,
        store: ExerciseStore,
        catalogue: ActionCatalogue,
        monitors: Callable[[frozenset[str]], Sequence[Monitor]],
    ) -> None:
        """``monitors`` creates what is needed to raise the given local rules."""
        self._store = store
        self._catalogue = catalogue
        self._monitors = monitors
        self._safety = SafetyController(catalogue)
        self._executor = SimulationExecutor()
        self._active: _Run | None = None
        # Serialises state changes requested by the user and made by the run itself.
        self._lock = asyncio.Lock()

    # Commands.

    def check_can_start(self, scenario: Scenario, confirmed: bool) -> None:
        """Cheap checks. ``start`` repeats them, because things can change in between."""
        if self._active is not None:
            raise AppError("exercise_active", "Another exercise is still active.", 409)
        if scenario.target_requirements is not None and not confirmed:
            raise AppError(
                "confirmation_required",
                "Confirm that the exercise may act on this computer.",
                422,
            )

    async def start(self, exercise_id: str, confirmed: bool) -> None:
        async with self._lock:
            exercise = await run_in_threadpool(self._store.get, exercise_id)
            scenario = Scenario.model_validate(exercise.scenario)
            targets: frozenset[str] = frozenset()
            self.check_can_start(scenario, confirmed)
            if scenario.target_requirements is not None:
                targets = frozenset({scenario.target_requirements.target})
            await run_in_threadpool(
                lambda: self._store.change_status(exercise_id, "running", authorised=bool(targets))
            )
            run = _Run(
                exercise_id=exercise_id,
                scenario=scenario,
                approval_mode="manual" if exercise.approval_mode == "manual" else "automatic",
                planned_by=exercise.planned_by,
                uses_local_telemetry=exercise.telemetry_source == "local",
                authorised_targets=targets,
                deadline=time.monotonic() + scenario.execution_limits.maximum_duration_seconds,
            )
            self._active = run
            run.task = asyncio.create_task(self._supervise(run))

    async def pause(self, exercise_id: str) -> None:
        async with self._lock:
            run = await self._require_active(exercise_id)
            await run_in_threadpool(self._store.change_status, exercise_id, "paused")
            run.paused = True
            run.changed.set()

    async def resume(self, exercise_id: str) -> None:
        async with self._lock:
            run = await self._require_active(exercise_id)
            if not run.paused:
                raise AppError("invalid_state", "The exercise is not paused.", 409)
            await run_in_threadpool(self._store.change_status, exercise_id, "running")
            run.paused = False
            run.changed.set()

    async def stop(self, exercise_id: str) -> None:
        run = self._active
        if run is None or run.exercise_id != exercise_id:
            async with self._lock:  # a start may be in progress
                run = self._active
                if run is None or run.exercise_id != exercise_id:
                    exercise = await run_in_threadpool(self._store.get, exercise_id)
                    if exercise.status in ACTIVE_STATUSES:
                        await self._close_unsaved(exercise_id)
                        return
                    # Discards an exercise that never started; otherwise reports the wrong state.
                    await run_in_threadpool(
                        lambda: self._store.change_status(
                            exercise_id,
                            "cancelled",
                            code="stopped_by_user",
                            message="You discarded the exercise.",
                        )
                    )
                    return
        await self._stop(run)

    async def decide(self, exercise_id: str, action_pk: int, approve: bool) -> None:
        async with self._lock:
            run = self._active
            if (
                run is None
                or run.exercise_id != exercise_id
                or run.awaiting != action_pk
                or run.decision is not None
                or run.stop.is_set()
            ):
                raise AppError("invalid_state", "This action is not waiting for a decision.", 409)
            run.decision = approve
            run.changed.set()

    async def recover(self) -> None:
        """Close exercises left active by a crash. They are cleaned up, never resumed."""
        for exercise_id in await run_in_threadpool(self._store.interrupted):
            problem = await self._cleanup(exercise_id)
            message = "The application ended while the exercise was active."
            await run_in_threadpool(
                self._close_interrupted, exercise_id, "application_ended", message, problem
            )

    async def _close_unsaved(self, exercise_id: str) -> None:
        """Close an exercise that is over, but whose end the database could not store."""
        if self._active is not None:
            # Its cleanup could remove files of the exercise that is running now.
            raise AppError("exercise_active", "Another exercise is still active.", 409)
        problem = await self._cleanup(exercise_id)
        message = "The exercise had ended, but its result could not be saved."
        await run_in_threadpool(
            self._close_interrupted, exercise_id, "stopped_by_user", message, problem
        )

    async def shutdown(self) -> None:
        if self._active is not None:
            await self._stop(self._active, "application_shutdown", "The application was closed.")

    # The run.

    async def _supervise(self, run: _Run) -> None:
        status: ExerciseStatus = "completed"
        code: str | None = None
        message: str | None = None
        try:
            async with self._observed(run):
                await self._simulate(run)
        except _Stopped:
            pass
        except _Failed as error:
            status, code, message = "failed", error.code, error.message
        except Exception:
            logger.exception("The exercise ended unexpectedly")
            status, code = "failed", "internal_error"
            message = "The exercise failed unexpectedly. See the backend log."

        problem = await self._cleanup(run.exercise_id)
        async with self._lock:
            try:
                if run.stop.is_set():
                    await self._record_stop(run)
                    status, code, message = "cancelled", run.stop_code, run.stop_message
                if problem:
                    status, code, message = "failed", "cleanup_failed", problem
                if run.paused and status == "completed":
                    # The pause arrived just after the last step.
                    await run_in_threadpool(self._store.change_status, run.exercise_id, "running")
                await run_in_threadpool(
                    lambda: self._store.change_status(
                        run.exercise_id, status, code=code, message=message
                    )
                )
            except Exception:
                # The user can close the exercise with Stop. The next start would do it as well.
                logger.exception("The final state of the exercise could not be saved")
            finally:
                self._active = None

    @asynccontextmanager
    async def _observed(self, run: _Run) -> AsyncIterator[None]:
        """Watch for the activity from before the first action until just before the cleanup."""
        if not run.uses_local_telemetry:
            yield
            return
        try:
            session = MonitorSession(self._monitors(_local_rules(run.scenario)))
            await session.begin()
        except MonitorError as error:
            # Nothing has run yet. Without telemetry nobody could investigate it.
            raise _Failed("telemetry_unavailable", str(error)) from error
        is_over = asyncio.Event()
        task = asyncio.create_task(self._watch(run, session, is_over))
        try:
            yield
        finally:
            is_over.set()
            await task

    async def _watch(self, run: _Run, session: MonitorSession, is_over: asyncio.Event) -> None:
        def save(alerts: list[LocalAlert], is_complete: bool) -> None:
            self._save_local_alerts(run, alerts, is_complete)

        has_failed = False
        is_last = False
        while not is_last:
            try:
                await asyncio.wait_for(is_over.wait(), POLL_SECONDS)
            except TimeoutError:
                pass
            is_last = is_over.is_set()  # then look once more, for the last action
            if is_last:
                await session.settle()
            await session.check()
            try:
                await run_in_threadpool(session.save, save)
            except Exception:
                # The alerts are kept for the next attempt. The exercise itself goes on.
                if not has_failed:
                    logger.exception("Local alerts could not be saved")
                has_failed = True

    def _save_local_alerts(self, run: _Run, alerts: list[LocalAlert], is_complete: bool) -> None:
        activities = executed_activities(self._store.get(run.exercise_id).actions, self._catalogue)
        expected = _local_rules(run.scenario)
        found = []
        for alert in alerts:
            match = assess(
                alert.time, alert.texts,
                rule_fits=alert.rule_id in expected, activities=activities,
            )  # fmt: skip
            if match:
                found.append(
                    FoundAlert(INDEX, alert.id, alert.time, match, alert.source, origin="local")
                )
        self._store.save_alerts(run.exercise_id, found, is_complete)

    async def _simulate(self, run: _Run) -> None:
        target = run.scenario.target_requirements
        for sequence, step in enumerate(run.scenario.action_plan, start=1):
            await self._wait(run, step.delay_seconds)
            proposal: dict[str, Any] = {
                "action_id": step.action_id,
                "target_id": target.target if target else "",
                "parameters": step.parameters,
            }
            await self._perform(run, sequence, proposal, run.planned_by)
        await self._checkpoint(run)

    async def _perform(
        self, run: _Run, sequence: int, proposal: dict[str, Any], proposed_by: str
    ) -> None:
        store = self._store
        action = await run_in_threadpool(
            store.propose, run.exercise_id, sequence, proposal, proposed_by
        )
        verdict = self._safety.evaluate(proposal, self._context(run))
        if isinstance(verdict, Rejected):
            await self._reject(action, "proposed", verdict)

        if run.approval_mode == "manual":
            run.awaiting, run.decision = action, None
            await run_in_threadpool(store.change_action, action, "proposed", "awaiting_approval")
            try:
                while run.decision is None:
                    await self._checkpoint(run)
                    if run.decision is None:
                        await self._sleep(run, run.deadline - time.monotonic())
            finally:
                run.awaiting = None
            if not run.decision:
                await run_in_threadpool(
                    lambda: store.change_action(
                        action, "awaiting_approval", "rejected",
                        code="rejected_by_user", message="You rejected this action.",
                    )
                )  # fmt: skip
                return
            await run_in_threadpool(store.change_action, action, "awaiting_approval", "approved")
        else:
            await run_in_threadpool(store.change_action, action, "proposed", "approved")

        await self._checkpoint(run)
        # Time has passed since the first check, so check again right before running.
        verdict = self._safety.evaluate(proposal, self._context(run))
        if not isinstance(verdict, Approved):
            await self._reject(action, "approved", verdict)
            return  # not reached; _reject always raises
        await run_in_threadpool(store.change_action, action, "approved", "running")
        run.actions_started += 1
        result = await self._executor.execute(verdict, run.stop)
        await run_in_threadpool(
            lambda: store.change_action(
                action, "running", result.status, code=result.code, message=result.message
            )
        )
        if result.status == "failed":
            raise _Failed("action_failed", result.message)

    async def _reject(self, action: int, current: ActionStatus, verdict: Rejected) -> None:
        """A rejected step means the plan is wrong, so nothing after it may run."""
        await run_in_threadpool(
            lambda: self._store.change_action(
                action, current, "rejected",
                code=verdict.code, message=verdict.reason,
            )
        )  # fmt: skip
        raise _Failed(verdict.code, f"The safety controller rejected an action. {verdict.reason}")

    def _context(self, run: _Run) -> ExecutionContext:
        return ExecutionContext(
            scenario=run.scenario,
            authorised_targets=run.authorised_targets,
            actions_started=run.actions_started,
            seconds_remaining=run.deadline - time.monotonic(),
        )

    # Waiting.

    async def _checkpoint(self, run: _Run) -> None:
        """Hold while paused. Raise when stopped or out of time. Paused time does not count."""
        paused_at = time.monotonic()
        while run.paused and not run.stop.is_set():
            await self._sleep(run, None)
            now = time.monotonic()
            run.deadline += now - paused_at
            paused_at = now
        if run.stop.is_set():
            raise _Stopped
        if time.monotonic() >= run.deadline:
            raise _Failed("time_limit", "The time limit of the exercise was reached.")

    async def _wait(self, run: _Run, seconds: float) -> None:
        remaining = seconds
        while True:
            await self._checkpoint(run)
            if remaining <= 0:
                return
            started = time.monotonic()
            await self._sleep(run, min(remaining, run.deadline - started))
            remaining -= time.monotonic() - started

    @staticmethod
    async def _sleep(run: _Run, seconds: float | None) -> None:
        """Sleep until the time is over or the user changes something."""
        try:
            await asyncio.wait_for(run.changed.wait(), seconds)
        except TimeoutError:
            pass
        run.changed.clear()

    # Ending.

    async def _stop(
        self, run: _Run, code: str = "stopped_by_user", message: str = "You stopped the exercise."
    ) -> None:
        # Set first and without waiting for the lock: nothing new may start from here on.
        if not run.stop.is_set():
            run.stop_code, run.stop_message = code, message
        run.stop.set()
        run.changed.set()
        async with self._lock:
            if self._active is run:
                try:
                    await self._record_stop(run)
                except Exception:
                    # The run tries again. What matters now is that it ends and is cleaned up.
                    logger.exception("The stop could not be saved")
        if run.task is not None:
            await asyncio.wait({run.task}, timeout=STOP_TIMEOUT_SECONDS)

    async def _record_stop(self, run: _Run) -> None:
        if not run.stop_recorded:
            await run_in_threadpool(self._store.change_status, run.exercise_id, "stopping")
            run.stop_recorded = True

    async def _cleanup(self, exercise_id: str) -> str | None:
        """Undo completed actions. Returns a message when something is left behind."""
        try:
            executed = await run_in_threadpool(self._store.executed_actions, exercise_id)
            problems = []
            for definition in self._catalogue.all():
                parameters = [
                    definition.parameters.model_validate(values)
                    for action_id, values in executed
                    if action_id == definition.id
                ]
                if definition.cleanup is not None and parameters:
                    try:
                        definition.cleanup(parameters)
                    except ActionFailed as error:
                        problems.append(str(error))
                    except Exception:
                        logger.exception("Cleanup of %s failed", definition.id)
                        problems.append("See the backend log.")
        except Exception:
            logger.exception("Cleanup failed")
            problems = ["See the backend log."]
        return f"Cleanup was not complete. {' '.join(problems)}" if problems else None

    async def _require_active(self, exercise_id: str) -> _Run:
        run = self._active
        if run is None or run.exercise_id != exercise_id or run.stop.is_set():
            exercise = await run_in_threadpool(self._store.get, exercise_id)
            raise AppError(
                "invalid_state",
                f"This is not possible while the exercise is {exercise.status}.",
                409,
            )
        return run

    def _close_interrupted(
        self, exercise_id: str, code: str, message: str, problem: str | None
    ) -> None:
        exercise = self._store.get(exercise_id)
        if exercise.status != "stopping":
            self._store.change_status(exercise_id, "stopping", code=code)
        self._store.change_status(
            exercise_id,
            "failed" if problem else "cancelled",
            code="cleanup_failed" if problem else code,
            message=f"{message} {problem}" if problem else message,
        )


def _local_rules(scenario: Scenario) -> frozenset[str]:
    return frozenset(
        rule_id
        for item in scenario.expected_evidence
        if isinstance(item, WazuhEvidence)
        for rule_id in item.local_rule_ids
    )
