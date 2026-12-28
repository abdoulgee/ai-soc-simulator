# Architecture notes

`TECHNICAL_ARCHITECTURE.md` describes the target design. This file records what exists and the
decisions made along the way.

## Built so far (Phases 1 to 4)

```
backend/
  app/
    main.py            application factory, startup and shutdown
    __main__.py        command-line entry point
    api/               routes and dependencies
    core/              settings, logging, errors, security middleware, frontend serving
    database/          engine, models, migrations, repositories
    engine/            scenarios, action catalogue, safety controller, executor, orchestrator
      actions/         reviewed handlers, the only code that acts on the computer
    scenarios/         built-in scenario files
    integrations/wazuh/  Manager and Indexer clients, normalisation
    schemas/           API contracts
    services/          application logic
  alembic/             database migrations
  tests/
frontend/src/
  app/                 router, providers
  components/          layout, navigation, common
  features/            overview, alerts, integrations, scenarios, exercises, settings, system status
  hooks/ services/ types/ utils/ styles/
scripts/               setup, start, dev, check
```

Tables: `settings` (non-secret values only), `audit_logs`, `wazuh_connections`, `exercises` and
`simulation_actions`. Each later phase adds its own tables.

## How an exercise runs

```
scenario action_plan -> SafetyController -> approval (manual mode) -> SafetyController -> Executor
```

- The **safety controller** checks the shape of the proposal, that the action is registered, that the
  scenario permits it, the target, the parameters, the action and time limits, and the risk. It checks
  again right before the action runs. AI proposals (Phase 8) must take the same path.
- The **executor** accepts only the controller's approval object, runs one action at a time, and
  applies the action's timeout.
- The **orchestrator** owns the lifecycle. Every state change is checked, stored and audited together.

| From | To |
| --- | --- |
| `ready` | `running`, `cancelled` |
| `running` | `paused`, `stopping`, `completed`, `failed` |
| `paused` | `running`, `stopping`, `failed` |
| `stopping` | `cancelled`, `failed` |

**Stop** cancels the current action, prevents all later ones, then cleans up. Closing the application
does the same. After a crash, the next start cleans up and marks the exercise as cancelled. Nothing
is ever resumed automatically.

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
- **Handlers never build commands from input.** The SSH handler runs a fixed program with a fixed host
  and options; only a strictly checked user name varies. File handlers accept a name, never a path,
  and refuse symbolic links and existing files.
- **No `draft` state.** Creating an exercise already checks everything, so it begins as `ready`.
- **`completed` describes the simulation.** The investigation gets its own state in Phase 6.
- **One exercise at a time.** Activity from two exercises could not be told apart in Wazuh.
- **Pausing stops the clock** for the time limit.
- **Polling instead of WebSockets.** One local user and one request a second need no second channel.
- **TypeScript 6.0.** `typescript-eslint` does not support TypeScript 7 yet.

## Still to do

- Phase 2: run `tests/live` against a real Wazuh 4.14 server.
- Phase 5: `GET /wazuh/agents`, needed to choose authorised targets.
- Later: an adapter for Wazuh 5.
- Phase 4: run the native exercises against the real SSH server and a real Wazuh agent.
- If WebSockets are added: check `Origin` on them; the current guard covers HTTP only.
- Phase 11: the migrations folder is read from the source tree, so packaging must include it.
