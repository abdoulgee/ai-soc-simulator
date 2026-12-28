"""Local telemetry for SSH. The journal is a stand-in; one test uses a private SSH server."""

import asyncio
import json
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.engine import ssh_monitor
from app.engine.action_catalog import ActionCatalogue
from app.engine.actions import create_catalogue
from app.engine.actions.ssh_login import SshLoginParameters, ssh_login_action
from app.engine.local_telemetry import LocalAlert, MonitorError
from app.engine.ssh_monitor import SshMonitor
from app.main import create_app
from tests.conftest import BASE_URL
from tests.fake_journal import FakeJournal
from tests.test_actions import sshd  # noqa: F401
from tests.test_exercises import URL, finish, post, set_delays, start
from tests.test_local_telemetry import alerts_of, rules
from tests.test_scenarios import NATIVE, REGISTRY

ATTEMPT, ATTACK = "local-ssh-unknown-account", "local-ssh-repeated-attempts"


def observe(journal: FakeJournal, *steps: Callable[[], Any]) -> list[list[LocalAlert]]:
    """The alerts of a check after each step."""

    async def run() -> list[list[LocalAlert]]:
        monitor = SshMonitor()
        await monitor.begin()
        results = []
        for step in steps:
            step()
            results.append(await monitor.check())
        return results

    return asyncio.run(run())


@pytest.fixture
def journal(fake_journal: FakeJournal) -> FakeJournal:
    fake_journal.attempt("before")  # older than the exercise
    return fake_journal


def test_attempts_are_reported_once(journal: FakeJournal) -> None:
    first, second = observe(journal, lambda: journal.attempt("training-a"), lambda: None)
    assert second == []
    (alert,) = first
    assert alert.rule_id == ATTEMPT
    assert alert.source["ssh"] == {
        "source_ip": "127.0.0.1", "accounts": ["training-a"], "attempts": 1,
    }  # fmt: skip
    assert alert.source["origin"] == "local"
    assert "wazuh" not in json.dumps(alert.source).lower()


def test_older_attempts_are_never_reported(journal: FakeJournal) -> None:
    (alerts,) = observe(journal, lambda: attempts(journal, 8, -10))
    assert len(alerts) <= 1  # only the first one can be as new as the start


def test_only_the_ssh_server_is_believed(journal: FakeJournal) -> None:
    def add() -> None:
        journal.attempt("fake", uid="1000")  # somebody imitates the server
        journal.attempt("fake", unit="other.service")
        journal.add("Accepted publickey for me from 192.0.2.1 port 1 ssh2")
        journal.add("note: Invalid user x from 192.0.2.1 port 1")
        journal.add(None)  # the journal leaves out text that is too long
        journal.attempt("real", unit="ssh.service")  # the name on Debian and Ubuntu

    (alerts,) = observe(journal, add)
    assert [alert.source["ssh"]["accounts"] for alert in alerts] == [["real"]]


def test_the_client_cannot_choose_the_source_address(journal: FakeJournal) -> None:
    (alerts,) = observe(journal, lambda: journal.attempt("x from 1.2.3.4 port 5", "2001:db8::1"))
    ssh = alerts[0].source["ssh"]
    assert (ssh["source_ip"], ssh["accounts"]) == ("2001:db8::1", ["x from 1.2.3.4 port 5"])


def test_unusual_characters(journal: FakeJournal) -> None:
    (alerts,) = observe(journal, lambda: journal.add([*b"Invalid user \xff from 192.0.2.1 port 9"]))
    assert alerts[0].source["ssh"]["accounts"] == ["\\xff"]


def attempts(journal: FakeJournal, count: int, gap: float, source: str = "127.0.0.1") -> None:
    for number in range(count):
        journal.attempt(f"training-{number}", source, seconds=number * gap)


@pytest.mark.parametrize(
    ("count", "gap", "attacks"),
    [
        (7, 1, 0),
        (8, 17, 1),  # 119 seconds
        (8, 18, 0),  # 126 seconds
        (12, 12, 1),  # the slowest and longest plan that an AI model may write
        (9, 12, 1),  # and the shortest one
        (16, 1, 2),
    ],
)
def test_many_attempts_raise_one_more_alert(
    journal: FakeJournal, count: int, gap: float, attacks: int
) -> None:
    (alerts,) = observe(journal, lambda: attempts(journal, count, gap))
    found = [alert.rule_id for alert in alerts]
    assert (found.count(ATTEMPT), found.count(ATTACK)) == (count, attacks)
    if attacks:
        assert len(alerts[8].source["ssh"]["accounts"]) == 8


def test_sources_are_counted_apart_and_across_checks(journal: FakeJournal) -> None:
    first, second = observe(
        journal,
        lambda: (attempts(journal, 7, 1), attempts(journal, 7, 1, "192.0.2.1")),
        lambda: journal.attempt("training-x", "192.0.2.1", seconds=8),
    )
    assert {alert.rule_id for alert in first} == {ATTEMPT}
    assert [alert.rule_id for alert in second] == [ATTEMPT, ATTACK]


@pytest.mark.parametrize(
    ("program", "message"),
    [
        (None, "no system journal"),
        ("#!/bin/sh\nexit 1\n", "cannot read"),
        ("#!/bin/sh\n", "cannot read"),  # nothing visible for this account
        ("#!/bin/sh\necho nonsense\n", "unexpected format"),
        ("#!/bin/sh\necho '{}'\n", "unexpected format"),
        ('#!/bin/sh\necho \'{"__CURSOR": "--file=/x y"}\'\n', "unexpected format"),
        ("#!/bin/sh\nsleep 30\n", "too long"),
    ],
)
def test_an_unreadable_journal(
    journal: FakeJournal, monkeypatch: pytest.MonkeyPatch, program: str | None, message: str
) -> None:
    monkeypatch.setattr(ssh_monitor, "TIMEOUT_SECONDS", 0.5)
    if program is None:
        journal.program.unlink()
    else:
        journal.replace_program(program)
    with pytest.raises(MonitorError, match=message):
        observe(journal)


def test_a_failed_check_can_be_repeated(journal: FakeJournal) -> None:
    program = journal.program.read_text()

    async def run() -> list[LocalAlert]:
        monitor = SshMonitor()
        await monitor.begin()
        attempts(journal, 8, 1)
        journal.replace_program(program.replace("print(", "print('broken') or print("))
        with pytest.raises(MonitorError):
            await monitor.check()
        journal.replace_program(program)
        return await monitor.check()

    assert len(asyncio.run(run())) == 9


def test_a_flood_is_a_gap(journal: FakeJournal, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ssh_monitor, "MAX_ALERTS", 5)
    with pytest.raises(MonitorError, match="Too many"):
        observe(journal, lambda: attempts(journal, 6, 1))


def test_the_text_of_a_real_ssh_server_is_understood(
    journal: FakeJournal,
    sshd: tuple[int, Path],  # noqa: F811
) -> None:
    port, log = sshd

    def login() -> None:
        action = ssh_login_action(port)
        asyncio.run(action.run(SshLoginParameters(username="training-admin")))

    login()
    (alerts,) = observe(
        journal, lambda: [journal.add(line) for line in log.read_text().splitlines()]
    )
    assert [alert.source["ssh"]["accounts"] for alert in alerts] == [["training-admin"]]


# Through the API.


@pytest.fixture
def client(settings: Settings, journal: FakeJournal) -> Iterator[TestClient]:
    async def login(parameters: Any) -> str:
        journal.attempt(parameters.username)
        return "refused"

    catalogue = ActionCatalogue(
        [
            replace(d, run=login) if d.id == "linux.ssh_invalid_user_login" else d
            for d in create_catalogue(settings).all()
        ]
    )
    with TestClient(
        create_app(settings, catalogue), base_url=BASE_URL, raise_server_exceptions=False
    ) as client:
        set_delays(client, 0)
        yield client


def test_the_ssh_exercise_works_without_wazuh(client: TestClient, journal: FakeJournal) -> None:
    exercise = finish(client, start(client, NATIVE))
    assert (exercise["status"], exercise["telemetry_source"]) == ("completed", "local")
    body = alerts_of(client, exercise["id"])
    assert body["is_complete"]
    assert sorted(rules(body)) == [ATTACK, *[ATTEMPT] * 10]
    assert {item["confidence"] for item in body["items"]} == {"high"}
    for item in body["items"]:
        alert = item["alert"]
        assert (alert["source_ip"], alert["location"]) == ("127.0.0.1", "sshd.service")
        assert alert["full_log"].startswith("Invalid user training-")

    scenario = REGISTRY.get(NATIVE)
    assert scenario is not None
    work = {
        "revision": 0,
        "answers": {
            c.task_id: c.correct if c.type == "answer" else "word " * 40
            for c in scenario.evaluation_rubric.criteria
            if c.type != "evidence"
        },
        "evidence": [{"source": "local", "id": str(item["id"])} for item in body["items"]],
        "notes": [],
        "affected_systems": "",
    }
    assert client.put(f"{URL}/{exercise['id']}/investigation", json=work).status_code == 200
    post(client, f"{exercise['id']}/investigation/submit", {"revision": 1})
    assert client.get(f"/api/v1/reports/{exercise['id']}").json()["score"] == 100


def test_nothing_runs_when_the_journal_cannot_be_read(
    client: TestClient, journal: FakeJournal
) -> None:
    journal.replace_program("#!/bin/sh\nexit 1\n")
    exercise = finish(client, start(client, NATIVE))
    assert (exercise["status"], exercise["actions"]) == ("failed", [])
    assert "cannot read the system journal" in exercise["end_message"]
