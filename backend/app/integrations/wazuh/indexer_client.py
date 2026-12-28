"""Read-only client for the Wazuh Indexer API (OpenSearch, default port 9200).

Index names and field types: extensions/elasticsearch/7.x/wazuh-template.json in wazuh v4.14.12.
"""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal
from urllib.parse import quote

import httpx

from app.integrations.wazuh.errors import WazuhError, invalid_response
from app.integrations.wazuh.transport import ConnectionConfig, WazuhTransport

ALERT_INDICES = "wazuh-alerts-4.x-*"
ALERT_INDEX_NAME = re.compile(r"wazuh-alerts-4\.x-[a-z0-9][a-z0-9._-]{0,100}")

# OpenSearch's default index.max_result_window. Later pages need a narrower search.
MAX_RESULT_WINDOW = 10_000

Severity = Literal["low", "medium", "high", "critical"]
# Inclusive rule levels, using the same grouping as the Wazuh 4.x dashboard.
SEVERITY_LEVELS: dict[Severity, tuple[int, int]] = {
    "low": (0, 6),
    "medium": (7, 11),
    "high": (12, 14),
    "critical": (15, 16),
}

_LIST_FIELDS = [
    "id", "timestamp", "@timestamp", "rule.id", "rule.level", "rule.description", "rule.groups",
    "rule.mitre", "agent", "manager.name", "decoder.name", "location", "data.srcip",
]  # fmt: skip


@dataclass(frozen=True)
class AlertQuery:
    start: datetime
    end: datetime
    severity: Severity | None = None
    rule_id: str | None = None
    agent: str | None = None
    agent_id: str | None = None  # exact, unlike ``agent``
    text: str | None = None
    sort: Literal["timestamp", "level"] = "timestamp"
    order: Literal["asc", "desc"] = "desc"
    offset: int = 0
    limit: int = 50
    full_documents: bool = False


class IndexerClient:
    def __init__(self, config: ConnectionConfig) -> None:
        self._transport = WazuhTransport(config)
        self._auth = httpx.BasicAuth(config.username, config.password)

    async def aclose(self) -> None:
        await self._transport.aclose()

    async def check(self) -> bool:
        """Confirm that alerts can be searched. Returns whether any alert index exists.

        Uses the same call as alert retrieval, because a read-only user is usually not allowed
        to read cluster information.
        """
        reply = await self._search({"size": 0})
        shards = reply.get("_shards")
        if not isinstance(shards, dict):
            raise invalid_response()
        return int(shards.get("total", 0)) > 0

    async def search(self, query: AlertQuery) -> dict[str, Any]:
        return await self._search(build_search_body(query))

    async def get_alert(self, index: str, document_id: str) -> dict[str, Any] | None:
        if ALERT_INDEX_NAME.fullmatch(index) is None:
            raise ValueError("not an alert index")
        reply = await self._search(
            {"size": 1, "query": {"ids": {"values": [document_id]}}}, indices=index
        )
        hits = read_hits(reply)
        return hits[0] if hits else None

    async def _search(self, body: dict[str, Any], indices: str = ALERT_INDICES) -> dict[str, Any]:
        reply = await self._transport.request(
            "POST",
            f"/{quote(indices, safe='*')}/_search",
            auth=self._auth,
            params={"ignore_unavailable": "true"},
            body={"timeout": "15s", **body},
        )
        shards = reply.get("_shards")
        failed = shards.get("failed", 0) if isinstance(shards, dict) else 0
        if reply.get("timed_out") or failed:
            # Partial results would look like missing alerts.
            raise WazuhError(
                "query_error",
                "The Wazuh Indexer could not complete the search. Narrow it or retry.",
            )
        return reply


def read_hits(reply: dict[str, Any]) -> list[dict[str, Any]]:
    hits = reply.get("hits")
    items = hits.get("hits") if isinstance(hits, dict) else None
    if not isinstance(items, list):
        raise invalid_response()
    return items


def build_search_body(query: AlertQuery) -> dict[str, Any]:
    filters: list[dict[str, Any]] = [
        {"range": {"timestamp": {"gte": query.start.isoformat(), "lt": query.end.isoformat()}}}
    ]
    if query.rule_id:
        filters.append({"term": {"rule.id": query.rule_id}})
    if query.agent_id:
        filters.append({"term": {"agent.id": query.agent_id}})
    if query.agent:
        filters.append(
            {
                "bool": {
                    "should": [
                        {"term": {"agent.id": query.agent}},
                        _contains("agent.name", query.agent),
                    ],
                    "minimum_should_match": 1,
                }
            }
        )
    if query.text:
        filters.append(_contains("rule.description", query.text))

    field = "rule.level" if query.sort == "level" else "timestamp"
    sort: list[dict[str, Any]] = [{field: {"order": query.order}}]
    if query.sort == "level":
        sort.append({"timestamp": {"order": "desc"}})
    # Breaks ties, so that an alert cannot appear on two pages.
    sort.append({"id": {"order": "desc", "unmapped_type": "keyword"}})

    body: dict[str, Any] = {
        "from": query.offset,
        "size": query.limit,
        "track_total_hits": MAX_RESULT_WINDOW,
        "_source": _LIST_FIELDS,
        "query": {"bool": {"filter": filters}},
        "sort": sort,
        "aggs": {
            "severity": {
                "filters": {
                    "filters": {name: _level_range(name) for name in SEVERITY_LEVELS},
                }
            }
        },
    }
    if query.full_documents:
        del body["_source"]
    if query.severity:
        # Applied after the aggregation, so the severity counts still cover every level.
        body["post_filter"] = _level_range(query.severity)
    return body


def _level_range(severity: Severity) -> dict[str, Any]:
    low, high = SEVERITY_LEVELS[severity]
    return {"range": {"rule.level": {"gte": low, "lte": high}}}


def _contains(field: str, text: str) -> dict[str, Any]:
    escaped = re.sub(r"([\\*?])", r"\\\1", text)
    return {"wildcard": {field: {"value": f"*{escaped}*", "case_insensitive": True}}}
