from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query
from pydantic import AwareDatetime

from app.api.dependencies import WazuhServiceDep
from app.core.exceptions import AppError
from app.integrations.wazuh.indexer_client import ALERT_INDEX_NAME, MAX_RESULT_WINDOW, AlertQuery
from app.schemas.alerts import AlertDetail, AlertPage, SeverityName
from app.schemas.wazuh import (
    Agent,
    ConnectionCheck,
    ConnectionInput,
    ConnectionKind,
    ConnectionOutput,
    ConnectionsOutput,
    EndpointInput,
    EndpointOutput,
)

router = APIRouter(prefix="/wazuh", tags=["wazuh"])


@router.get("/connections")
def list_connections(service: WazuhServiceDep) -> ConnectionsOutput:
    return service.connections()


@router.put("/connections/{kind}")
def save_connection(
    kind: ConnectionKind, data: ConnectionInput, service: WazuhServiceDep
) -> ConnectionOutput:
    return service.save(kind, data)


@router.delete("/connections/{kind}", status_code=204)
def delete_connection(kind: ConnectionKind, service: WazuhServiceDep) -> None:
    service.delete(kind)


@router.post("/connections/{kind}/test")
async def test_connection(kind: ConnectionKind, service: WazuhServiceDep) -> ConnectionCheck:
    """Check the saved details. A failed check is a normal result, not an HTTP error."""
    return await service.check(kind)


@router.get("/agents")
async def list_agents(service: WazuhServiceDep) -> list[Agent]:
    return await service.agents()


@router.get("/endpoint")
def get_endpoint(service: WazuhServiceDep) -> EndpointOutput:
    """The agent that monitors this computer. Local exercises may only act there."""
    return EndpointOutput(chosen=service.local_endpoint())


@router.put("/endpoint")
async def choose_endpoint(data: EndpointInput, service: WazuhServiceDep) -> EndpointOutput:
    return EndpointOutput(chosen=await service.choose_endpoint(data.agent_id))


@router.get("/alerts")
async def list_alerts(
    service: WazuhServiceDep,
    start: AwareDatetime,
    end: AwareDatetime,
    severity: SeverityName | None = None,
    rule_id: Annotated[str | None, Query(pattern=r"^\d{1,10}$")] = None,
    agent: Annotated[str | None, Query(max_length=128)] = None,
    text: Annotated[str | None, Query(max_length=200)] = None,
    sort: Literal["timestamp", "level"] = "timestamp",
    order: Literal["asc", "desc"] = "desc",
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> AlertPage:
    if start >= end:
        raise AppError("invalid_range", "The start time must be before the end time.", 422)
    if offset + limit > MAX_RESULT_WINDOW:
        raise AppError(
            "window_exceeded",
            f"Only the first {MAX_RESULT_WINDOW:,} alerts can be paged. Narrow the search.",
            422,
        )
    return await service.alerts(
        AlertQuery(
            start=_utc(start), end=_utc(end), severity=severity, rule_id=rule_id,
            agent=agent, text=text, sort=sort, order=order, offset=offset, limit=limit,
        )
    )  # fmt: skip


@router.get("/alerts/{index}/{document_id}")
async def get_alert(
    service: WazuhServiceDep,
    index: Annotated[str, Path(pattern=f"^{ALERT_INDEX_NAME.pattern}$")],
    document_id: Annotated[str, Path(max_length=512)],
) -> AlertDetail:
    return await service.alert(index, document_id)


def _utc(value: datetime) -> datetime:
    return value.astimezone(UTC)
