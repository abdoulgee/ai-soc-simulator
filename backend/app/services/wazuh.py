"""Wazuh connection settings, connection checks and alert retrieval."""

import socket
from collections.abc import Awaitable, Callable
from typing import Any, cast

from starlette.concurrency import run_in_threadpool

from app.core.exceptions import AppError
from app.core.secrets import SecretStore
from app.database.database import Database
from app.database.models import WazuhConnection, utc_now
from app.database.repositories.audit import AuditRepository
from app.database.repositories.settings import SettingsRepository
from app.database.repositories.wazuh import WazuhConnectionRepository
from app.integrations.wazuh.errors import WazuhError, invalid_response
from app.integrations.wazuh.indexer_client import AlertQuery, IndexerClient, read_hits
from app.integrations.wazuh.manager_client import ManagerClient
from app.integrations.wazuh.normalizer import normalise, normalise_detail
from app.integrations.wazuh.transport import ConnectionConfig, TlsMode
from app.schemas.alerts import AlertDetail, AlertPage, SeverityCounts
from app.schemas.wazuh import (
    Agent,
    ConnectionCheck,
    ConnectionInput,
    ConnectionKind,
    ConnectionOutput,
    ConnectionsOutput,
    LocalEndpoint,
    certificate_fingerprint,
)

# The Wazuh agent on this computer, as {"id", "name"}.
LOCAL_AGENT = "wazuh.local_agent"


def _secret_name(kind: ConnectionKind) -> str:
    return f"wazuh.{kind}.password"


class WazuhService:
    def __init__(self, database: Database, secrets: SecretStore) -> None:
        self._database = database
        self._secrets = secrets

    # Connection settings. These methods block, so call them from a worker thread.

    def connections(self) -> ConnectionsOutput:
        with self._database.session() as session:
            repository = WazuhConnectionRepository(session)
            manager, indexer = repository.get("manager"), repository.get("indexer")
            return ConnectionsOutput(
                manager=self._output(manager) if manager else None,
                indexer=self._output(indexer) if indexer else None,
                secret_storage=self._secrets.kind,
            )

    def checks(self) -> dict[ConnectionKind, ConnectionCheck]:
        """Last known check results, without touching the secret store or the network."""
        with self._database.session() as session:
            repository = WazuhConnectionRepository(session)
            return {
                "manager": _check(repository.get("manager")),
                "indexer": _check(repository.get("indexer")),
            }

    def save(self, kind: ConnectionKind, data: ConnectionInput) -> ConnectionOutput:
        with self._database.session() as session:
            repository = WazuhConnectionRepository(session)
            connection = repository.get(kind)
            if data.password is None:
                if connection is None:
                    raise AppError("password_required", "Enter the password.", 422)
                if (connection.host, connection.port) != (data.host, data.port):
                    # A saved password must not be sent to a server it was not entered for.
                    raise AppError(
                        "password_required", "Enter the password again for the new address.", 422
                    )

            certificate = data.certificate_pem
            if data.tls_mode in ("custom_ca", "pinned") and certificate is None:
                certificate = connection.certificate_pem if connection else None
                if certificate is None:
                    raise AppError("certificate_required", "Choose a certificate file.", 422)

            if kind == "manager" and (
                connection is None or (connection.host, connection.port) != (data.host, data.port)
            ):
                # Agent IDs of one Manager mean nothing on another.
                SettingsRepository(session).set(LOCAL_AGENT, None)
            if connection is None:
                connection = WazuhConnection(kind=kind)
                repository.add(connection)
            connection.host, connection.port = data.host, data.port
            connection.username = data.username
            connection.tls_mode = data.tls_mode
            connection.certificate_pem = certificate
            # Earlier results say nothing about the new details.
            connection.last_checked_at = connection.last_success_at = None
            connection.last_error_code = connection.last_message = None
            connection.detected_version = None
            session.flush()

            AuditRepository(session).record(
                "wazuh.connection.saved", kind=kind, host=data.host, port=data.port,
                tls_mode=data.tls_mode,
            )  # fmt: skip
            # Last, so that a failing secret store rolls the database change back.
            if data.password is not None:
                self._secrets.set(_secret_name(kind), data.password.get_secret_value())
            return self._output(connection)

    def delete(self, kind: ConnectionKind) -> None:
        with self._database.session() as session:
            repository = WazuhConnectionRepository(session)
            repository.delete(self._require(repository, kind))
            if kind == "manager":
                SettingsRepository(session).set(LOCAL_AGENT, None)
            AuditRepository(session).record("wazuh.connection.deleted", kind=kind)
            session.flush()
            self._secrets.delete(_secret_name(kind))

    # Calls to Wazuh.

    async def check(self, kind: ConnectionKind) -> ConnectionCheck:
        config = await run_in_threadpool(self._config, kind)
        version: str | None = None
        message = "Alerts can be read."
        failure: WazuhError | None = None
        try:
            if kind == "manager":
                manager = ManagerClient(config)
                try:
                    version = await manager.check()
                finally:
                    await manager.aclose()
                message = f"Connected to Wazuh {version}."
            else:
                indexer = IndexerClient(config)
                try:
                    if not await indexer.check():
                        message = (
                            "Connected, but there are no Wazuh 4.x alert indices yet. They "
                            "appear after the first alert. Wazuh 5 is not supported."
                        )
                finally:
                    await indexer.aclose()
        except WazuhError as error:
            failure = error
        return await run_in_threadpool(self._record, kind, config, failure, message, version, True)

    async def alerts(self, query: AlertQuery) -> AlertPage:
        reply = await self._query_indexer(lambda client: client.search(query))
        hits = read_hits(reply)
        try:
            total = reply["hits"]["total"]
            buckets = reply["aggregations"]["severity"]["buckets"]
            counts = SeverityCounts(**{name: b["doc_count"] for name, b in buckets.items()})
            return AlertPage(
                items=[alert for hit in hits if (alert := normalise(hit)) is not None],
                offset=query.offset,
                limit=query.limit,
                total=total["value"],
                total_is_exact=total["relation"] == "eq",
                severity_counts=counts,
            )
        except (KeyError, TypeError, AttributeError) as error:
            # Searching a pattern that matches no index returns no aggregations.
            if not hits and "aggregations" not in reply:
                return AlertPage(
                    items=[], offset=query.offset, limit=query.limit, total=0, total_is_exact=True,
                    severity_counts=SeverityCounts(low=0, medium=0, high=0, critical=0),
                )  # fmt: skip
            raise invalid_response() from error

    async def alert_documents(self, query: AlertQuery) -> list[dict[str, Any]]:
        """Matching alerts exactly as the Indexer stores them."""
        return read_hits(await self._query_indexer(lambda client: client.search(query)))

    async def alert(self, index: str, document_id: str) -> AlertDetail:
        hit = await self._query_indexer(lambda client: client.get_alert(index, document_id))
        detail = normalise_detail(hit) if hit else None
        if detail is None:
            raise AppError("not_found", "This alert no longer exists in the Wazuh Indexer.", 404)
        return detail

    # The computer that the application runs on.

    async def agents(self) -> list[Agent]:
        config = await run_in_threadpool(self._config, "manager")
        client = ManagerClient(config)
        try:
            items = await client.agents()
        finally:
            await client.aclose()
        host = _short(socket.gethostname())
        agents = []
        for item in items:
            agent_id, name = item.get("id"), item.get("name")
            if isinstance(agent_id, str) and isinstance(name, str):
                ip, status = item.get("ip"), item.get("status")
                agents.append(
                    Agent(
                        id=agent_id,
                        name=name,
                        ip=ip if isinstance(ip, str) else None,
                        status=status if isinstance(status, str) else "unknown",
                        has_local_name=_short(name) == host,
                    )
                )
        return agents

    def local_endpoint(self) -> LocalEndpoint | None:
        with self._database.session() as session:
            saved = SettingsRepository(session).get(LOCAL_AGENT)
            return LocalEndpoint(**saved) if saved else None

    async def choose_endpoint(self, agent_id: str) -> LocalEndpoint:
        agent = next((a for a in await self.agents() if a.id == agent_id), None)
        if agent is None:
            raise AppError("not_found", "This agent does not exist in your Wazuh Manager.", 404)
        endpoint = LocalEndpoint(id=agent.id, name=agent.name)
        await run_in_threadpool(self._save_endpoint, endpoint)
        return endpoint

    def _save_endpoint(self, endpoint: LocalEndpoint) -> None:
        with self._database.session() as session:
            SettingsRepository(session).set(LOCAL_AGENT, endpoint.model_dump())
            AuditRepository(session).record("wazuh.endpoint.chosen", agent=endpoint.id)

    async def require_active_endpoint(self) -> LocalEndpoint:
        """The chosen agent, after confirming that it is the same one and that it is connected."""
        endpoint = await run_in_threadpool(self.local_endpoint)
        if endpoint is None:
            raise AppError(
                "endpoint_not_chosen",
                "Choose the Wazuh agent of this computer under Integrations first.",
                409,
            )
        agent = next((a for a in await self.agents() if a.id == endpoint.id), None)
        if agent is None or agent.name != endpoint.name:
            raise AppError(
                "endpoint_changed",
                "The chosen agent no longer exists in Wazuh. Choose it again under Integrations.",
                409,
            )
        if agent.status != "active":
            raise AppError(
                "endpoint_not_active",
                f"The Wazuh agent {agent.name} is not active, so nothing would be recorded.",
                409,
            )
        return endpoint

    async def _query_indexer[T](self, call: Callable[[IndexerClient], Awaitable[T]]) -> T:
        config = await run_in_threadpool(self._config, "indexer")
        client = IndexerClient(config)
        try:
            result = await call(client)
        except WazuhError as error:
            if error.code not in ("query_error", "response_too_large"):
                await run_in_threadpool(self._record, "indexer", config, error, "", None, False)
            raise
        finally:
            await client.aclose()
        await run_in_threadpool(self._clear_failure, config)
        return result

    # Helpers.

    @staticmethod
    def _require(repository: WazuhConnectionRepository, kind: ConnectionKind) -> WazuhConnection:
        connection = repository.get(kind)
        if connection is None:
            raise AppError(
                "not_configured", f"The Wazuh {kind.capitalize()} is not connected yet.", 409
            )
        return connection

    def _config(self, kind: ConnectionKind) -> ConnectionConfig:
        with self._database.session() as session:
            connection = self._require(WazuhConnectionRepository(session), kind)
            password = self._secrets.get(_secret_name(kind))
            if password is None:
                raise AppError(
                    "password_required", "The saved password is missing. Enter it again.", 409
                )
            return ConnectionConfig(
                host=connection.host,
                port=connection.port,
                username=connection.username,
                password=password,
                tls_mode=cast(TlsMode, connection.tls_mode),
                certificate_pem=connection.certificate_pem,
            )

    def _clear_failure(self, config: ConnectionConfig) -> None:
        """A working query proves that an earlier failure is over."""
        if self.checks()["indexer"].state == "check_failed":
            self._record("indexer", config, None, "Alerts can be read.", None, False)

    def _record(
        self,
        kind: ConnectionKind,
        config: ConnectionConfig,
        failure: WazuhError | None,
        message: str,
        version: str | None,
        audit: bool,
    ) -> ConnectionCheck:
        now = utc_now()
        result = ConnectionCheck(
            state="check_failed" if failure else "check_passed",
            checked_at=now,
            last_success_at=None if failure else now,
            error_code=failure.code if failure else None,
            message=failure.message if failure else message,
            version=version,
        )
        with self._database.session() as session:
            connection = WazuhConnectionRepository(session).get(kind)
            if audit:
                AuditRepository(session).record(
                    "wazuh.connection.checked", kind=kind, host=config.host,
                    result=result.error_code or "ok",
                )  # fmt: skip
            # The details may have changed while the check was running.
            if connection is None or (
                connection.host, connection.port, connection.username, connection.tls_mode,
                connection.certificate_pem,
            ) != (
                config.host, config.port, config.username, config.tls_mode, config.certificate_pem,
            ):  # fmt: skip
                return result
            connection.last_checked_at = now
            connection.last_error_code = result.error_code
            connection.last_message = result.message
            if failure is None:
                connection.last_success_at = now
                connection.detected_version = version
            session.flush()
            return _check(connection)

    def _output(self, connection: WazuhConnection) -> ConnectionOutput:
        kind = cast(ConnectionKind, connection.kind)
        pem = connection.certificate_pem
        return ConnectionOutput(
            kind=kind,
            host=connection.host,
            port=connection.port,
            username=connection.username,
            has_password=self._secrets.get(_secret_name(kind)) is not None,
            tls_mode=cast(TlsMode, connection.tls_mode),
            certificate_fingerprint=certificate_fingerprint(pem) if pem else None,
            check=_check(connection),
        )


def _short(host: str) -> str:
    return host.split(".")[0].lower()


def _check(connection: WazuhConnection | None) -> ConnectionCheck:
    if connection is None:
        return ConnectionCheck(state="not_configured")
    if connection.last_checked_at is None:
        return ConnectionCheck(state="not_checked")
    return ConnectionCheck(
        state="check_failed" if connection.last_error_code else "check_passed",
        checked_at=connection.last_checked_at,
        last_success_at=connection.last_success_at,
        error_code=connection.last_error_code,
        message=connection.last_message,
        version=connection.detected_version,
    )
