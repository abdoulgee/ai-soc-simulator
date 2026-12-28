"""Run and inspect Alembic migrations from application code."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection

from app.core.config import BACKEND_ROOT, resource_dir


def _config(database_path: Path | None = None) -> Config:
    config = Config()
    scripts = resource_dir("migrations", BACKEND_ROOT / "alembic")
    config.set_main_option("script_location", str(scripts).replace("%", "%%"))
    config.attributes["database_path"] = database_path
    return config


def upgrade_to_head(database_path: Path) -> None:
    command.upgrade(_config(database_path), "head")


def head_revision() -> str | None:
    return ScriptDirectory.from_config(_config()).get_current_head()


def current_revision(connection: Connection) -> str | None:
    return MigrationContext.configure(connection).get_current_revision()
