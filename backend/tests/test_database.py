import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect, select
from sqlalchemy.exc import StatementError

from app.database.database import Database
from app.database.migrations import _config, current_revision, head_revision, upgrade_to_head
from app.database.models import AuditLog, Base
from app.database.repositories.audit import AuditRepository
from app.database.repositories.settings import SettingsRepository


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    # A percent sign and a space check that the path survives Alembic's config handling.
    directory = tmp_path / "data 100%"
    directory.mkdir()
    path = directory / "test.db"
    upgrade_to_head(path)
    return path


@pytest.fixture
def database(db_path: Path) -> Database:
    return Database(db_path)


def test_migrations_match_models(database: Database) -> None:
    with database.engine.connect() as connection:
        assert current_revision(connection) == head_revision()
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []


def test_upgrade_is_repeatable_and_keeps_data(db_path: Path, database: Database) -> None:
    with database.session() as session:
        SettingsRepository(session).set("k", {"a": 1})
    upgrade_to_head(db_path)
    with database.session() as session:
        assert SettingsRepository(session).get("k") == {"a": 1}


def test_downgrade_removes_tables(db_path: Path, database: Database) -> None:
    command.downgrade(_config(db_path), "base")
    assert inspect(database.engine).get_table_names() == ["alembic_version"]


def test_connection_pragmas(database: Database) -> None:
    with database.engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"


def test_settings_overwrite_and_default(database: Database) -> None:
    with database.session() as session:
        repository = SettingsRepository(session)
        assert repository.get("missing", "fallback") == "fallback"
        repository.set("k", 1)
    with database.session() as session:
        SettingsRepository(session).set("k", 2)
    with database.session() as session:
        assert SettingsRepository(session).get("k") == 2


def test_session_rolls_back_on_error(database: Database) -> None:
    with pytest.raises(RuntimeError), database.session() as session:
        SettingsRepository(session).set("k", 1)
        session.flush()
        raise RuntimeError
    with database.session() as session:
        assert SettingsRepository(session).get("k") is None


def test_audit_redacts_secrets_and_keeps_utc(db_path: Path, database: Database) -> None:
    before = datetime.now(UTC)
    with database.session() as session:
        AuditRepository(session).record("test.event", user="admin", password="hunter2")  # noqa: S106
    with database.session() as session:
        entry = session.scalars(select(AuditLog)).one()
        assert before <= entry.occurred_at <= datetime.now(UTC)
        assert entry.details["user"] == "admin"
    raw = sqlite3.connect(db_path)
    assert "hunter2" not in raw.execute("SELECT details FROM audit_logs").fetchone()[0]
    raw.close()


def test_naive_datetimes_are_rejected(database: Database) -> None:
    with pytest.raises(StatementError), database.session() as session:
        session.add(AuditLog(event="x", details={}, occurred_at=datetime(2026, 1, 1)))
