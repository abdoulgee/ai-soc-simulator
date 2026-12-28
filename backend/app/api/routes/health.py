from fastapi import APIRouter

from app.api.dependencies import SystemServiceDep
from app.schemas.system import HealthResponse

router = APIRouter(tags=["system"])


@router.get("/health")
def get_health(service: SystemServiceDep) -> HealthResponse:
    """Always 200 while the process is up; read ``status`` for degraded components."""
    return service.health()
