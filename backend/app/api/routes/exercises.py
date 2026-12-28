from typing import Literal

from fastapi import APIRouter

from app.api.dependencies import CorrelationServiceDep, ExerciseServiceDep
from app.schemas.exercises import (
    ExerciseAlerts,
    ExerciseDetail,
    ExerciseInput,
    ExerciseSummary,
    StartInput,
)

router = APIRouter(prefix="/exercises", tags=["exercises"])


@router.get("")
async def list_exercises(service: ExerciseServiceDep) -> list[ExerciseSummary]:
    return await service.list()


@router.post("", status_code=201)
async def create_exercise(data: ExerciseInput, service: ExerciseServiceDep) -> ExerciseDetail:
    return await service.create(data)


@router.get("/{exercise_id}")
async def get_exercise(exercise_id: str, service: ExerciseServiceDep) -> ExerciseDetail:
    return await service.get(exercise_id)


@router.post("/{exercise_id}/start")
async def start_exercise(
    exercise_id: str, data: StartInput, service: ExerciseServiceDep
) -> ExerciseDetail:
    return await service.start(exercise_id, data.confirm_local_activity)


@router.post("/{exercise_id}/pause")
async def pause_exercise(exercise_id: str, service: ExerciseServiceDep) -> ExerciseDetail:
    return await service.pause(exercise_id)


@router.post("/{exercise_id}/resume")
async def resume_exercise(exercise_id: str, service: ExerciseServiceDep) -> ExerciseDetail:
    return await service.resume(exercise_id)


@router.post("/{exercise_id}/stop")
async def stop_exercise(exercise_id: str, service: ExerciseServiceDep) -> ExerciseDetail:
    """Also discards an exercise that was not started."""
    return await service.stop(exercise_id)


@router.get("/{exercise_id}/alerts")
async def get_alerts(exercise_id: str, service: CorrelationServiceDep) -> ExerciseAlerts:
    """The alerts found so far, from the stored copies."""
    return await service.get(exercise_id)


@router.post("/{exercise_id}/alerts/refresh")
async def refresh_alerts(exercise_id: str, service: CorrelationServiceDep) -> ExerciseAlerts:
    """Search the Wazuh Indexer again for alerts of this exercise."""
    return await service.refresh(exercise_id)


@router.post("/{exercise_id}/actions/{action_id}/{decision}")
async def decide_action(
    exercise_id: str,
    action_id: int,
    decision: Literal["approve", "reject"],
    service: ExerciseServiceDep,
) -> ExerciseDetail:
    return await service.decide(exercise_id, action_id, decision == "approve")
