from fastapi import APIRouter

from app.api.dependencies import SystemServiceDep
from app.schemas.system import SystemInfoResponse

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/info")
def get_system_info(service: SystemServiceDep) -> SystemInfoResponse:
    return service.info()
