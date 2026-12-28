"""Local telemetry with the real file actions, in a temporary training directory. No Wazuh."""

import asyncio
import json
import os
import sqlite3
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.database.migrations import _config, upgrade_to_head
from app.engine.exercise_store import ExerciseStore
from app.engine.local_telemetry import MAX_FILES, FileMonitor, LocalAlert, MonitorError
from app.main import create_app
from tests.conftest import BASE_URL
from tests.test_exercises import (
    FILES,
    URL,
    create,
    finish,
    post,
    set_delays,
    start,
    wait_for,
)  # fmt: skip
from tests.test_scenarios import NATIVE, REGISTRY, SYNTHETIC

RULES = ["local-file-added", "local-file-modified", "local-file-deleted"]
FILE = "training-staff-export.txt"


def seen(alerts: list[LocalAlert]) -> list[tuple[str, str]]:
    return [
        (alert.rule_id.removeprefix("local-file-"), Path(alert.texts[0]).name) for alert in alerts
    ]


# The monitor.


@pytest.fixture
def monitor(tmp_path: Path) -> FileMonitor:
    (tmp_path / "old.txt").write_text("old")
    monitor = FileMonitor(tmp_path)
    asyncio.run(monitor.begin())
    return monitor


def test_each_change_is_reported_once(monitor: FileMonitor, tmp_path: Path) -> None:
    assert asyncio.run(monitor.check()) == []  # files that existed before are not news
    (tmp_path / "new.txt").write_text("1")
    assert seen(asyncio.run(monitor.check())) == [("added", "new.txt")]
    assert asyncio.run(monitor.check()) == []
    (tmp_path / "new.txt").write_text("2")  # the same size
    (alert,) = asyncio.run(monitor.check())
    assert seen([alert]) == [("modified", "new.txt")]
    file = alert.source["file"]
    assert file["sha256_before"] != file["sha256_after"]
    assert (file["size_before"], file["size_after"]) == (1, 1)
    (tmp_path / "new.txt").unlink()
    (tmp_path / "old.txt").unlink()
    assert seen(asyncio.run(monitor.check())) == [("deleted", "new.txt"), ("deleted", "old.txt")]
    assert asyncio.run(monitor.check()) == []


def test_a_new_date_is_not_a_change_of_content(monitor: FileMonitor, tmp_path: Path) -> None:
    os.utime(tmp_path / "old.txt", (1, 1))
    assert asyncio.run(monitor.check()) == []


def test_only_regular_files_in_the_directory_are_read(monitor: FileMonitor, tmp_path: Path) -> None:
    (tmp_path / "link").symlink_to("/etc/passwd")
    os.mkfifo(tmp_path / "pipe")  # reading it would wait forever
    (tmp_path / "folder").mkdir()
    (tmp_path / "folder" / "inside.txt").touch()
    assert asyncio.run(monitor.check()) == []


def test_unusual_files(monitor: FileMonitor, tmp_path: Path) -> None:
    (tmp_path / os.fsdecode(b"bad-\xff.txt")).touch()
    with (tmp_path / "large").open("wb") as file:
        file.truncate(50 * 1024 * 1024)
    (tmp_path / "secret").touch(mode=0o000)
    alerts = asyncio.run(monitor.check())
    assert len(alerts) == 3
    json.dumps([alert.source for alert in alerts]).encode()
    assert "bad-\\xff.txt" in alerts[0].texts[0]
    assert asyncio.run(monitor.check()) == []


def test_a_directory_that_cannot_be_watched(tmp_path: Path) -> None:
    with pytest.raises(MonitorError):
        asyncio.run(FileMonitor(tmp_path / "missing").begin())
    (tmp_path / "link").symlink_to(tmp_path)
    with pytest.raises(MonitorError):
        asyncio.run(FileMonitor(tmp_path / "link").begin())
    for number in range(MAX_FILES + 1):
        (tmp_path / str(number)).touch()
    with pytest.raises(MonitorError, match="more than"):
        asyncio.run(FileMonitor(tmp_path).begin())


# Through the API.


@pytest.fixture
def client(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr("app.engine.orchestrator.POLL_SECONDS", 0.02)
    with TestClient(
        create_app(settings), base_url=BASE_URL, raise_server_exceptions=False
    ) as client:
        set_delays(client, 0.2)
        yield client


def alerts_of(client: TestClient, exercise: str) -> dict[str, Any]:
    response = client.get(f"{URL}/{exercise}/alerts")
    assert response.status_code == 200, response.text
    return dict(response.json())


def rules(body: dict[str, Any]) -> list[str]:
    return [item["alert"]["rule"]["id"] for item in body["items"]]


def test_file_changes_are_detected_without_wazuh(client: TestClient, settings: Settings) -> None:
    exercise = finish(client, start(client, FILES))
    assert (exercise["status"], exercise["telemetry_source"]) == ("completed", "local")
    body = alerts_of(client, exercise["id"])
    assert rules(body) == RULES
    assert (body["origin"], body["agent_id"], body["is_open"]) == ("local", None, False)
    assert body["is_complete"]
    for item in body["items"]:
        alert = item["alert"]
        assert (item["confidence"], alert["origin"]) == ("high", "local")
        assert alert["location"] == str(settings.training_dir / FILE)
        assert (alert["rule"]["level"], alert["manager"], alert["full_log"]) == (None, None, None)
        assert alert["raw"]["origin"] == "local"
        assert "wazuh" not in json.dumps(alert).lower()
    times = [item["alert"]["timestamp"] for item in body["items"]]
    assert times == sorted(times)
    # There is nothing to search for, and asking must not need Wazuh.
    assert post(client, f"{exercise['id']}/alerts/refresh") == body


def test_the_exercise_can_be_solved_and_reported(client: TestClient) -> None:
    exercise = finish(client, start(client, FILES))["id"]
    ids = [str(item["id"]) for item in alerts_of(client, exercise)["items"]]
    scenario = REGISTRY.get(FILES)
    assert scenario is not None
    work: dict[str, Any] = {
        "revision": 0,
        "answers": {
            c.task_id: c.correct if c.type == "answer" else "word " * 40
            for c in scenario.evaluation_rubric.criteria
            if c.type != "evidence"
        },
        "evidence": [{"source": "wazuh", "id": id} for id in ids],
        "notes": [],
        "affected_systems": "",
    }
    url = f"{URL}/{exercise}/investigation"
    # A local alert is never accepted as Wazuh telemetry.
    assert client.put(url, json=work).status_code == 422
    work["evidence"] = [{"source": "local", "id": id} for id in ids]
    assert client.put(url, json=work).status_code == 200
    assert post(client, f"{exercise}/investigation/submit", {"revision": 1})
    report = client.get(f"/api/v1/reports/{exercise}").json()
    assert (report["score"], report["telemetry_source"]) == (100, "local")
    assert {item["source"] for item in report["evidence"]} == {"local"}
    assert client.get("/api/v1/reports").json()[0]["telemetry_source"] == "local"
    text = client.get(f"/api/v1/reports/{exercise}/export?format=markdown").text
    assert "Evidence comes from: Local telemetry (detected by this application" in text
    assert text.count("(Local telemetry)") == 3


def test_other_changes_in_the_directory_are_only_a_weak_match(
    client: TestClient, settings: Settings
) -> None:
    (settings.training_dir / "before.txt").touch()
    exercise = start(client, FILES)
    wait_for(client, exercise, lambda e: bool(e["actions"]))
    (settings.training_dir / "unrelated.txt").touch()
    finish(client, exercise)
    found = {
        Path(item["alert"]["location"]).name: item["confidence"]
        for item in alerts_of(client, exercise)["items"]
    }
    assert found == {FILE: "high", "unrelated.txt": "low"}
    assert (settings.training_dir / "unrelated.txt").exists()  # the cleanup is not ours to extend


def test_alerts_appear_while_the_exercise_runs(client: TestClient) -> None:
    exercise = start(client, FILES, "manual")
    action = wait_for(client, exercise, lambda e: _waits(e, 1))["actions"][0]
    assert alerts_of(client, exercise)["items"] == []  # approval alone is not activity
    post(client, f"{exercise}/actions/{action['id']}/approve")
    wait_for(client, exercise, lambda e: _waits(e, 2))
    wait_for(client, exercise, lambda _: bool(alerts_of(client, exercise)["items"]))
    body = alerts_of(client, exercise)
    assert (rules(body), body["is_open"]) == (RULES[:1], True)
    # The removal of the file by the cleanup is not part of the story.
    assert post(client, f"{exercise}/stop")["status"] == "cancelled"
    assert rules(alerts_of(client, exercise)) == RULES[:1]


def _waits(exercise: dict[str, Any], number: int) -> bool:
    actions = exercise["actions"]
    return len(actions) == number and actions[-1]["status"] == "awaiting_approval"


def test_nothing_runs_when_the_directory_cannot_be_watched(
    client: TestClient, settings: Settings
) -> None:
    settings.training_dir.rmdir()
    exercise = finish(client, start(client, FILES))
    assert (exercise["status"], exercise["actions"]) == ("failed", [])
    assert "cannot be watched" in exercise["end_message"]


def test_a_gap_is_reported(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fail(_: FileMonitor) -> list[LocalAlert]:
        raise MonitorError("gone")

    monkeypatch.setattr(FileMonitor, "check", fail)
    exercise = finish(client, start(client, FILES))
    assert exercise["status"] == "completed"
    assert alerts_of(client, exercise["id"])["is_complete"] is False


def test_alerts_survive_a_failed_save(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    original, failures, lock = ExerciseStore.save_alerts, [0], threading.Lock()

    def save(self: ExerciseStore, exercise: str, found: Any, is_complete: bool) -> None:
        with lock:
            if found and failures[0] < 3:
                failures[0] += 1
                raise RuntimeError("database is locked")
        original(self, exercise, found, is_complete)

    monkeypatch.setattr(ExerciseStore, "save_alerts", save)
    exercise = finish(client, start(client, FILES))
    assert failures == [3]
    assert rules(alerts_of(client, exercise["id"])) == RULES


@pytest.mark.parametrize(
    ("scenario", "source"),
    [(SYNTHETIC, "local"), (SYNTHETIC, "wazuh"), (FILES, "synthetic")],
)
def test_unsupported_sources_are_refused(client: TestClient, scenario: str, source: str) -> None:
    response = client.post(URL, json={"scenario_id": scenario, "telemetry_source": source})
    assert response.status_code == 422


def test_defaults(client: TestClient) -> None:
    for scenario, expected in ((FILES, "local"), (NATIVE, "local"), (SYNTHETIC, None)):
        exercise = create(client, scenario)
        assert client.get(f"{URL}/{exercise}").json()["telemetry_source"] == expected


def test_older_exercises_keep_wazuh_as_their_source(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    upgrade_to_head(path)
    command.downgrade(_config(path), "0007")
    connection = sqlite3.connect(path)
    for mode in ("native", "synthetic"):
        connection.execute(
            "INSERT INTO exercises (id, scenario_id, scenario_name, scenario_version, scenario,"
            " status, approval_mode, created_at)"
            " VALUES (?, 'x', 'x', 1, ?, 'completed', 'automatic', '2026-01-01')",
            (mode, json.dumps({"telemetry_mode": mode})),
        )
    connection.commit()
    connection.close()
    upgrade_to_head(path)
    connection = sqlite3.connect(path)
    rows = connection.execute("SELECT id, telemetry_source FROM exercises").fetchall()
    connection.close()
    assert dict(rows) == {"native": "wazuh", "synthetic": None}
