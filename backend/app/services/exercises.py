"""Exercises as the API sees them: preconditions, commands and output."""

from starlette.concurrency import run_in_threadpool

from app.core.exceptions import AppError
from app.engine.exercise_store import ExerciseStore
from app.engine.orchestrator import ExerciseOrchestrator
from app.engine.scenario_registry import ScenarioRegistry
from app.schemas.exercises import ExerciseDetail, ExerciseInput, ExerciseSummary
from app.services.wazuh import WazuhService

LIST_LIMIT = 100


class ExerciseService:
    def __init__(
        self,
        store: ExerciseStore,
        orchestrator: ExerciseOrchestrator,
        scenarios: ScenarioRegistry,
        wazuh: WazuhService,
    ) -> None:
        self._store = store
        self._orchestrator = orchestrator
        self._scenarios = scenarios
        self._wazuh = wazuh

    async def list(self) -> list[ExerciseSummary]:
        exercises = await run_in_threadpool(self._store.recent, LIST_LIMIT)
        return [ExerciseSummary.from_exercise(exercise) for exercise in exercises]

    async def get(self, exercise_id: str) -> ExerciseDetail:
        exercise = await run_in_threadpool(self._store.get, exercise_id)
        return ExerciseDetail.build(exercise, self._scenarios.catalogue)

    async def create(self, data: ExerciseInput) -> ExerciseDetail:
        scenario = self._scenarios.get(data.scenario_id)
        if scenario is None:
            raise AppError("not_found", "This scenario does not exist.", 404)
        exercise_id = await run_in_threadpool(self._store.create, scenario, data.approval_mode)
        return await self.get(exercise_id)

    async def start(self, exercise_id: str, confirmed: bool) -> ExerciseDetail:
        exercise = await self.get(exercise_id)
        if exercise.telemetry_mode != "synthetic":
            checks = await run_in_threadpool(self._wazuh.checks)
            if any(check.state != "check_passed" for check in checks.values()):
                # Without Wazuh the activity would happen, but nobody could investigate it.
                raise AppError(
                    "wazuh_not_ready",
                    "Both Wazuh connections must pass their check before this exercise can start.",
                    409,
                )
            endpoint = await self._wazuh.require_active_endpoint()
            await run_in_threadpool(self._store.set_agent, exercise_id, endpoint.id, endpoint.name)
        await self._orchestrator.start(exercise_id, confirmed)
        return await self.get(exercise_id)

    async def pause(self, exercise_id: str) -> ExerciseDetail:
        await self._orchestrator.pause(exercise_id)
        return await self.get(exercise_id)

    async def resume(self, exercise_id: str) -> ExerciseDetail:
        await self._orchestrator.resume(exercise_id)
        return await self.get(exercise_id)

    async def stop(self, exercise_id: str) -> ExerciseDetail:
        await self._orchestrator.stop(exercise_id)
        return await self.get(exercise_id)

    async def decide(self, exercise_id: str, action_id: int, approve: bool) -> ExerciseDetail:
        await self._orchestrator.decide(exercise_id, action_id, approve)
        return await self.get(exercise_id)
