"""Exercises through the API. Recorders replace the real actions; nothing runs on the computer."""

import asyncio
import sqlite3
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.engine.action_catalog import ActionCatalogue, ActionFailed
from app.engine.actions import create_catalogue
from app.engine.lifecycle import TRANSITIONS, can_change
from app.main import create_app
from app.schemas.wazuh import ConnectionCheck, LocalEndpoint
from app.services.wazuh import WazuhService
from tests.conftest import BASE_URL
from tests.test_scenarios import NATIVE, SYNTHETIC

URL = "/api/v1/exercises"
FILES = "unexpected-file-changes"
FINAL = ("completed", "failed", "cancelled")


@dataclass
class Recorder:
    ran: list[str] = field(default_factory=list)
    cleaned: list[int] = field(default_factory=list)
    fail_at: int | None = None
    hang_at: int | None = None
    cleanup_fails: bool = False

    def catalogue(self, settings: Settings) -> ActionCatalogue:
        def cleanup(parameters: Any) -> None:
            if self.cleanup_fails:
                raise ActionFailed("A file is left.")
            self.cleaned.append(len(parameters))

        def wrap(action_id: str) -> Any:
            async def run(_: Any) -> str:
                self.ran.append(action_id)
                if len(self.ran) == self.fail_at:
                    raise ActionFailed("It did not work.")
                if len(self.ran) == self.hang_at:
                    await asyncio.sleep(60)
                return "done"

            return run

        return ActionCatalogue(
            [
                replace(d, run=wrap(d.id), cleanup=cleanup if d.cleanup else None)
                for d in create_catalogue(settings).all()
            ]
        )


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


@pytest.fixture
def client(
    settings: Settings, recorder: Recorder, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    ready = ConnectionCheck(state="check_passed")
    monkeypatch.setattr(WazuhService, "checks", lambda _: {"manager": ready, "indexer": ready})

    async def endpoint(_: WazuhService) -> LocalEndpoint:
        return LocalEndpoint(id="001", name="test-host-1")

    monkeypatch.setattr(WazuhService, "require_active_endpoint", endpoint)
    app = create_app(settings, recorder.catalogue(settings))
    with TestClient(app, base_url=BASE_URL) as client:
        set_delays(client, 0)
        yield client


def set_delays(client: TestClient, seconds: float) -> None:
    registry = client.app.state.scenario_registry  # type: ignore[attr-defined]
    for key, scenario in registry._scenarios.items():
        plan = [s.model_copy(update={"delay_seconds": seconds}) for s in scenario.action_plan]
        registry._scenarios[key] = scenario.model_copy(update={"action_plan": plan})


def create(
    client: TestClient, scenario: str, mode: str = "automatic", source: str | None = None
) -> str:
    response = client.post(
        URL, json={"scenario_id": scenario, "approval_mode": mode, "telemetry_source": source}
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def post(client: TestClient, path: str, body: Any = None, status: int = 200) -> dict[str, Any]:
    response = client.post(f"{URL}/{path}", json=body)
    assert response.status_code == status, response.text
    return dict(response.json())


def start(client: TestClient, scenario: str, mode: str = "automatic") -> str:
    exercise = create(client, scenario, mode)
    post(client, f"{exercise}/start", {"confirm_local_activity": True})
    return exercise


def wait_for(
    client: TestClient, exercise: str, condition: Callable[[dict[str, Any]], bool]
) -> dict[str, Any]:
    for _ in range(500):
        body = client.get(f"{URL}/{exercise}").json()
        if condition(body):
            return dict(body)
        time.sleep(0.01)
    raise AssertionError(f"timed out: {body}")


def finish(client: TestClient, exercise: str) -> dict[str, Any]:
    return wait_for(client, exercise, lambda e: e["status"] in FINAL)


def statuses(exercise: dict[str, Any]) -> list[str]:
    return [action["status"] for action in exercise["actions"]]


def audit(settings: Settings) -> list[str]:
    connection = sqlite3.connect(settings.database_path)
    events = [row[0] for row in connection.execute("SELECT event FROM audit_logs ORDER BY id")]
    connection.close()
    return events


def test_exercise_runs_its_plan_and_cleans_up(
    client: TestClient, recorder: Recorder, settings: Settings
) -> None:
    exercise = finish(client, start(client, FILES))
    assert exercise["status"] == "completed"
    assert statuses(exercise) == ["completed"] * 3
    assert recorder.ran == [f"linux.training_file_{v}" for v in ("create", "modify", "delete")]
    assert recorder.cleaned == [1]
    assert exercise["started_at"] <= exercise["ended_at"]
    events = audit(settings)
    for event in ("exercise.created", "exercise.running", "action.running", "exercise.completed"):
        assert event in events


def test_local_activity_needs_confirmation(client: TestClient, recorder: Recorder) -> None:
    exercise = create(client, FILES)
    error = post(client, f"{exercise}/start", {}, 422)["error"]
    assert error["code"] == "confirmation_required"
    assert client.get(f"{URL}/{exercise}").json()["status"] == "ready"
    assert recorder.ran == []


def test_native_exercise_needs_working_wazuh(
    client: TestClient, recorder: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    states = {
        "manager": ConnectionCheck(state="check_passed"),
        "indexer": ConnectionCheck(state="check_failed"),
    }
    monkeypatch.setattr(WazuhService, "checks", lambda _: states)
    for scenario, source in ((NATIVE, "wazuh"), (FILES, "wazuh")):
        exercise = create(client, scenario, source=source)
        error = post(client, f"{exercise}/start", {"confirm_local_activity": True}, 409)["error"]
        assert error["code"] == "wazuh_not_ready"
    assert recorder.ran == []


def test_synthetic_exercise_only_shows_labelled_records(
    client: TestClient, recorder: Recorder
) -> None:
    exercise = create(client, SYNTHETIC)
    assert client.get(f"{URL}/{exercise}").json()["synthetic_records"] == []
    post(client, f"{exercise}/start", {})
    body = finish(client, exercise)
    records = body["synthetic_records"]
    assert (body["status"], body["actions"], recorder.ran) == ("completed", [], [])
    assert len(records) == 11
    assert {record["origin"] for record in records} == {"synthetic"}
    assert records[-1]["timestamp"] == body["started_at"]
    assert records == sorted(records, key=lambda r: r["timestamp"])


def test_ground_truth_stays_hidden(client: TestClient) -> None:
    text = client.get(f"{URL}/{finish(client, start(client, SYNTHETIC))['id']}").text
    for secret in ("rubric", "correct", "event_ids", "expected_evidence", "explanation"):
        assert secret not in text


def test_stop_cancels_the_running_action_and_everything_after(
    client: TestClient, recorder: Recorder
) -> None:
    recorder.hang_at = 2
    exercise = start(client, FILES)
    wait_for(client, exercise, lambda e: statuses(e) == ["completed", "running"])
    started = time.monotonic()
    body = post(client, f"{exercise}/stop")
    assert time.monotonic() - started < 2
    assert body["status"] == "cancelled"
    assert statuses(body) == ["completed", "cancelled"]
    assert (len(recorder.ran), recorder.cleaned) == (2, [1])
    post(client, f"{exercise}/stop", status=409)


def test_stop_while_waiting_between_actions(client: TestClient, recorder: Recorder) -> None:
    set_delays(client, 100)
    body = post(client, f"{start(client, FILES)}/stop")
    assert (body["status"], recorder.ran, recorder.cleaned) == ("cancelled", [], [])


def test_pause_holds_and_resume_continues(client: TestClient, recorder: Recorder) -> None:
    set_delays(client, 0.15)
    exercise = start(client, FILES)
    assert post(client, f"{exercise}/pause")["status"] == "paused"
    time.sleep(0.5)
    assert recorder.ran == []
    post(client, f"{exercise}/pause", status=409)
    assert post(client, f"{exercise}/resume")["status"] == "running"
    assert finish(client, exercise)["status"] == "completed"
    assert len(recorder.ran) == 3
    for command in ("pause", "resume"):
        post(client, f"{exercise}/{command}", status=409)


def test_stop_while_paused(client: TestClient, recorder: Recorder) -> None:
    set_delays(client, 100)
    exercise = start(client, FILES)
    post(client, f"{exercise}/pause")
    assert post(client, f"{exercise}/stop")["status"] == "cancelled"


def test_manual_approval(client: TestClient, recorder: Recorder) -> None:
    exercise = start(client, NATIVE, "manual")

    def waiting(number: int) -> int:
        body = wait_for(
            client, exercise,
            lambda e: len(e["actions"]) == number and statuses(e)[-1] == "awaiting_approval",
        )  # fmt: skip
        return int(body["actions"][-1]["id"])

    first = waiting(1)
    assert recorder.ran == []
    post(client, f"{exercise}/actions/{first + 100}/approve", status=409)
    post(client, f"{exercise}/actions/{first}/approve")
    second = waiting(2)
    assert len(recorder.ran) == 1
    post(client, f"{exercise}/actions/{first}/approve", status=409)
    post(client, f"{exercise}/actions/{second}/reject")
    waiting(3)
    assert len(recorder.ran) == 1
    body = post(client, f"{exercise}/stop")
    assert statuses(body) == ["completed", "rejected", "cancelled"]


def test_failed_action_ends_the_exercise(client: TestClient, recorder: Recorder) -> None:
    recorder.fail_at = 2
    body = finish(client, start(client, FILES))
    assert (body["status"], body["end_message"]) == ("failed", "It did not work.")
    assert statuses(body) == ["completed", "failed"]
    assert recorder.cleaned == [1]


def test_time_limit(client: TestClient, recorder: Recorder) -> None:
    set_delays(client, 100)
    exercise = start(client, FILES)
    orchestrator = client.app.state.exercise_service._orchestrator  # type: ignore[attr-defined]
    orchestrator._active.deadline = time.monotonic()
    client.portal.call(orchestrator._active.changed.set)  # type: ignore[union-attr]
    body = finish(client, exercise)
    assert (body["status"], recorder.ran) == ("failed", [])
    assert "time limit" in body["end_message"]


def test_rejected_plan_runs_nothing(client: TestClient, recorder: Recorder) -> None:
    registry = client.app.state.scenario_registry  # type: ignore[attr-defined]
    scenario = registry._scenarios[FILES]
    plan = [scenario.action_plan[0].model_copy(update={"parameters": {"name": "../../etc/passwd"}})]
    registry._scenarios[FILES] = scenario.model_copy(update={"action_plan": plan})
    body = finish(client, start(client, FILES))
    assert (body["status"], statuses(body), recorder.ran) == ("failed", ["rejected"], [])


def test_failed_cleanup_is_reported(client: TestClient, recorder: Recorder) -> None:
    recorder.cleanup_fails = True
    body = finish(client, start(client, FILES))
    assert body["status"] == "failed"
    assert body["end_message"] == "Cleanup was not complete. A file is left."


def test_only_one_exercise_is_active(client: TestClient) -> None:
    set_delays(client, 100)
    first, second = start(client, FILES), create(client, SYNTHETIC)
    assert post(client, f"{second}/start", {}, 409)["error"]["code"] == "exercise_active"
    post(client, f"{first}/stop")
    post(client, f"{second}/start", {})
    post(client, f"{second}/start", {}, 409)


def test_unstarted_exercise_can_be_discarded(client: TestClient) -> None:
    exercise = create(client, FILES)
    assert post(client, f"{exercise}/stop")["status"] == "cancelled"
    post(client, f"{exercise}/start", {"confirm_local_activity": True}, 409)


def test_pause_just_after_the_last_step_does_not_block_completion(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    orchestrator = client.app.state.exercise_service._orchestrator  # type: ignore[attr-defined]
    original = orchestrator._cleanup

    async def cleanup_with_pause(exercise_id: str) -> Any:
        await orchestrator.pause(exercise_id)
        return await original(exercise_id)

    monkeypatch.setattr(orchestrator, "_cleanup", cleanup_with_pause)
    assert finish(client, start(client, FILES))["status"] == "completed"


def test_list_and_missing(client: TestClient) -> None:
    ids = [create(client, FILES), create(client, SYNTHETIC)]
    assert [e["id"] for e in client.get(URL).json()] == ids[::-1]
    assert client.get(f"{URL}/nope").status_code == 404
    assert client.post(URL, json={"scenario_id": "nope"}).status_code == 404
    post(client, "nope/stop", status=404)
    post(client, "nope/pause", status=404)


def test_closing_the_application_stops_the_exercise(
    settings: Settings, client: TestClient, recorder: Recorder
) -> None:
    recorder.hang_at = 2
    exercise = start(client, FILES)
    wait_for(client, exercise, lambda e: statuses(e) == ["completed", "running"])
    client.__exit__()
    connection = sqlite3.connect(settings.database_path)
    row = connection.execute("SELECT status, end_code FROM exercises").fetchone()
    connection.close()
    assert row == ("cancelled", "application_shutdown")
    assert recorder.cleaned == [1]
    client.__enter__()


def test_exercise_left_by_a_crash_is_closed_and_not_resumed(settings: Settings) -> None:
    first = Recorder()
    with TestClient(create_app(settings, first.catalogue(settings)), base_url=BASE_URL) as client:
        exercise = create(client, FILES)
    connection = sqlite3.connect(settings.database_path)
    connection.execute("UPDATE exercises SET status = 'running', started_at = created_at")
    connection.execute(
        "INSERT INTO simulation_actions (exercise_id, sequence, proposed_by, action_id, target_id,"
        " parameters, status, proposed_at) VALUES (?, 1, 'scenario', 'linux.training_file_create',"
        """ 'local_endpoint', '{"name": "staff-export"}', 'running', '2026-01-01 00:00:00')""",
        (exercise,),
    )
    connection.commit()
    connection.close()

    second = Recorder()
    with TestClient(create_app(settings, second.catalogue(settings)), base_url=BASE_URL) as client:
        body = client.get(f"{URL}/{exercise}").json()
    assert (body["status"], statuses(body)) == ("cancelled", ["cancelled"])
    assert (second.ran, second.cleaned) == ([], [1])


def test_final_states_have_no_way_out() -> None:
    for status in FINAL:
        assert TRANSITIONS[status] == frozenset()  # type: ignore[index]
    assert not can_change("ready", "completed")
    assert not can_change("paused", "completed")
    assert not can_change("stopping", "running")
