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

## Working without Wazuh

`backend/tests/fake_wazuh.py` imitates the parts of Wazuh that the application uses, with alerts
marked "TEST FIXTURE". Start it from `backend`, then connect both integrations to `127.0.0.1`, port
55999, with the credentials at the top of that file and the certificate it prints. Use a separate
`SOCSIM_DATA_DIR` and `SOCSIM_SECRET_STORE=file`, so that your real settings stay untouched.

```bash
.venv/bin/python -m tests.fake_wazuh /tmp/fake-wazuh
```
