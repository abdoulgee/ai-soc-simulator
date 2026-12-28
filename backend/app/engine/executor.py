"""Runs one approved action at a time, with a timeout and prompt cancellation."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Literal

from app.engine.action_catalog import ActionFailed
from app.engine.safety_controller import Approved

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ExecutionResult:
    status: Literal["completed", "failed", "cancelled"]
    message: str
    code: str | None = None


class SimulationExecutor:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()

    async def execute(self, action: Approved, stop: asyncio.Event) -> ExecutionResult:
        """Accepts only the safety controller's approval. Setting ``stop`` cancels the action."""
        if not isinstance(action, Approved):
            raise TypeError("only approved actions can run")
        async with self._lock:
            if stop.is_set():
                return ExecutionResult("cancelled", "Stopped before it started.", "not_started")
            work = asyncio.ensure_future(action.definition.run(action.parameters))
            stopping = asyncio.ensure_future(stop.wait())
            try:
                await asyncio.wait(
                    {work, stopping},
                    timeout=action.definition.timeout_seconds,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if work.done():
                    return self._result(work)
                work.cancel()
                # Wait until the handler has really ended before anything else happens.
                await asyncio.wait({work})
                if stop.is_set():
                    return ExecutionResult("cancelled", "Stopped while it was running.", "stopped")
                return ExecutionResult("failed", "The action took too long.", "timeout")
            finally:
                stopping.cancel()
                work.cancel()

    @staticmethod
    def _result(work: asyncio.Future[str]) -> ExecutionResult:
        error = work.exception()
        if error is None:
            return ExecutionResult("completed", work.result())
        if isinstance(error, ActionFailed):
            return ExecutionResult("failed", str(error), "action_failed")
        logger.error("An action handler crashed", exc_info=error)
        return ExecutionResult("failed", "The action failed unexpectedly.", "internal_error")
