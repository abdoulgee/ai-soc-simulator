from fastapi import APIRouter

from app.api.dependencies import AiServiceDep
from app.schemas.ai import (
    AiModels,
    AiProviderInput,
    AiProviderOutput,
    AiSettings,
    Coaching,
    EnabledInput,
)
from app.schemas.wazuh import ConnectionCheck

router = APIRouter(tags=["ai"])


@router.get("/ai/provider")
def get_provider(service: AiServiceDep) -> AiSettings:
    return service.settings()


@router.put("/ai/provider")
def save_provider(data: AiProviderInput, service: AiServiceDep) -> AiProviderOutput:
    """Replaces the previous provider. Only one is in use at a time."""
    return service.save(data)


@router.delete("/ai/provider", status_code=204)
def delete_provider(service: AiServiceDep) -> None:
    service.delete()


@router.put("/ai/provider/enabled")
def set_enabled(data: EnabledInput, service: AiServiceDep) -> AiProviderOutput:
    return service.set_enabled(data.enabled)


@router.post("/ai/provider/test")
async def test_provider(service: AiServiceDep) -> ConnectionCheck:
    """Reads the list of models. Generates nothing, so it costs nothing."""
    return await service.check()


@router.get("/ai/provider/models")
async def list_models(service: AiServiceDep) -> AiModels:
    return AiModels(models=await service.models())


@router.get("/exercises/{exercise_id}/coaching")
def get_coaching(exercise_id: str, service: AiServiceDep) -> Coaching | None:
    return service.coaching(exercise_id)


@router.post("/exercises/{exercise_id}/coaching")
async def create_coaching(exercise_id: str, service: AiServiceDep) -> Coaching:
    """Only after submission. The score is explained, never changed."""
    return await service.create_coaching(exercise_id)
