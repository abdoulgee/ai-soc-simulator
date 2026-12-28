"""Application settings, read from SOCSIM_* environment variables."""

import os
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
# Only in an installed release: scripts/build-release.sh puts the files that live outside the
# Python package in a source checkout here.
BUNDLE_DIR = Path(__file__).resolve().parents[1] / "bundle"


def resource_dir(name: str, source: Path) -> Path:
    """The bundled copy in an installed release, or ``source`` in a source checkout."""
    bundled = BUNDLE_DIR / name
    return bundled if bundled.is_dir() else source


def default_data_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(base) / "ai-soc-simulator"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SOCSIM_", extra="ignore")

    # The API has no user authentication, so only loopback addresses are accepted.
    host: Literal["127.0.0.1", "localhost"] = "127.0.0.1"
    port: int = Field(default=8420, ge=1024, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    data_dir: Path = Field(default_factory=default_data_dir)
    frontend_dist: Path = resource_dir("frontend", BACKEND_ROOT.parent / "frontend" / "dist")
    # "auto" uses the desktop keyring when there is one, otherwise a file only the user can read.
    secret_store: Literal["auto", "keyring", "file"] = "auto"  # noqa: S105
    # Extra browser origins allowed to call the API. Only the Vite dev server needs this.
    allowed_origins: list[str] = []

    @field_validator("data_dir", "frontend_dist")
    @classmethod
    def _absolute(cls, value: Path) -> Path:
        return value.expanduser().resolve()

    @field_validator("allowed_origins")
    @classmethod
    def _local_origins_only(cls, value: list[str]) -> list[str]:
        for origin in value:
            host, separator, port = origin.removeprefix("http://").partition(":")
            if (
                not origin.startswith("http://")
                or host not in ("127.0.0.1", "localhost")
                or not separator
                or not port.isdecimal()
            ):
                raise ValueError("origins must look like http://127.0.0.1:<port>")
        return value

    @property
    def database_path(self) -> Path:
        return self.data_dir / "socsim.db"

    @property
    def training_dir(self) -> Path:
        """The only directory in which file actions work."""
        return self.data_dir / "training-files"

    @property
    def trusted_origins(self) -> frozenset[str]:
        own = {f"http://{host}:{self.port}" for host in ("127.0.0.1", "localhost")}
        return frozenset(own | set(self.allowed_origins))

    def ensure_data_dir(self) -> None:
        """Create the data directory, readable only by the current user."""
        self.data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.training_dir.mkdir(exist_ok=True, mode=0o700)
