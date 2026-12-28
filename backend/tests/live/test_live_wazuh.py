"""Read-only checks against a real Wazuh 4.x installation. Skipped unless configured.

See docs/wazuh.md for the environment variables.
"""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.integrations.wazuh.indexer_client import AlertQuery, IndexerClient, read_hits
from app.integrations.wazuh.manager_client import ManagerClient
from app.integrations.wazuh.normalizer import normalise
from app.integrations.wazuh.transport import ConnectionConfig

# Read at import time, because an automatic fixture clears SOCSIM_* for the other tests.
ENVIRONMENT = dict(os.environ)

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif("SOCSIM_LIVE_HOST" not in ENVIRONMENT, reason="no live Wazuh configured"),
]


def config(kind: str, port: int) -> ConnectionConfig:
    certificate = ENVIRONMENT.get(f"SOCSIM_LIVE_{kind}_CERT")
    return ConnectionConfig(
        host=ENVIRONMENT["SOCSIM_LIVE_HOST"],
        port=int(ENVIRONMENT.get(f"SOCSIM_LIVE_{kind}_PORT", port)),
        username=ENVIRONMENT[f"SOCSIM_LIVE_{kind}_USER"],
        password=ENVIRONMENT[f"SOCSIM_LIVE_{kind}_PASSWORD"],
        tls_mode="pinned" if certificate else "system",
        certificate_pem=Path(certificate).read_text() if certificate else None,
    )


def test_manager() -> None:
    import asyncio

    async def run() -> str:
        client = ManagerClient(config("MANAGER", 55000))
        try:
            return await client.check()
        finally:
            await client.aclose()

    assert asyncio.run(run()).startswith("4.")


def test_indexer_alerts() -> None:
    import asyncio

    async def run() -> None:
        client = IndexerClient(config("INDEXER", 9200))
        try:
            assert await client.check(), "no alert indices"
            now = datetime.now(UTC)
            reply = await client.search(AlertQuery(start=now - timedelta(days=7), end=now, limit=5))
            hits = read_hits(reply)
            assert hits, "no alerts in the last 7 days"
            for hit in hits:
                alert = normalise(hit)
                assert alert is not None
                assert alert.timestamp and alert.rule.id and alert.severity and alert.agent.id
                detail = await client.get_alert(alert.index, alert.document_id)
                assert detail is not None
                assert detail["_id"] == alert.document_id
        finally:
            await client.aclose()

    asyncio.run(run())
