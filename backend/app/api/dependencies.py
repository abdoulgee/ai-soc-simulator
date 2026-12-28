from typing import Annotated, cast

from fastapi import Depends, Request

from app.engine.scenario_registry import ScenarioRegistry
from app.services.ai import AiService
from app.services.correlation import CorrelationService
from app.services.evaluations import EvaluationService
from app.services.exercises import ExerciseService
from app.services.investigations import InvestigationService
from app.services.reports import ReportService
from app.services.system import SystemService
from app.services.wazuh import WazuhService


def get_system_service(request: Request) -> SystemService:
    return cast(SystemService, request.app.state.system_service)


def get_wazuh_service(request: Request) -> WazuhService:
    return cast(WazuhService, request.app.state.wazuh_service)


def get_scenario_registry(request: Request) -> ScenarioRegistry:
    return cast(ScenarioRegistry, request.app.state.scenario_registry)


def get_exercise_service(request: Request) -> ExerciseService:
    return cast(ExerciseService, request.app.state.exercise_service)


def get_correlation_service(request: Request) -> CorrelationService:
    return cast(CorrelationService, request.app.state.correlation_service)


def get_investigation_service(request: Request) -> InvestigationService:
    return cast(InvestigationService, request.app.state.investigation_service)


def get_evaluation_service(request: Request) -> EvaluationService:
    return cast(EvaluationService, request.app.state.evaluation_service)


def get_report_service(request: Request) -> ReportService:
    return cast(ReportService, request.app.state.report_service)


def get_ai_service(request: Request) -> AiService:
    return cast(AiService, request.app.state.ai_service)


SystemServiceDep = Annotated[SystemService, Depends(get_system_service)]
WazuhServiceDep = Annotated[WazuhService, Depends(get_wazuh_service)]
ScenarioRegistryDep = Annotated[ScenarioRegistry, Depends(get_scenario_registry)]
ExerciseServiceDep = Annotated[ExerciseService, Depends(get_exercise_service)]
CorrelationServiceDep = Annotated[CorrelationService, Depends(get_correlation_service)]
InvestigationServiceDep = Annotated[InvestigationService, Depends(get_investigation_service)]
EvaluationServiceDep = Annotated[EvaluationService, Depends(get_evaluation_service)]
ReportServiceDep = Annotated[ReportService, Depends(get_report_service)]
AiServiceDep = Annotated[AiService, Depends(get_ai_service)]
