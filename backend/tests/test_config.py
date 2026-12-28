import stat
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_defaults_are_local() -> None:
    settings = Settings()
    assert settings.host == "127.0.0.1"
    assert settings.allowed_origins == []


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.168.1.10", "example.com"])  # noqa: S104
def test_non_loopback_host_is_rejected(monkeypatch: pytest.MonkeyPatch, host: str) -> None:
    monkeypatch.setenv("SOCSIM_HOST", host)
    with pytest.raises(ValidationError):
        Settings()


@pytest.mark.parametrize(
    "origin",
    ["*", "https://example.com", "http://example.com:80", "http://localhost",
     "http://localhost:80.evil.com", "http://localhost.evil.com:80"],
)  # fmt: skip
def test_non_local_origin_is_rejected(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(allowed_origins=[origin])


def test_data_dir_follows_xdg_and_is_private(tmp_path: Path) -> None:
    settings = Settings()
    settings.ensure_data_dir()
    assert settings.data_dir == tmp_path / "xdg" / "ai-soc-simulator"
    assert stat.S_IMODE(settings.data_dir.stat().st_mode) == 0o700
