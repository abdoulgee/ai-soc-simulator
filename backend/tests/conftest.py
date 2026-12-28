from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.engine import ssh_monitor
from app.main import create_app
from tests.fake_journal import FakeJournal
from tests.fake_wazuh import Certificates, FakeWazuh, create_certificates, serve

BASE_URL = "http://127.0.0.1:8420"


@pytest.fixture(autouse=True)
def _isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Never let a test touch the real data directory or read the developer's settings."""
    import os

    for name in [n for n in os.environ if n.startswith("SOCSIM_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))


@pytest.fixture(autouse=True)
def fake_journal(
    monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> FakeJournal:
    """Always active: no test may read the journal of this computer."""
    journal = FakeJournal(tmp_path_factory.mktemp("journal"))
    journal.add("Server listening on 127.0.0.1 port 22.")
    monkeypatch.setattr(ssh_monitor, "JOURNALCTL", str(journal.program))
    monkeypatch.setattr(ssh_monitor.SshMonitor, "settle_seconds", 0.0)
    return journal


@pytest.fixture(scope="session")
def certificates(tmp_path_factory: pytest.TempPathFactory) -> Certificates:
    return create_certificates(tmp_path_factory.mktemp("certificates"))


@pytest.fixture
def fake(certificates: Certificates) -> Iterator[FakeWazuh]:
    """A fake Wazuh over real HTTPS, using the self-signed certificate Wazuh generates."""
    wazuh = FakeWazuh()
    with serve(wazuh, certificates.wazuh):
        yield wazuh


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<title>frontend</title>")
    (dist / "app.js").write_text("// script")
    return Settings(
        data_dir=tmp_path / "data",
        frontend_dist=dist,
        allowed_origins=["http://127.0.0.1:5173"],
        # Tests must never touch the developer's keyring.
        secret_store="file",
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, base_url=BASE_URL, raise_server_exceptions=False) as client:
        yield client
