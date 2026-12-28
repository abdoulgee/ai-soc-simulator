"""The command line, and finding files in an installed release."""

import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from signal import SIGHUP

import httpx
import pytest

from app import APP_NAME, __main__, __version__
from app.core import config

REPOSITORY = Path(__file__).resolve().parents[2]


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def test_versions_agree() -> None:
    for name in ("backend/pyproject.toml", "frontend/package.json"):
        text = (REPOSITORY / name).read_text()
        match = re.search(r'^\s*"?version"?\s*[=:]\s*"([^"]+)"', text, re.MULTILINE)
        assert match and match[1] == __version__, name


def test_version_option(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        __main__.main(["--version"])
    assert stopped.value.code == 0
    assert capsys.readouterr().out == f"{APP_NAME} {__version__}\n"


def test_bundled_files_are_preferred(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "source"
    monkeypatch.setattr(config, "BUNDLE_DIR", tmp_path / "bundle")
    assert config.resource_dir("frontend", source) == source
    (tmp_path / "bundle" / "frontend").mkdir(parents=True)
    assert config.resource_dir("frontend", source) == tmp_path / "bundle" / "frontend"


def test_closing_the_terminal_shuts_down_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    port = _free_port()
    monkeypatch.setenv("SOCSIM_PORT", str(port))
    monkeypatch.setenv("SOCSIM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("SOCSIM_SECRET_STORE", "file")
    log = tmp_path / "log"
    with log.open("w") as output:
        process = subprocess.Popen([sys.executable, "-m", "app"], stderr=output)
    try:
        url = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 30
        while not __main__._already_running(url):
            assert process.poll() is None and time.monotonic() < deadline, log.read_text()
            time.sleep(0.1)
        # A second start must not touch the running one.
        with pytest.raises(SystemExit) as stopped:
            __main__.main([])
        assert stopped.value.code == 1
        assert httpx.get(url, trust_env=False).status_code in (200, 404)
        process.send_signal(SIGHUP)
        process.wait(timeout=15)
    finally:
        process.kill()
        process.wait()
    assert "Application stopped" in log.read_text()
