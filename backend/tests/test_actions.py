import asyncio
import getpass
import os
import shutil
import socket
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.engine.action_catalog import ActionDefinition, ActionFailed, ActionParameters
from app.engine.actions import ssh_login
from app.engine.actions.ssh_login import SshLoginParameters, build_arguments, ssh_login_action
from app.engine.actions.training_files import TrainingFileParameters, TrainingFiles
from app.engine.executor import SimulationExecutor
from app.engine.safety_controller import Approved

SSHD = "/usr/sbin/sshd"


# Training files.


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    path = tmp_path / "training"
    path.mkdir()
    return path


NAME = TrainingFileParameters(name="report")


def test_file_actions(directory: Path) -> None:
    files, path = TrainingFiles(directory), directory / "training-report.txt"
    asyncio.run(files.create(NAME))
    before = path.read_text()
    assert path.stat().st_mode & 0o777 == 0o600
    asyncio.run(files.modify(NAME))
    assert path.read_text() != before
    asyncio.run(files.delete(NAME))
    assert not path.exists()


def test_existing_files_are_never_overwritten(directory: Path) -> None:
    path = directory / "training-report.txt"
    path.write_text("mine")
    with pytest.raises(ActionFailed, match="already exists"):
        asyncio.run(TrainingFiles(directory).create(NAME))
    assert path.read_text() == "mine"


def test_symbolic_links_are_refused(directory: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("untouched")
    (directory / "training-report.txt").symlink_to(outside)
    files = TrainingFiles(directory)
    for action in (files.create, files.modify, files.delete):
        with pytest.raises(ActionFailed):
            asyncio.run(action(NAME))
    assert outside.read_text() == "untouched"

    linked = tmp_path / "linked"
    linked.symlink_to(directory)
    with pytest.raises(ActionFailed, match="cannot be opened"):
        asyncio.run(TrainingFiles(linked).create(TrainingFileParameters(name="other")))


@pytest.mark.parametrize("name", ["../x", "a/b", "", ".", "a.txt", "A", "a\n", "a" * 21])
def test_file_names_cannot_be_paths(name: str) -> None:
    with pytest.raises(ValueError, match="name"):
        TrainingFileParameters(name=name)


def test_cleanup_removes_only_named_files_and_can_repeat(directory: Path) -> None:
    files = TrainingFiles(directory)
    asyncio.run(files.create(NAME))
    (directory / "training-other.txt").write_text("keep")
    files.cleanup([NAME, NAME])
    files.cleanup([NAME])
    assert [p.name for p in directory.iterdir()] == ["training-other.txt"]


# SSH, against a private server started by the test. The system's SSH server is never contacted.


def test_ssh_arguments_are_fixed() -> None:
    arguments = build_arguments("training-a", 22)
    assert arguments[0] == "/usr/bin/ssh"
    assert arguments[-7:] == ["-p", "22", "-l", "training-a", "--", "127.0.0.1", "true"]
    for option in ("BatchMode=yes", "PreferredAuthentications=none", "IdentityAgent=none"):
        assert option in arguments


def test_existing_accounts_are_never_used(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ssh_login.pwd, "getpwnam", lambda name: object())
    with pytest.raises(ActionFailed, match="exists on this computer"):
        asyncio.run(ssh_login_action(1).run(SshLoginParameters(username="training-a")))


@pytest.fixture
def sshd(tmp_path: Path) -> Iterator[tuple[int, Path]]:
    if not (os.access(SSHD, os.X_OK) and shutil.which("ssh-keygen")):
        pytest.skip("OpenSSH server is not installed")
    key, log = tmp_path / "host_key", tmp_path / "sshd.log"
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)  # noqa: S603, S607
    with socket.create_server(("127.0.0.1", 0)) as probe:
        port = probe.getsockname()[1]
    config = tmp_path / "sshd_config"
    config.write_text(
        f"ListenAddress 127.0.0.1\nPort {port}\nHostKey {key}\nPidFile none\nUsePAM no\n"
        f"AllowUsers {getpass.getuser()}\nAuthorizedKeysFile none\n"
    )
    process = subprocess.Popen([SSHD, "-D", "-f", str(config), "-E", str(log)])  # noqa: S603
    try:
        for _ in range(100):
            if log.exists() and "listening" in log.read_text():
                break
            time.sleep(0.05)
        else:
            pytest.skip("a private OpenSSH server cannot run here")
        yield port, log
    finally:
        process.terminate()
        process.wait(5)


def test_ssh_login_is_refused_and_logged(sshd: tuple[int, Path]) -> None:
    port, log = sshd
    result = asyncio.run(ssh_login_action(port).run(SshLoginParameters(username="training-admin")))
    assert result == "The SSH server refused the login of training-admin."
    entries = log.read_text()
    # The exact text that Wazuh rule 5710 and the ssh-invalid-user decoder look for.
    assert "Invalid user training-admin from 127.0.0.1" in entries
    assert "Failed password" not in entries
    assert "Accepted" not in entries


def test_ssh_without_a_server_is_reported() -> None:
    with socket.create_server(("127.0.0.1", 0)) as probe:
        port = probe.getsockname()[1]
    with pytest.raises(ActionFailed, match="not accepting connections"):
        asyncio.run(ssh_login_action(port).run(SshLoginParameters(username="training-a")))


def test_stopping_kills_the_ssh_client() -> None:
    async def scenario(port: int) -> tuple[str, float]:
        stop = asyncio.Event()
        action = Approved(ssh_login_action(port), SshLoginParameters(username="training-stopme"))
        asyncio.get_running_loop().call_later(0.5, stop.set)
        started = time.monotonic()
        result = await SimulationExecutor().execute(action, stop)
        return result.status, time.monotonic() - started

    with socket.create_server(("127.0.0.1", 0)) as silent:  # accepts, but never answers
        status, duration = asyncio.run(scenario(silent.getsockname()[1]))
    assert status == "cancelled"
    assert duration < 2
    processes = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True, check=True)  # noqa: S607
    assert "training-stopme" not in processes.stdout


# Executor.


def approved(run: Any, timeout: float = 5) -> Approved:
    definition = ActionDefinition(
        id="test.action", description="", parameters=ActionParameters, risk_level="low",
        target="local_endpoint", timeout_seconds=timeout, cancellation="", cleanup_description="",
        run=run,
    )  # fmt: skip
    return Approved(definition, ActionParameters())


def test_executor_enforces_the_timeout() -> None:
    ended = []

    async def slow(_: ActionParameters) -> str:
        try:
            await asyncio.sleep(60)
        finally:
            ended.append(True)
        return ""

    async def main() -> Any:
        return await SimulationExecutor().execute(approved(slow, 0.05), asyncio.Event())

    result = asyncio.run(main())
    assert (result.status, result.code, ended) == ("failed", "timeout", [True])


def test_executor_hides_unexpected_errors() -> None:
    async def broken(_: ActionParameters) -> str:
        raise RuntimeError("internal detail")

    async def main() -> Any:
        return await SimulationExecutor().execute(approved(broken), asyncio.Event())

    result = asyncio.run(main())
    assert (result.status, result.code) == ("failed", "internal_error")
    assert "internal detail" not in result.message


def test_executor_runs_nothing_after_a_stop_or_without_approval() -> None:
    async def never(_: ActionParameters) -> str:
        raise AssertionError

    async def main() -> Any:
        stop = asyncio.Event()
        stop.set()
        with pytest.raises(TypeError):
            await SimulationExecutor().execute({"action_id": "x"}, stop)  # type: ignore[arg-type]
        return await SimulationExecutor().execute(approved(never), stop)

    assert asyncio.run(main()).code == "not_started"


def test_executor_runs_one_action_at_a_time() -> None:
    running, most = 0, 0

    async def count(_: ActionParameters) -> str:
        nonlocal running, most
        running += 1
        most = max(most, running)
        await asyncio.sleep(0.01)
        running -= 1
        return "ok"

    async def main() -> None:
        executor, stop = SimulationExecutor(), asyncio.Event()
        await asyncio.gather(*(executor.execute(approved(count), stop) for _ in range(5)))

    asyncio.run(main())
    assert most == 1
