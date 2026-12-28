from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.responses import JSONResponse

from app.integrations.wazuh.normalizer import normalise, normalise_detail
from tests.fake_wazuh import INDEX, Certificates, FakeWazuh, make_alert
from tests.test_wazuh_connections import details, save

URL = "/api/v1/wazuh/alerts"
NOW = datetime(2026, 1, 1, 12, tzinfo=UTC)
RANGE = {"start": "2026-01-01T00:00:00Z", "end": "2026-01-01T12:00:01Z"}


@pytest.fixture
def alerts(client: TestClient, fake: FakeWazuh, certificates: Certificates) -> TestClient:
    save(client, "indexer", details(fake.port, certificates))
    # Levels 0 to 15, one per minute, newest first.
    fake.documents = [make_alert(n, NOW - timedelta(minutes=n), n) for n in range(16)]
    return client


def get(client: TestClient, **params: Any) -> dict[str, Any]:
    response = client.get(URL, params=RANGE | params)
    assert response.status_code == 200, response.text
    return dict(response.json())


def numbers(page: dict[str, Any]) -> list[int]:
    return [int(item["document_id"].removeprefix("doc-")) for item in page["items"]]


def test_newest_first_with_severity_counts(alerts: TestClient) -> None:
    page = get(alerts)
    assert numbers(page) == list(range(16))
    assert (page["total"], page["total_is_exact"]) == (16, True)
    assert page["severity_counts"] == {"low": 7, "medium": 5, "high": 3, "critical": 1}


def test_pages_do_not_overlap(alerts: TestClient) -> None:
    pages = [numbers(get(alerts, offset=o, limit=6)) for o in (0, 6, 12)]
    assert [n for page in pages for n in page] == list(range(16))


def test_filters(alerts: TestClient) -> None:
    high = get(alerts, severity="high")
    assert numbers(high) == [12, 13, 14]
    assert high["severity_counts"]["low"] == 7  # counts ignore the severity filter
    assert numbers(get(alerts, rule_id="5703")) == [3]
    assert numbers(get(alerts, agent="001")) == list(range(0, 16, 2))
    assert numbers(get(alerts, agent="HOST-2")) == list(range(1, 16, 2))
    assert numbers(get(alerts, text="ALERT 7,")) == [7]
    assert numbers(get(alerts, start="2026-01-01T11:58:00Z")) == [0, 1, 2]


def test_wildcards_in_searches_are_literal(alerts: TestClient) -> None:
    assert numbers(get(alerts, text="*")) == []
    assert numbers(get(alerts, text="alert ?")) == []


def test_sort_by_level(alerts: TestClient) -> None:
    assert numbers(get(alerts, sort="level", limit=3)) == [15, 14, 13]
    assert numbers(get(alerts, sort="level", order="asc", limit=3)) == [0, 1, 2]


def test_queries_are_bounded(alerts: TestClient, fake: FakeWazuh) -> None:
    for params in (
        {"limit": 101}, {"offset": -1}, {"offset": 9_990, "limit": 50}, {"rule_id": "1 or 1"},
        {"severity": "all"}, {"start": "2026-01-02T00:00:00Z"}, {"start": "2026-01-01T00:00:00"},
    ):  # fmt: skip
        assert alerts.get(URL, params=RANGE | params).status_code == 422, params
    assert fake.searches == []


def test_detail_keeps_the_original_document(alerts: TestClient, fake: FakeWazuh) -> None:
    body = alerts.get(f"{URL}/{INDEX}/doc-3").json()
    assert body["origin"] == "wazuh"
    assert body["raw"] == fake.documents[3]["_source"]
    assert body["full_log"] == "TEST FIXTURE: not real telemetry"
    assert alerts.get(f"{URL}/{INDEX}/missing").status_code == 404


@pytest.mark.parametrize("index", ["wazuh-alerts-4.x-*", ".opendistro_security", "a,b", "_all"])
def test_other_indices_cannot_be_read(alerts: TestClient, fake: FakeWazuh, index: str) -> None:
    assert alerts.get(f"{URL}/{index}/doc-3").status_code == 422
    assert fake.requests == []


def test_alerts_need_a_connection(client: TestClient) -> None:
    response = client.get(URL, params=RANGE)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "not_configured"


def test_no_indices_is_an_empty_page(alerts: TestClient, fake: FakeWazuh) -> None:
    fake.has_indices, fake.documents = False, []
    page = get(alerts)
    assert (page["items"], page["total"]) == ([], 0)


def test_query_failures_update_the_status_and_success_clears_it(
    alerts: TestClient, fake: FakeWazuh
) -> None:
    def state() -> str:
        info = alerts.get("/api/v1/system/info").json()
        return str(info["integrations"]["wazuh_indexer"]["state"])

    fake.replies["/wazuh-alerts"] = JSONResponse({}, 403)
    response = alerts.get(URL, params=RANGE)
    assert (response.status_code, response.json()["error"]["code"]) == (502, "permission_denied")
    assert state() == "check_failed"
    fake.replies.clear()
    get(alerts)
    assert state() == "check_passed"


@pytest.mark.parametrize(
    "reply",
    [
        {"timed_out": True, "_shards": {"total": 1, "failed": 0}, "hits": {"hits": []}},
        {"timed_out": False, "_shards": {"total": 2, "failed": 1}, "hits": {"hits": []}},
    ],
)
def test_partial_results_are_an_error(
    alerts: TestClient, fake: FakeWazuh, reply: dict[str, Any]
) -> None:
    fake.replies["/wazuh-alerts"] = JSONResponse(reply)
    response = alerts.get(URL, params=RANGE)
    assert response.json()["error"]["code"] == "query_error"


def test_unexpected_reply_is_reported(alerts: TestClient, fake: FakeWazuh) -> None:
    fake.replies["/wazuh-alerts"] = JSONResponse({"hello": "world"})
    assert alerts.get(URL, params=RANGE).json()["error"]["code"] == "invalid_response"


def test_oversized_reply_is_cut_off(
    alerts: TestClient, fake: FakeWazuh, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.integrations.wazuh.transport.MAX_RESPONSE_BYTES", 500)
    assert alerts.get(URL, params=RANGE).json()["error"]["code"] == "response_too_large"


# Normalisation.


def test_normalise_full_alert() -> None:
    alert = normalise(make_alert(1, NOW, 12))
    assert alert is not None
    assert alert.alert_id == "1700000000.000001"
    assert alert.timestamp == NOW
    assert (alert.rule.id, alert.rule.level, alert.severity) == ("5712", 12, "high")
    assert (alert.rule.mitre_ids, alert.rule.mitre_tactics) == (["T1110"], ["Credential Access"])
    assert (alert.agent.id, alert.agent.name) == ("002", "test-host-2")
    assert (alert.source_ip, alert.decoder) == ("192.0.2.99", "sshd")


def test_missing_and_malformed_fields_stay_empty() -> None:
    for source in ({}, None, {"rule": "x", "agent": [], "timestamp": "yesterday", "data": 1},
                   {"rule": {"level": "high", "groups": None, "mitre": []}}):  # fmt: skip
        alert = normalise({"_index": INDEX, "_id": "a", "_source": source})
        assert alert is not None
        assert alert.timestamp is alert.severity is alert.rule.level is alert.agent.name is None
        assert alert.rule.groups == alert.rule.mitre_ids == []


def test_scalars_and_time_zones_are_accepted() -> None:
    hit = make_alert(1, NOW, 1, timestamp="2026-01-01T14:00:00.000+0200")
    hit["_source"]["rule"] = {"id": 5710, "level": "7", "groups": "sshd"}
    alert = normalise(hit)
    assert alert is not None
    assert alert.timestamp == NOW
    assert (alert.rule.id, alert.rule.level, alert.rule.groups) == ("5710", 7, ["sshd"])


def test_documents_without_identity_are_skipped() -> None:
    assert normalise({"_source": {}}) is None
    assert normalise_detail({"_index": INDEX, "_source": {}}) is None
