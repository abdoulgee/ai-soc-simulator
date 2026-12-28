# Architecture notes

`TECHNICAL_ARCHITECTURE.md` describes the target design. This file records what exists and the
decisions made along the way.

## Built so far (Phases 1 to 3)

```
backend/
  app/
    main.py            application factory, startup and shutdown
    __main__.py        command-line entry point
    api/               routes and dependencies
    core/              settings, logging, errors, security middleware, frontend serving
    database/          engine, models, migrations, repositories
    engine/            scenario schema, validator and registry
    scenarios/         built-in scenario files
    integrations/wazuh/  Manager and Indexer clients, normalisation
    schemas/           API contracts
    services/          application logic
  alembic/             database migrations
  tests/
frontend/src/
  app/                 router, providers
  components/          layout, navigation, common
  features/            overview, alerts, integrations, scenarios, settings, system status
  hooks/ services/ types/ utils/ styles/
scripts/               setup, start, dev, check
```

Tables: `settings` (non-secret values only), `audit_logs` and `wazuh_connections`. Each later phase adds its own tables.

## Decisions

- **One process.** The backend serves the built frontend. Node.js is needed to build, not to run.
- **Loopback only.** The API has no login, so the application refuses any other listen address.
- **Protection from other websites.** The `Host` header must be local (DNS rebinding), and
  state-changing requests from an unknown `Origin` are rejected (CSRF). A content security policy
  blocks external resources. Fonts are bundled.
- **Synchronous SQLAlchemy.** Database routes are plain `def` functions, which FastAPI runs in a
  thread pool. Async code must use `run_in_threadpool` for database work.
- **Secrets in logs.** Log and audit fields with sensitive names are redacted at any depth, and
  validation errors never repeat the rejected input. Message text is not scanned, so never
  interpolate a credential into a message.
- **Status is never assumed.** If the backend stops answering, dependent statuses become "Unknown".
- **Wazuh 4.x only.** Version 5 has different indices and another schema. The Manager check rejects it.
- **Certificate pinning.** The Manager's default certificate is self-signed and only valid for
  `localhost`, so normal verification fails for remote servers. Trusting one chosen certificate
  avoids pushing users to switch verification off.
- **One connection of each kind.** `PUT /wazuh/connections/{kind}` replaces the
  `POST /wazuh/connections` of the original design.
- **Saved passwords stay with their server.** Changing the host or port requires the password again.
- **Alerts are read live, not copied.** The `alerts` table arrives with correlation in Phase 5.
- **Incomplete searches are errors.** Partial Indexer results would look like missing alerts.
- **Scenario files are the only source.** There is no `scenarios` table. An exercise will store the
  scenario's ID, version and ground truth when it starts, so later edits cannot change its score.
- **Ground truth never reaches the browser early.** The API models list permitted fields one by one,
  and a test searches the responses for rubric text, rule IDs and synthetic records.
- **TypeScript 6.0.** `typescript-eslint` does not support TypeScript 7 yet.

## Still to do

- Phase 2: run `tests/live` against a real Wazuh 4.14 server.
- Phase 5: `GET /wazuh/agents`, needed to choose authorised targets.
- Later: an adapter for Wazuh 5.
- Phase 4: reject scenarios that name an action missing from the action catalogue. Until then only
  the format of action IDs is checked.
- Phase 4: check `Origin` on WebSocket connections; the current guard covers HTTP only.
- Phase 11: the migrations folder is read from the source tree, so packaging must include it.
