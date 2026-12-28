"""The analyst's draft and submission. Uses the synthetic scenario unless Wazuh is needed."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from tests.fake_wazuh import FakeWazuh
from tests.test_correlation import add, choose
from tests.test_correlation import client as wazuh_client
from tests.test_correlation import recorder as recorder
from tests.test_correlation import run as run_exercise
from tests.test_exercises import FILES, URL, audit, create, finish, post
from tests.test_scenarios import REGISTRY, SYNTHETIC

wazuh = wazuh_client  # a client that is connected to the fake Wazuh

EMPTY: dict[str, Any] = {
    "revision": 0, "answers": {}, "evidence": [], "notes": [], "affected_systems": "",
}  # fmt: skip
WORK: dict[str, Any] = {
    "revision": 0,
    "answers": {"account": ["maria"], "response": ["isolate-host", "delete-logs"], "report": "Hi"},
    "evidence": [{"source": "synthetic", "id": "syn-06", "comment": "First success"}],
    "notes": [{"id": "n-1", "kind": "hypothesis", "text": "The password was guessed."}],
    "affected_systems": "web-01",
}


@pytest.fixture
def exercise(client: TestClient) -> str:
    exercise = create(client, SYNTHETIC)
    post(client, f"{exercise}/start", {})
    finish(client, exercise)
    return exercise


def save(client: TestClient, exercise: str, data: Any, status: int = 200) -> dict[str, Any]:
    response = client.put(f"{URL}/{exercise}/investigation", json=data)
    assert response.status_code == status, response.text
    return dict(response.json())


def load(client: TestClient, exercise: str) -> dict[str, Any]:
    return dict(client.get(f"{URL}/{exercise}/investigation").json())


def state(client: TestClient, exercise: str) -> str:
    return str(client.get(f"{URL}/{exercise}").json()["investigation_status"])


def test_work_is_saved_and_loaded(client: TestClient, exercise: str) -> None:
    blank = load(client, exercise)
    assert (blank["status"], blank["revision"], blank["can_submit"]) == ("none", 0, True)
    assert [task["id"] for task in blank["tasks"]][:2] == ["account", "source"]

    saved = save(client, exercise, WORK)
    assert load(client, exercise) == saved
    assert (saved["status"], saved["revision"]) == ("draft", 1)
    assert {k: saved[k] for k in ("answers", "evidence", "affected_systems")} == {
        k: WORK[k] for k in ("answers", "evidence", "affected_systems")
    }
    created = saved["notes"][0]["created_at"]
    changed = save(
        client, exercise,
        WORK | {"revision": 1, "notes": [WORK["notes"][0] | {"text": "Changed"}], "answers": {}},
    )  # fmt: skip
    assert changed["notes"][0] | {"text": "Changed"} == changed["notes"][0]
    assert changed["notes"][0]["created_at"] == created
    assert changed["answers"] == {}
    assert state(client, exercise) == "draft"


def test_outdated_changes_are_refused(client: TestClient, exercise: str) -> None:
    save(client, exercise, WORK)
    error = save(client, exercise, EMPTY, 409)["error"]
    assert error["code"] == "revision_conflict"
    assert load(client, exercise)["answers"] == WORK["answers"]


def test_simultaneous_first_saves_do_not_overwrite(client: TestClient, exercise: str) -> None:
    def attempt(_: int) -> int:
        return client.put(f"{URL}/{exercise}/investigation", json=WORK).status_code

    with ThreadPoolExecutor(8) as pool:
        codes = sorted(pool.map(attempt, range(8)))
    assert codes == [200] + [409] * 7


def test_submission_is_final(client: TestClient, exercise: str, settings: Settings) -> None:
    save(client, exercise, WORK)
    path = f"{exercise}/investigation/submit"
    assert post(client, path, {"revision": 0}, 409)["error"]["code"] == "revision_conflict"
    done = post(client, path, {"revision": 1})
    assert (done["status"], done["can_submit"]) == ("submitted", False)
    assert done["submitted_at"] is not None
    for error in (
        save(client, exercise, WORK | {"revision": 1}, 409),
        post(client, path, {"revision": 1}, 409),
    ):
        assert error["error"]["code"] == "already_submitted"
    assert load(client, exercise) == done
    assert state(client, exercise) == "submitted"
    assert "investigation.submitted" in audit(settings)


def test_nothing_to_submit(client: TestClient, exercise: str) -> None:
    error = post(client, f"{exercise}/investigation/submit", {"revision": 0}, 409)["error"]
    assert error["code"] == "empty_investigation"


Change = Callable[[dict[str, Any]], object]


@pytest.mark.parametrize(
    "change",
    [
        lambda w: w["answers"].update(nope=["maria"]),
        lambda w: w["answers"].update(account=["nobody"]),
        lambda w: w["answers"].update(account=["maria", "root"]),
        lambda w: w["answers"].update(account="maria"),
        lambda w: w["answers"].update(response=["isolate-host", "isolate-host"]),
        lambda w: w["answers"].update(report=["text"]),
        lambda w: w["answers"].update(report="x" * 10_001),
        lambda w: w["evidence"].append({"source": "synthetic", "id": "syn-99"}),
        lambda w: w["evidence"].append({"source": "wazuh", "id": "syn-01"}),
        lambda w: w["evidence"].append({"source": "synthetic", "id": "syn-06"}),
        lambda w: w["notes"].append(w["notes"][0]),
        lambda w: w["notes"][0].update(kind="fact"),
        lambda w: w["notes"][0].update(id="../x"),
        lambda w: w.update(score=100),
    ],
)
def test_invalid_work_is_refused(client: TestClient, exercise: str, change: Change) -> None:
    import copy

    work = copy.deepcopy(WORK)
    change(work)
    save(client, exercise, work, 422)
    assert load(client, exercise)["revision"] == 0


def test_only_a_started_exercise_can_be_investigated(client: TestClient) -> None:
    exercise = create(client, SYNTHETIC)
    save(client, exercise, EMPTY, 409)
    save(client, "nope", EMPTY, 404)
    assert client.get(f"{URL}/nope/investigation").status_code == 404


def test_ground_truth_stays_hidden_after_submission(client: TestClient, exercise: str) -> None:
    save(client, exercise, WORK)
    post(client, f"{exercise}/investigation/submit", {"revision": 1})
    text = client.get(f"{URL}/{exercise}/investigation").text
    scenario = REGISTRY.get(SYNTHETIC)
    assert scenario is not None
    secrets = ["rubric", "correct", "event_ids", "points", scenario.evaluation_rubric.summary[:40]]
    secrets += [c.explanation[:40] for c in scenario.evaluation_rubric.criteria]
    for secret in secrets:
        assert secret not in text


def test_wazuh_alerts_as_evidence(wazuh: TestClient, fake: FakeWazuh) -> None:
    choose(wazuh)
    exercise = run_exercise(wazuh)["id"]
    add(fake, 1, "training-admin")
    alerts = post(wazuh, f"{exercise}/alerts/refresh")["items"]
    link = {"source": "wazuh", "id": str(alerts[0]["id"]), "comment": ""}
    assert save(wazuh, exercise, EMPTY | {"evidence": [link]})["evidence"] == [link]
    # The marked alert stays available when Wazuh no longer has it.
    fake.documents.clear()
    assert post(wazuh, f"{exercise}/alerts/refresh")["items"][0]["id"] == alerts[0]["id"]

    other = run_exercise(wazuh, FILES)["id"]
    save(wazuh, other, EMPTY | {"evidence": [link]}, 422)


def test_stopped_exercise_cannot_be_submitted(wazuh: TestClient) -> None:
    from tests.test_exercises import set_delays

    choose(wazuh)
    set_delays(wazuh, 100)
    exercise = create(wazuh, FILES)
    post(wazuh, f"{exercise}/start", {"confirm_local_activity": True})
    assert save(wazuh, exercise, EMPTY)["can_submit"] is False
    for _ in ("running", "cancelled"):
        error = post(wazuh, f"{exercise}/investigation/submit", {"revision": 1}, 409)["error"]
        assert error["code"] == "simulation_not_finished"
        if wazuh.get(f"{URL}/{exercise}").json()["status"] == "running":
            post(wazuh, f"{exercise}/stop")
