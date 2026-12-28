from fastapi import APIRouter

from app.api.dependencies import InvestigationServiceDep
from app.schemas.investigations import Investigation, InvestigationInput, SubmitInput

router = APIRouter(prefix="/exercises/{exercise_id}/investigation", tags=["investigations"])


@router.get("")
def get_investigation(exercise_id: str, service: InvestigationServiceDep) -> Investigation:
    return service.get(exercise_id)


@router.put("")
def save_investigation(
    exercise_id: str, data: InvestigationInput, service: InvestigationServiceDep
) -> Investigation:
    """Replaces the whole draft. The revision guards against overwriting newer changes."""
    return service.save(exercise_id, data)


@router.post("/submit")
def submit_investigation(
    exercise_id: str, data: SubmitInput, service: InvestigationServiceDep
) -> Investigation:
    return service.submit(exercise_id, data.revision)
