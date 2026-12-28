"""Alembic environment. The database URL comes from the application settings."""

from alembic import context

from app.core.config import Settings
from app.database.database import create_sqlite_engine
from app.database.models import Base, UtcDateTime


def render_item(kind: str, item: object, _context: object) -> str | bool:
    """Migrations must not depend on application code, which changes over time."""
    if kind == "type" and isinstance(item, UtcDateTime):
        return "sa.DateTime()"
    return False


def run_migrations() -> None:
    database_path = context.config.attributes.get("database_path")
    if database_path is None:
        settings = Settings()
        settings.ensure_data_dir()
        database_path = settings.database_path

    engine = create_sqlite_engine(database_path)
    try:
        with engine.connect() as connection:
            # Batch mode is required for most ALTER TABLE operations on SQLite.
            context.configure(
                connection=connection,
                target_metadata=Base.metadata,
                render_as_batch=True,
                render_item=render_item,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported.")
run_migrations()
