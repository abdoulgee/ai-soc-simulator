from fastapi import APIRouter

from app.api.dependencies import EvaluationServiceDep
from app.schemas.evaluations import Evaluation

router = APIRouter(prefix="/exercises/{exercise_id}/evaluation", tags=["evaluations"])


@router.get("")
def get_evaluation(exercise_id: str, service: EvaluationServiceDep) -> Evaluation:
    """Available only after submission, because it contains the correct answers."""
    return service.get(exercise_id)
