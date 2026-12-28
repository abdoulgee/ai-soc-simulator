"""What happens when the disk, the database or a remote server fails at a bad moment."""

import asyncio
import time
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import keyring
import pytest
from fastapi.testclient import TestClient
from keyring.errors import KeyringLocked, PasswordDeleteError
from sqlalchemy.exc import OperationalError
from starlette.responses import JSONResponse, Response, StreamingResponse

from app.core.config import Settings
from app.core.secrets import FileSecretStore, SecretStoreError, create_secret_store
from app.engine.action_catalog import ActionFailed
from app.engine.actions.training_files import TrainingFileParameters, TrainingFiles
from app.engine.exercise_store import ExerciseStore
from app.integrations.wazuh import transport
from app.main import create_app
from tests.conftest import BASE_URL
from tests.fake_wazuh import Certificates, FakeWazuh
from tests.test_exercises import FILES, URL, Recorder, create, finish, post, start, wait_for
from tests.test_exercises import client as exercise_client
from tests.test_exercises import recorder as recorder
from tests.test_scenarios import SYNTHETIC
from tests.test_wazuh_connections import check, details, save

simulator = exercise_client  # its actions are recorders


def fail_status_writes(monkeypatch: pytest.MonkeyPatch, *statuses: str) -> None:
    original = ExerciseStore.change_status

    def change_status(self: Any, exercise_id: str, status: Any, **options: Any) -> None:
        if status in statuses:
            raise OperationalError("UPDATE", {}, Exception("database or disk is full"))
        original(self, exercise_id, status, **options)

    monkeypatch.setattr(ExerciseStore, "change_status", change_status)


def test_database_errors_are_explained(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_: Any) -> None:
        raise OperationalError("SELECT secret_column", {}, Exception("disk I/O error"))

    monkeypatch.setattr(ExerciseStore, "get", fail)
    response = client.get(f"{URL}/any")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_error"
    assert "secret_column" not in response.text


@pytest.mark.parametrize("statuses", [("completed",), ("completed", "stopping")])
def test_an_exercise_whose_end_cannot_be_saved_can_be_closed(
    simulator: TestClient, recorder: Recorder, monkeypatch: pytest.MonkeyPatch, statuses: Any
) -> None:
    with monkeypatch.context() as patch:
        fail_status_writes(patch, *statuses)
        exercise = start(simulator, FILES)
        wait_for(simulator, exercise, lambda _: bool(recorder.cleaned))
        time.sleep(0.2)
    assert simulator.get(f"{URL}/{exercise}").json()["status"] == "running"

    assert post(simulator, f"{exercise}/stop")["status"] == "cancelled"
    assert finish(simulator, start(simulator, SYNTHETIC))["status"] == "completed"


def test_stop_works_although_the_database_fails(
    simulator: TestClient, recorder: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    recorder.hang_at = 2
    exercise = start(simulator, FILES)
    wait_for(simulator, exercise, lambda _: len(recorder.ran) == 2)
    with monkeypatch.context() as patch:
        fail_status_writes(patch, "stopping", "cancelled")
        simulator.post(f"{URL}/{exercise}/stop")
        assert (len(recorder.ran), recorder.cleaned) == (2, [1])
    assert post(simulator, f"{exercise}/stop")["status"] == "cancelled"
    # Nothing stays blocked.
    assert finish(simulator, start(simulator, SYNTHETIC))["status"] == "completed"


def test_closing_cleans_up_although_the_database_fails(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.test_exercises import set_delays

    recorder = Recorder(hang_at=1)
    monkeypatch.setattr("app.services.exercises.ExerciseService.start", _start_without_wazuh)
    app = create_app(settings, recorder.catalogue(settings))
    with TestClient(app, base_url=BASE_URL) as client:
        set_delays(client, 0)
        exercise = start(client, FILES)
        wait_for(client, exercise, lambda _: len(recorder.ran) == 1)
        fail_status_writes(monkeypatch, "stopping", "cancelled")
    assert (len(recorder.ran), recorder.cleaned) == (1, [1])


async def _start_without_wazuh(self: Any, exercise_id: str, confirmed: bool) -> Any:
    await self._orchestrator.start(exercise_id, confirmed)
    return await self.get(exercise_id)


def test_one_file_that_cannot_be_removed_does_not_protect_the_others(tmp_path: Path) -> None:
    names = [f"file{n}" for n in range(6)]
    (tmp_path / "training-file3.txt").mkdir()  # a directory cannot be unlinked
    for name in names:
        if name != "file3":
            (tmp_path / f"training-{name}.txt").touch()
    with pytest.raises(ActionFailed, match=r"training-file3\.txt"):
        TrainingFiles(tmp_path).cleanup([TrainingFileParameters(name=name) for name in names])
    assert [entry.name for entry in tmp_path.iterdir()] == ["training-file3.txt"]


def test_two_copies_cannot_share_a_data_directory(settings: Settings) -> None:
    with (
        TestClient(create_app(settings), base_url=BASE_URL),
        pytest.raises(RuntimeError, match="already running"),
        TestClient(create_app(settings), base_url=BASE_URL),
    ):
        pass
    with TestClient(create_app(settings), base_url=BASE_URL) as client:
        assert client.get("/api/v1/health").json()["status"] == "ok"


def test_the_database_is_private_even_in_a_shared_directory(settings: Settings) -> None:
    settings.data_dir.mkdir(mode=0o755)
    with TestClient(create_app(settings), base_url=BASE_URL) as client:
        client.get("/api/v1/health")
        files = [p for p in settings.data_dir.iterdir() if p.is_file()]
        assert settings.database_path in files
        assert {p.name: oct(p.stat().st_mode & 0o077) for p in files} == {
            p.name: "0o0" for p in files
        }


def test_secrets_saved_at_the_same_time_are_all_kept(tmp_path: Path) -> None:
    store = FileSecretStore(tmp_path / "secrets.json")
    names = [f"name-{n}" for n in range(40)]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda name: store.set(name, "value"), names))
    assert all(store.get(name) == "value" for name in names)


@pytest.mark.parametrize("content", ["", "[]", "{", '"text"'])
def test_a_damaged_secret_file_is_reported(tmp_path: Path, content: str) -> None:
    path = tmp_path / "secrets.json"
    path.write_text(content)
    with pytest.raises(SecretStoreError):
        FileSecretStore(path).get("name")


async def _drip() -> AsyncIterator[bytes]:
    for _ in range(100):  # each part arrives well within the read timeout
        yield b" "
        await asyncio.sleep(0.1)


def test_a_reply_that_never_ends_times_out(
    client: TestClient, fake: FakeWazuh, certificates: Certificates, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(transport, "TOTAL_TIMEOUT_SECONDS", 1, raising=False)
    fake.replies["/security"] = StreamingResponse(_drip())
    save(client, "manager", details(fake.port, certificates))
    started = time.monotonic()
    assert check(client, "manager")["error_code"] == "timeout"
    assert time.monotonic() - started < 5


@pytest.mark.parametrize(
    "reply",
    [
        Response(b"[" * 200_000),  # nested too deeply to parse
        Response(b"\xff\xfe\x00"),
        JSONResponse([]),
        JSONResponse({"data": None}),
        JSONResponse({"data": {"token": 5}}),
    ],
)
def test_hostile_replies_are_errors_not_crashes(
    client: TestClient, fake: FakeWazuh, certificates: Certificates, reply: Response
) -> None:
    fake.replies["/security"] = reply
    save(client, "manager", details(fake.port, certificates))
    assert check(client, "manager")["error_code"] == "invalid_response"


def test_unstarted_exercise_can_still_be_discarded(simulator: TestClient) -> None:
    exercise = create(simulator, SYNTHETIC)
    assert post(simulator, f"{exercise}/stop")["status"] == "cancelled"
    post(simulator, f"{exercise}/stop", status=409)


def test_an_unsaved_exercise_is_not_closed_while_another_one_runs(
    simulator: TestClient, recorder: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both use the same file names, so its cleanup could hit the running exercise."""
    with monkeypatch.context() as patch:
        fail_status_writes(patch, "completed")
        unsaved = start(simulator, FILES)
        wait_for(simulator, unsaved, lambda _: bool(recorder.cleaned))
        time.sleep(0.2)
    recorder.hang_at = len(recorder.ran) + 1
    running = start(simulator, FILES)
    assert post(simulator, f"{unsaved}/stop", status=409)["error"]["code"] == "exercise_active"
    assert recorder.cleaned == [1]
    assert post(simulator, f"{running}/stop")["status"] == "cancelled"
    assert post(simulator, f"{unsaved}/stop")["status"] == "cancelled"


class FakeKeyring:
    """Stands in for the desktop keyring, so that the developer's own is never touched."""

    priority = 5.0

    def __init__(self) -> None:
        self.saved: dict[tuple[str, str], str] = {}
        self.is_locked = False

    def _check(self) -> None:
        if self.is_locked:
            raise KeyringLocked("private detail")

    def get_password(self, service: str, name: str) -> str | None:
        self._check()
        return self.saved.get((service, name))

    def set_password(self, service: str, name: str, value: str) -> None:
        self._check()
        self.saved[service, name] = value

    def delete_password(self, service: str, name: str) -> None:
        self._check()
        if self.saved.pop((service, name), None) is None:
            raise PasswordDeleteError


@pytest.fixture
def desktop(monkeypatch: pytest.MonkeyPatch) -> FakeKeyring:
    fake = FakeKeyring()
    for name in ("get_password", "set_password", "delete_password"):
        monkeypatch.setattr(keyring, name, getattr(fake, name))
    monkeypatch.setattr(keyring, "get_keyring", lambda: fake)
    return fake


def test_the_desktop_keyring_is_preferred(settings: Settings, desktop: FakeKeyring) -> None:
    store = create_secret_store(settings.model_copy(update={"secret_store": "auto"}))
    assert store.kind == "keyring"
    store.set("name", "value")
    assert store.get("name") == "value"
    assert not (settings.data_dir / "secrets.json").exists()
    store.delete("name")
    store.delete("name")  # already absent
    assert store.get("name") is None


def test_a_locked_keyring_is_explained(
    settings: Settings, desktop: FakeKeyring, fake: FakeWazuh, certificates: Certificates
) -> None:
    app = create_app(settings.model_copy(update={"secret_store": "keyring"}))
    with TestClient(app, base_url=BASE_URL, raise_server_exceptions=False) as client:
        save(client, "manager", details(fake.port, certificates))
        desktop.is_locked = True
        response = client.post("/api/v1/wazuh/connections/manager/test")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "secret_store_unavailable"
        assert "private detail" not in response.text
        # Everything that needs no password keeps working.
        assert client.get("/api/v1/health").json()["status"] == "ok"
