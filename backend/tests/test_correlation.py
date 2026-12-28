"""Relating Wazuh alerts to exercises. The alerts come from the fake Wazuh server."""

import json
import socket
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.responses import JSONResponse

from app.core.config import Settings
from app.engine.correlation import Activity, Expectation, Match, correlate
from app.integrations.wazuh.normalizer import normalise
from app.main import create_app
from tests.conftest import BASE_URL
from tests.fake_wazuh import Certificates, FakeWazuh, make_alert
from tests.test_exercises import FILES, URL, Recorder, create, finish, post, set_delays
from tests.test_scenarios import NATIVE, SYNTHETIC
from tests.test_wazuh_connections import check, details, save

NOW = datetime(2026, 1, 1, 12, tzinfo=UTC)
EXPECTED = Expectation(
    agent_id="001",
    start=NOW,
    end=NOW + timedelta(minutes=5),
    rule_ids=frozenset({"5710", "554"}),
    activities=[
        Activity(NOW + timedelta(seconds=3), ("training-admin",)),
        Activity(NOW + timedelta(seconds=60), ("/data/training-report.txt",)),
    ],
)
AGENT = {"id": "001", "name": "test-host-1"}


def ssh_log(user: str) -> str:
    return f"Jan 01 12:00:00 host sshd[1]: Invalid user {user} from 127.0.0.1 port 4000"


def alert(seconds: float, rule: str = "5710", **changes: Any) -> dict[str, Any]:
    source = {"agent": AGENT, "rule": {"id": rule, "level": 5, "description": "test"}}
    return make_alert(1, NOW + timedelta(seconds=seconds), 5, **(source | changes))


def assess(document: dict[str, Any]) -> Match | None:
    normalised = normalise(document)
    assert normalised is not None
    return correlate(normalised, document["_source"], EXPECTED)


@pytest.mark.parametrize(
    ("document", "confidence"),
    [
        (alert(5, full_log=ssh_log("training-admin")), "high"),
        (alert(5, data={"srcuser": "training-admin"}), "high"),
        (alert(5, "2502", full_log=ssh_log("training-admin")), "medium"),
        (alert(5, full_log=ssh_log("somebody")), "low"),
        (alert(61, "554", syscheck={"path": "/data/training-report.txt"}), "high"),
        # Arriving during the exercise is not enough.
        (alert(5, "1002", full_log="unrelated"), None),
        # Names must match completely.
        (alert(5, "1002", full_log=ssh_log("training-admin2")), None),
        (alert(5, "1002", full_log=ssh_log("x-training-admin")), None),
        (alert(61, "1002", syscheck={"path": "/data/training-report.txt.bak-1"}), None),
        (alert(5, "1002", full_log="Denied training-admin."), "medium"),
        # The file was not touched yet, so only the rule fits.
        (alert(30, "554", syscheck={"path": "/data/training-report.txt"}), "low"),
        # Another computer, or outside the time window.
        (alert(5, full_log=ssh_log("training-admin"), agent={"id": "002"}), None),
        (alert(5, full_log=ssh_log("training-admin"), agent=None), None),
        (alert(-10, full_log=ssh_log("training-admin")), None),
        (alert(300, full_log=ssh_log("training-admin")), None),
        (alert(5, full_log=ssh_log("training-admin"), timestamp=None), None),
    ],
)
def test_rules(document: dict[str, Any], confidence: str | None) -> None:
    match = assess(document)
    assert (match.confidence if match else None) == confidence


def test_reasons_explain_the_confidence() -> None:
    match = assess(alert(5, full_log=ssh_log("somebody")))
    assert match == Match("low", ("same_endpoint", "in_time_window", "rule_fits"))


# Through the API.


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


@pytest.fixture
def client(
    settings: Settings, recorder: Recorder, fake: FakeWazuh, certificates: Certificates
) -> Iterator[TestClient]:
    app = create_app(settings, recorder.catalogue(settings))
    with TestClient(app, base_url=BASE_URL, raise_server_exceptions=False) as client:
        set_delays(client, 0)
        for kind in ("manager", "indexer"):
            save(client, kind, details(fake.port, certificates))
            check(client, kind)
        yield client


ENDPOINT = "/api/v1/wazuh/endpoint"


def choose(client: TestClient, agent: str = "001") -> None:
    response = client.put(ENDPOINT, json={"agent_id": agent})
    assert response.status_code == 200, response.text


def run(client: TestClient, scenario: str = NATIVE) -> dict[str, Any]:
    exercise = create(client, scenario, source=None if scenario == SYNTHETIC else "wazuh")
    post(client, f"{exercise}/start", {"confirm_local_activity": True})
    return finish(client, exercise)


def add(fake: FakeWazuh, number: int, user: str, rule: str = "5710", offset: float = 0) -> None:
    when = datetime.now(UTC) + timedelta(seconds=offset)
    document = make_alert(
        number, when, 5, agent=AGENT, full_log=ssh_log(user),
        rule={"id": rule, "level": 5, "description": "test"},
    )  # fmt: skip
    document["_source"]["timestamp"] = when.isoformat()
    fake.documents.append(document)


def start_error(client: TestClient) -> str:
    exercise = create(client, NATIVE, source="wazuh")
    body = post(client, f"{exercise}/start", {"confirm_local_activity": True}, 409)
    return str(body["error"]["code"])


def test_agents_and_choice(
    client: TestClient, fake: FakeWazuh, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(socket, "gethostname", lambda: "TEST-host-1.example.test")
    agents = client.get("/api/v1/wazuh/agents").json()
    assert [(a["id"], a["status"], a["has_local_name"]) for a in agents] == [
        ("000", "active", False), ("001", "active", True), ("002", "disconnected", False),
    ]  # fmt: skip
    assert client.get(ENDPOINT).json() == {"chosen": None}
    choose(client)
    assert client.get(ENDPOINT).json() == {"chosen": {"id": "001", "name": "test-host-1"}}
    assert client.put(ENDPOINT, json={"agent_id": "999"}).status_code == 404
    assert client.put(ENDPOINT, json={"agent_id": "1;2"}).status_code == 422


def test_all_agent_pages_are_read(client: TestClient, fake: FakeWazuh) -> None:
    fake.agents = [{"id": f"{n:03}", "name": f"h{n}", "status": "active"} for n in range(1_050)]
    assert len(client.get("/api/v1/wazuh/agents").json()) == 1_050


def test_choice_belongs_to_one_manager(
    client: TestClient, fake: FakeWazuh, certificates: Certificates
) -> None:
    choose(client)
    save(client, "manager", details(fake.port, certificates))
    assert client.get(ENDPOINT).json()["chosen"] is not None
    save(client, "manager", details(fake.port, certificates, host="localhost"))
    assert client.get(ENDPOINT).json() == {"chosen": None}
    save(client, "manager", details(fake.port, certificates))
    choose(client)
    client.delete("/api/v1/wazuh/connections/manager")
    assert client.get(ENDPOINT).json() == {"chosen": None}


def test_local_exercise_needs_the_right_active_agent(
    client: TestClient, fake: FakeWazuh, recorder: Recorder
) -> None:
    assert start_error(client) == "endpoint_not_chosen"
    choose(client, "002")
    assert start_error(client) == "endpoint_not_active"
    choose(client)
    fake.agents[1]["name"] = "another-computer"
    assert start_error(client) == "endpoint_changed"
    fake.replies["/agents"] = JSONResponse({}, 403)
    exercise = create(client, NATIVE, source="wazuh")
    post(client, f"{exercise}/start", {"confirm_local_activity": True}, 502)
    assert recorder.ran == []


def test_alerts_are_found_and_copied_unchanged(
    client: TestClient, fake: FakeWazuh, settings: Settings
) -> None:
    choose(client)
    add(fake, 1, "training-admin", offset=-60)  # before the exercise
    exercise = run(client)
    add(fake, 2, "training-admin")
    add(fake, 3, "someone-else")
    add(fake, 4, "someone-else", rule="1002")
    url = f"{exercise['id']}/alerts"

    before = client.get(f"{URL}/{url}").json()
    assert (before["items"], before["checked_at"], before["is_open"]) == ([], None, True)

    body = post(client, f"{url}/refresh")
    found = {i["alert"]["document_id"]: i["confidence"] for i in body["items"]}
    assert found == {"doc-2": "high", "doc-3": "low"}
    assert (body["agent_id"], body["is_complete"]) == ("001", True)
    assert body["checked_at"] is not None
    assert body["items"][0]["alert"]["raw"] == fake.documents[1]["_source"]
    assert body["items"][0]["alert"]["origin"] == "wazuh"

    # The copies stay when Wazuh deletes the alerts, and searching again adds no duplicates.
    fake.documents.pop()
    assert post(client, f"{url}/refresh")["items"] == body["items"]
    fake.documents.clear()
    assert post(client, f"{url}/refresh")["items"] == body["items"]
    assert client.get(f"{URL}/{url}").json()["items"] == body["items"]


def test_ground_truth_is_not_in_the_answer(client: TestClient, fake: FakeWazuh) -> None:
    choose(client)
    exercise = run(client)
    add(fake, 1, "training-admin")
    text = json.dumps(post(client, f"{exercise['id']}/alerts/refresh"))
    for secret in ("rule_ids", "failed-logins", "correlated-attack", "5712", "rubric"):
        assert secret not in text


def test_window_ends_when_the_next_exercise_starts(client: TestClient, fake: FakeWazuh) -> None:
    choose(client)
    first, second = run(client), run(client)
    add(fake, 1, "training-admin")
    assert post(client, f"{first['id']}/alerts/refresh")["items"] == []
    assert len(post(client, f"{second['id']}/alerts/refresh")["items"]) == 1
    window = client.get(f"{URL}/{first['id']}/alerts").json()
    assert window["window_end"] == second["started_at"]
    assert window["is_open"] is False


def test_file_alerts_match_the_exact_path(
    client: TestClient, fake: FakeWazuh, settings: Settings
) -> None:
    choose(client)
    exercise = run(client, FILES)
    path = settings.training_dir / "training-staff-export.txt"
    for number, name in ((1, str(path)), (2, "/tmp/training-staff-export.txt")):  # noqa: S108
        add(fake, number, "nobody", rule="550")
        fake.documents[-1]["_source"]["syscheck"] = {"path": name, "event": "modified"}
    items = post(client, f"{exercise['id']}/alerts/refresh")["items"]
    assert [i["confidence"] for i in items] == ["high", "low"]


def test_long_results_are_paged_and_limits_reported(
    client: TestClient, fake: FakeWazuh, monkeypatch: pytest.MonkeyPatch
) -> None:
    choose(client)
    exercise = run(client)
    for number in range(450):
        add(fake, number, "someone-else", rule="1002")
    add(fake, 450, "training-admin", offset=1)
    body = post(client, f"{exercise['id']}/alerts/refresh")
    assert (len(body["items"]), body["is_complete"]) == (1, True)
    monkeypatch.setattr("app.services.correlation.MAX_ALERTS", 400)
    body = post(client, f"{exercise['id']}/alerts/refresh")
    assert (len(body["items"]), body["is_complete"]) == (1, False)


def test_failed_search_keeps_the_earlier_result(client: TestClient, fake: FakeWazuh) -> None:
    choose(client)
    exercise = run(client)
    add(fake, 1, "training-admin")
    earlier = post(client, f"{exercise['id']}/alerts/refresh")
    fake.replies["/wazuh-alerts"] = JSONResponse({}, 500)
    post(client, f"{exercise['id']}/alerts/refresh", status=502)
    assert client.get(f"{URL}/{exercise['id']}/alerts").json() == earlier


def test_exercises_without_wazuh_have_no_alerts(client: TestClient) -> None:
    exercise = run(client, SYNTHETIC)
    error = post(client, f"{exercise['id']}/alerts/refresh", status=409)["error"]
    assert error["code"] == "no_wazuh_telemetry"
    assert client.get(f"{URL}/nope/alerts").status_code == 404
