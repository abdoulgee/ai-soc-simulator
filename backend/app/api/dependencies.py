from typing import Annotated, cast

from fastapi import Depends, Request

from app.services.system import SystemService
from app.services.wazuh import WazuhService


def get_system_service(request: Request) -> SystemService:
    return cast(SystemService, request.app.state.system_service)


def get_wazuh_service(request: Request) -> WazuhService:
    return cast(WazuhService, request.app.state.wazuh_service)


SystemServiceDep = Annotated[SystemService, Depends(get_system_service)]
WazuhServiceDep = Annotated[WazuhService, Depends(get_wazuh_service)]
