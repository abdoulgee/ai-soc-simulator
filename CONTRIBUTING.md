# Contributing

1. Run `scripts/setup.sh` once.
2. Work with `scripts/dev.sh`, which reloads both halves of the application.
3. Run `scripts/check.sh` before submitting. It runs all linters, type checks and tests.

Read `CLAUDE.md` for the project's safety rules. In particular: never add a path from AI output to a
shell, never present synthetic data as Wazuh telemetry, and keep the Wazuh integration read-only.

## Database changes

Edit `backend/app/database/models.py`, then create and review a migration:

```bash
cd backend
export SOCSIM_DATA_DIR="$(mktemp -d)"   # keeps your real data out of it
.venv/bin/alembic upgrade head
.venv/bin/alembic revision --autogenerate --rev-id 0002 -m "short description"
```

A test fails if models and migrations differ. Never edit a released migration.

## API changes

Update `backend/app/schemas`, `frontend/src/types/api.ts` and `docs/api.md` together.
