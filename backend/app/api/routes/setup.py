from fastapi import APIRouter

from app.api.dependencies import SystemServiceDep
from app.schemas.system import SetupStatusResponse

router = APIRouter(prefix="/setup", tags=["setup"])


@router.get("/status")
def get_setup_status(service: SystemServiceDep) -> SetupStatusResponse:
    return service.setup_status()
