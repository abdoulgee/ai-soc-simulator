from fastapi import APIRouter

from app.api.routes import (
    ai,
    evaluations,
    exercises,
    health,
    investigations,
    reports,
    scenarios,
    setup,
    system,
    wazuh,
)

API_PREFIX = "/api/v1"

api_router = APIRouter(prefix=API_PREFIX)
api_router.include_router(health.router)
api_router.include_router(system.router)
api_router.include_router(setup.router)
api_router.include_router(wazuh.router)
api_router.include_router(scenarios.router)
api_router.include_router(exercises.router)
api_router.include_router(investigations.router)
api_router.include_router(evaluations.router)
api_router.include_router(reports.router)
api_router.include_router(ai.router)
