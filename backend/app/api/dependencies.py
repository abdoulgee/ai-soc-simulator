from typing import Annotated, cast

from fastapi import Depends, Request

from app.engine.scenario_registry import ScenarioRegistry
from app.services.system import SystemService
from app.services.wazuh import WazuhService


def get_system_service(request: Request) -> SystemService:
    return cast(SystemService, request.app.state.system_service)


def get_wazuh_service(request: Request) -> WazuhService:
    return cast(WazuhService, request.app.state.wazuh_service)


def get_scenario_registry(request: Request) -> ScenarioRegistry:
    return cast(ScenarioRegistry, request.app.state.scenario_registry)


SystemServiceDep = Annotated[SystemService, Depends(get_system_service)]
WazuhServiceDep = Annotated[WazuhService, Depends(get_wazuh_service)]
ScenarioRegistryDep = Annotated[ScenarioRegistry, Depends(get_scenario_registry)]
