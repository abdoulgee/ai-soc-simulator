"""The real application as its own process: startup, a crash, a restart and a clean stop.

Uses the real file actions in a temporary training directory, and the fake Wazuh server.
"""

import os
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from tests.fake_wazuh import Certificates, FakeWazuh
from tests.test_exercises import FILES, FINAL
from tests.test_investigations import WORK
from tests.test_scenarios import SYNTHETIC
from tests.test_wazuh_connections import details

BACKEND = Path(__file__).parents[1]
START_SECONDS = 30


def free_port() -> int:
    with socket.create_server(("127.0.0.1", 0)) as listener:
        return int(listener.getsockname()[1])


class Application:
    def __init__(self, data_dir: Path) -> None:
        self.port = free_port()
        self.log = data_dir.parent / f"log-{self.port}.txt"
        environment = {k: v for k, v in os.environ.items() if not k.startswith("SOCSIM_")}
        with self.log.open("w") as log:
            self.process = subprocess.Popen(
                [sys.executable, "-m", "app"],
                cwd=BACKEND,
                stderr=log,
                env=environment
                | {
                    "SOCSIM_PORT": str(self.port),
                    "SOCSIM_DATA_DIR": str(data_dir),
                    "SOCSIM_SECRET_STORE": "file",
                },
            )
        self.http = httpx.Client(
            base_url=f"http://127.0.0.1:{self.port}/api/v1", trust_env=False, timeout=20
        )

    def wait_until_ready(self) -> "Application":
        def is_ready() -> bool:
            assert self.process.poll() is None, self.log.read_text()
            try:
                return self.http.get("/health").json()["status"] == "ok"
            except httpx.TransportError:
                return False

        wait_until(is_ready)
        return self

    def call(self, method: str, path: str, body: Any = None) -> Any:
        response = self.http.request(method, path, json=body)
        assert response.is_success, response.text
        return response.json()

    def end(self, signal_number: int) -> int:
        self.process.send_signal(signal_number)
        return self.process.wait(20)


def wait_until(condition: Callable[[], bool], seconds: float = START_SECONDS) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.05)


@pytest.fixture
def launch(tmp_path: Path) -> Iterator[Callable[[], Application]]:
    started: list[Application] = []

    def launch() -> Application:
        started.append(Application(tmp_path / "data"))
        return started[-1]

    yield launch
    for application in started:
        application.http.close()
        if application.process.poll() is None:
            application.process.kill()
            application.process.wait()


def test_a_second_copy_is_refused_and_a_crash_is_cleaned_up(
    launch: Callable[[], Application], tmp_path: Path, fake: FakeWazuh, certificates: Certificates
) -> None:
    first = launch().wait_until_ready()
    for kind in ("manager", "indexer"):
        first.call("PUT", f"/wazuh/connections/{kind}", details(fake.port, certificates))
        first.call("POST", f"/wazuh/connections/{kind}/test")
    first.call("PUT", "/wazuh/endpoint", {"agent_id": "001"})
    exercise = first.call("POST", "/exercises", {"scenario_id": FILES})["id"]
    first.call("POST", f"/exercises/{exercise}/start", {"confirm_local_activity": True})
    file = tmp_path / "data" / "training-files" / "training-staff-export.txt"
    wait_until(file.exists)

    # Another copy would treat the running exercise as the remains of a crash.
    second = launch()
    assert second.process.wait(START_SECONDS) != 0
    assert "already running" in second.log.read_text()
    assert first.call("GET", f"/exercises/{exercise}")["status"] == "running"
    assert file.exists()

    first.end(signal.SIGKILL)
    assert file.exists()
    third = launch().wait_until_ready()
    closed = third.call("GET", f"/exercises/{exercise}")
    assert closed["status"] == "cancelled"
    assert "application ended" in closed["end_message"]
    assert not file.exists()


def test_results_survive_a_restart(launch: Callable[[], Application]) -> None:
    first = launch().wait_until_ready()
    exercise = first.call("POST", "/exercises", {"scenario_id": SYNTHETIC})["id"]
    first.call("POST", f"/exercises/{exercise}/start", {})
    wait_until(lambda: first.call("GET", f"/exercises/{exercise}")["status"] in FINAL)
    saved = first.call("PUT", f"/exercises/{exercise}/investigation", WORK)
    first.call(
        "POST", f"/exercises/{exercise}/investigation/submit", {"revision": saved["revision"]}
    )
    result = first.call("GET", f"/exercises/{exercise}/evaluation")
    first.end(signal.SIGTERM)
    assert "Application stopped" in first.log.read_text()

    second = launch().wait_until_ready()
    assert second.call("GET", f"/exercises/{exercise}/evaluation") == result
