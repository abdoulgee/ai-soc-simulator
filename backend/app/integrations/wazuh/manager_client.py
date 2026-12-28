"""Read-only client for the Wazuh Manager API (default port 55000).

Contract: api/api/spec/spec.yaml in wazuh/wazuh v4.14.12.
"""

from typing import Any

import httpx

from app.integrations.wazuh.errors import invalid_response
from app.integrations.wazuh.transport import ConnectionConfig, WazuhTransport
from app.integrations.wazuh.version import require_supported

AGENT_PAGE = 500  # the API's default page size
MAX_AGENTS = 5_000


class ManagerClient:
    def __init__(self, config: ConnectionConfig) -> None:
        self._transport = WazuhTransport(config)
        self._login = httpx.BasicAuth(config.username, config.password)
        self._token: str | None = None

    async def aclose(self) -> None:
        await self._transport.aclose()

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if self._token is None:
            reply = await self._transport.request(
                "POST", "/security/user/authenticate", auth=self._login
            )
            token = _data(reply).get("token")
            if not isinstance(token, str):
                raise invalid_response()
            self._token = token
        reply = await self._transport.request(
            "GET", path, headers={"Authorization": f"Bearer {self._token}"}, params=params
        )
        return _data(reply)

    async def check(self) -> str:
        """Log in, check the version and confirm agents can be read. Returns the version."""
        version = require_supported((await self._get("/")).get("api_version"))
        await self._get("/agents", {"limit": 1, "select": "id"})
        return version

    async def agents(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        while len(found) < MAX_AGENTS:
            data = await self._get(
                "/agents",
                {"select": "id,name,ip,status", "limit": AGENT_PAGE, "offset": len(found)},
            )
            items = data.get("affected_items")
            if not isinstance(items, list):
                raise invalid_response()
            found += [item for item in items if isinstance(item, dict)]
            if len(items) < AGENT_PAGE:
                break
        return found


def _data(reply: dict[str, Any]) -> dict[str, Any]:
    data = reply.get("data")
    if not isinstance(data, dict):
        raise invalid_response()
    return data
