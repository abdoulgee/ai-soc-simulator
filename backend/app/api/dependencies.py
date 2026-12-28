from typing import Annotated, cast

from fastapi import Depends, Request

from app.services.system import SystemService


def get_system_service(request: Request) -> SystemService:
    return cast(SystemService, request.app.state.system_service)


SystemServiceDep = Annotated[SystemService, Depends(get_system_service)]
