"""Rules that must hold for the whole application, including code that is added later."""

import ast
import time
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app as application
from app.core.config import Settings
from app.database.database import Database
from app.database.models import Exercise, ExerciseAlert, utc_now
from tests.fake_wazuh import make_alert
from tests.test_scenarios import NATIVE, REGISTRY

SOURCE = Path(application.__file__).parent
STARTS_PROGRAMS = ["engine/actions/ssh_login.py", "engine/ssh_monitor.py"]  # both reviewed
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__", "system", "popen", "execv", "execve"}
FORBIDDEN_IMPORTS = {"subprocess", "pty", "pickle", "marshal", "shelve", "ctypes"}


def called_name(node: ast.Call) -> str:
    function = node.func
    if isinstance(function, ast.Attribute):
        # re.compile is harmless; the built-in compile is not.
        is_re = isinstance(function.value, ast.Name) and function.value.id == "re"
        return "" if is_re else function.attr
    return function.id if isinstance(function, ast.Name) else ""


def test_no_code_can_run_arbitrary_commands() -> None:
    starts = []
    for path in SOURCE.rglob("*.py"):
        name = str(path.relative_to(SOURCE))
        for node in ast.walk(ast.parse(path.read_text())):
            modules: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            for module in modules:
                assert module.split(".")[0] not in FORBIDDEN_IMPORTS, f"{name} imports {module}"
            if isinstance(node, ast.Call):
                function = called_name(node)
                assert function not in FORBIDDEN_CALLS, f"{name}:{node.lineno} calls {function}"
                assert function != "create_subprocess_shell", name
                if function == "create_subprocess_exec":
                    starts.append(name)
    assert sorted(starts) == STARTS_PROGRAMS


def test_yaml_is_only_loaded_safely() -> None:
    for path in SOURCE.rglob("*.py"):
        text = path.read_text()
        for unsafe in ("yaml.load(", "UnsafeLoader", "FullLoader", "yaml.unsafe_load"):
            # A loader derived from SafeLoader may be passed to yaml.load.
            if unsafe in text:
                assert unsafe == "yaml.load(" and "SafeLoader" in text, path


def operations(app: FastAPI) -> list[tuple[str, str]]:
    paths: dict[str, dict[str, Any]] = app.openapi()["paths"]
    return [(method.upper(), path) for path, item in paths.items() for method in item]


def fill(path: str, value: str) -> str:
    while "{" in path:
        start, _, rest = path.partition("{")
        path = start + value + rest.partition("}")[2]
    return path


def test_every_change_needs_a_trusted_origin(app: FastAPI, client: TestClient) -> None:
    changes = [(method, path) for method, path in operations(app) if method != "GET"]
    assert len(changes) > 10
    for method, path in changes:
        response = client.request(
            method, fill(path, "x"), json={}, headers={"Origin": "http://attacker.test"}
        )
        assert response.status_code == 403, (method, path)


@pytest.mark.parametrize(
    "value", ["x", "%00", "..%2f..%2fetc%2fpasswd", "'%20OR%201=1--", "9" * 400]
)
def test_hostile_requests_never_crash_a_route(app: FastAPI, client: TestClient, value: str) -> None:
    bodies: list[Any] = [
        None, [], "text", {}, {"revision": 10**40}, {"scenario_id": "\x00"},
        {"answers": {"a": {"b": []}}},
    ]  # fmt: skip
    for method, path in operations(app):
        for body in bodies if method != "GET" else [None]:
            response = client.request(method, fill(path, value), json=body)
            assert response.status_code < 500, (method, path, body, response.text)
            if not response.is_success and response.content:
                assert set(response.json()) == {"error"}, (method, path)


def test_a_large_history_stays_fast(client: TestClient, settings: Settings) -> None:
    """The limit is far above the usual time, so that only real problems fail."""
    scenario = REGISTRY.get(NATIVE)
    assert scenario is not None
    database, now, first = Database(settings.database_path), utc_now(), uuid.uuid4().hex
    with database.session() as session:
        for number in range(500):
            start = now - timedelta(hours=number + 1)
            session.add(
                Exercise(
                    id=uuid.uuid4().hex if number else first,
                    scenario_id=scenario.id, scenario_name=scenario.name,
                    scenario_version=scenario.version, scenario=scenario.model_dump(mode="json"),
                    status="completed", approval_mode="automatic", planned_by="scenario",
                    created_at=start, started_at=start, ended_at=start + timedelta(minutes=5),
                    agent_id="001", agent_name="test-host-1",
                )
            )  # fmt: skip
        session.flush()
        for number in range(2_000):  # the most that one search stores
            alert = make_alert(number, now, 5)
            session.add(
                ExerciseAlert(
                    exercise_id=first, index_name=alert["_index"], document_id=alert["_id"],
                    alert_time=now, source=alert["_source"], confidence="low", reasons=[],
                )
            )  # fmt: skip
    database.dispose()
    for path in ("", f"/{first}", f"/{first}/alerts", f"/{first}/investigation"):
        started = time.perf_counter()
        assert client.get(f"/api/v1/exercises{path}").status_code == 200
        assert time.perf_counter() - started < 5, path
