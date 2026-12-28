# Architecture notes

`TECHNICAL_ARCHITECTURE.md` describes the target design. This file records what exists and the
decisions made along the way.

## Built so far (Phases 1 to 9)

```
backend/
  app/
    main.py            application factory, startup and shutdown
    __main__.py        command-line entry point
    api/               routes and dependencies
    core/              settings, logging, errors, security middleware, frontend serving,
                       instance lock
    database/          engine, models, migrations, repositories
    engine/            scenarios, action catalogue, safety controller, executor, orchestrator,
                       alert correlation, local telemetry
      actions/         reviewed handlers, the only code that acts on the computer
    scenarios/         built-in scenario files
    ai/                provider interface, adapters, planner and coach
    integrations/wazuh/  Manager and Indexer clients, normalisation
    schemas/           API contracts
    services/          application logic
  alembic/             database migrations
  tests/
frontend/src/
  app/                 router, providers
  components/          layout, navigation, common
  features/            overview, alerts, integrations, scenarios, exercises, investigations, reports, ai, settings, system status
  hooks/ services/ types/ utils/ styles/
scripts/               setup, start, dev, check
```

Tables: `settings` (non-secret values only), `audit_logs`, `wazuh_connections`, `exercises`,
`simulation_actions`, `exercise_alerts`, `investigations`, `evaluations`, `ai_providers` and
`coaching_reports`. Each later phase adds its own tables.

## How an exercise runs

```
scenario action_plan -> SafetyController -> approval (manual mode) -> SafetyController -> Executor
```

- The **safety controller** checks the shape of the proposal, that the action is registered, that the
  scenario permits it, the target, the parameters, the action and time limits, and the risk. It checks
  again right before the action runs. Actions planned by AI take the same path.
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

## Where alerts come from

Each exercise that acts on this computer has one source, fixed when it is created: `local` or `wazuh`.

**Local telemetry** starts only the monitors whose rules the scenario names.

- `engine/local_telemetry.py` watches the training directory. It ignores symbolic links,
  subdirectories and everything outside that directory.
- `engine/ssh_monitor.py` reads new entries of the SSH server from the system journal, with one fixed
  `journalctl` command. It believes only entries that the journal itself attributes to root and to the
  SSH service, because any program can write text that looks like a login attempt. It keeps attempts
  with unknown accounts, also those from other computers, and nothing else.

Both have this in common:

- They only read.
- They are told nothing about the simulation. An alert exists only because a file really changed or
  the SSH server really logged an attempt. If an action fails, there is no alert.
- They begin before the first action and end after the last one, before the cleanup. Nothing from
  before the exercise is read.
- If one cannot begin, the exercise fails with `telemetry_unavailable` and nothing runs. If one cannot
  read later, the exercise page says that alerts may be missing.
- Alerts have their own rule IDs, `origin: "local"`, and no rule level. A file change has no log
  line. The complete observation is stored in `exercise_alerts` and is shown as the raw event.

**Wazuh** alerts are searched in the Indexer, as described next.

## How alerts are related to an exercise

Both sources use the same table of matches. With Wazuh, the search covers one agent, from the
start of the exercise until 10 minutes after its end, or until the next Wazuh exercise starts. Being in that window is never enough. An alert must also match:

| Match | The alert names an account or file that the exercise used | Its rule is expected by the scenario |
| --- | --- | --- |
| High | yes | yes |
| Medium | yes | no |
| Low | no | yes |

- Names are compared as whole words, and files by their full path.
- Matching alerts are copied unchanged, because Wazuh may delete its own copy later.
- The API gives general reasons. It does not reveal the scenario's rule IDs or evidence IDs.
- One search reads up to 2,000 alerts. The page says so when there were more.
- Alert times come from the Wazuh server. Its clock and this computer's clock must agree.

## How an investigation is saved

Evidence, notes, answers and affected systems form one draft. The browser saves it about a second
after the last change and when the page is left. Every save names the revision it is based on. The
backend refuses an outdated revision, so two windows cannot overwrite each other.

Submitting is final and needs a simulation that finished normally. Only alerts and records of the
same exercise can be marked as evidence. The investigation endpoint
never reveals the ground truth.

## How an investigation is scored

`engine/scoring.py` is a pure function of the scenario copy, the answers, the marked records and the
records of the exercise. It uses no clock, randomness, database or AI, so equal input gives an equal
result. Submitting and scoring happen in one transaction. The complete result is stored once in
`evaluations`, with the version of the scoring rules, and is never calculated again. Investigations
submitted before scoring existed are scored when their results are first opened.

`GET /exercises/{id}/evaluation` is the only endpoint that reveals the ground truth, and it refuses to
answer before the submission. The AI explanation, which discusses the result, has the same condition.

## How AI is used

`ai/provider.py` defines a small interface: generate one JSON object that fits a schema, and list the
models. Two adapters implement it: Claude through the official SDK, and any server with the Chat
Completions API. Nothing outside `ai/providers` knows which one is in use.

- **Planner.** A scenario may contain `ai_planning` rules: the order and number of actions, the range
  of the pauses, and whether parameters repeat. The rules are written so that the ground truth holds
  for every plan within them. The model's answer is data. It is checked against the rules and against
  the checks for scenario files, and it is corrected at most once. The accepted plan is stored in the
  exercise before the start, and the safety controller then checks each action twice, as always.
- **No silent fallback.** If the provider fails or the plan is not acceptable, the exercise does not
  start, and the user may choose the fixed plan.
- **Coach.** It reads the stored evaluation and writes only to `coaching_reports`. Advice on unknown
  or already correct findings is dropped. The learner's report could contain instructions for the
  model, but the output is only displayed as text and has no effect on anything else.

## Reports

A report exists for every submitted investigation. It is put together from the rows that the exercise
stored: the scenario copy, the analyst's work, the evaluation, the actions and an AI explanation if
there is one. None of these change after the submission, except that an AI explanation can be added or
replaced, and that alerts arriving late are stored without changing the score.

Answers, notes and alert texts are untrusted. The Markdown export escapes all of it, so a link, image
or HTML in a log line stays plain text. The performance view is calculated in the browser from the
report list and shows only stored results.

## Failures

- **One copy for each data directory.** `core/instance.py` holds a file lock from before the
  migrations until after the shutdown. Without it, a second start would treat a running exercise as
  the remains of a crash, cancel it and delete its files. The system releases the lock after a crash.
- **Stopping does not depend on the database.** If the stop cannot be stored, the action is cancelled
  and cleaned up all the same. An exercise whose end could not be stored can be closed with Stop, but
  not while another one runs, because both may use the same file names.
- **Cleanup continues after an error** and names everything that is left.
- **Requests to Wazuh have a total time limit**, because the read timeout starts again with every
  part of a slow reply.
- **The database file is private** (mode 0600), also when the data directory is not. Database errors
  in the log do not repeat stored values.

`tests/test_failures.py` causes these failures, `tests/test_process.py` kills and restarts the real
application, and `tests/test_hardening.py` checks rules for the whole code base: no shell or `eval`,
two places that start a fixed program, a trusted origin for every change, and no crash on hostile input.

## Decisions

- **One process.** The backend serves the built frontend. Node.js is needed to build, not to run.
- **Loopback only.** The API has no login, so the application refuses any other listen address.
- **Protection from other websites.** The `Host` header must be local (DNS rebinding), and
  state-changing requests from an unknown `Origin` are rejected (CSRF). A content security policy
  blocks external resources. Fonts are bundled.
- **Local telemetry is the default.** The original design needed a Wazuh server for every real alert.
  That server needs more memory and disk space than many laptops have. The application now detects
  the activity of its own exercises. It is no replacement for a SIEM: it watches nothing between
  exercises and nothing but its own training directory and SSH logins.
- **No daemon, no root, no file events.** Checking a small directory twice a second needs no extra
  dependency and no permission.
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
- **Only related alerts are copied.** The SOC Dashboard always reads live from the Indexer.
- **Incomplete searches are errors.** Partial Indexer results would look like missing alerts.
- **Scenario files are the only source.** There is no `scenarios` table. An exercise will store the
  scenario's ID, version and ground truth when it starts, so later edits cannot change its score.
- **Ground truth never reaches the browser early.** The API models list permitted fields one by one,
  and a test searches the responses for rubric text, rule IDs and synthetic records.
- **Handlers never build commands from input.** The SSH handler runs a fixed program with a fixed host
  and options; only a strictly checked user name varies. File handlers accept a name, never a path,
  and refuse symbolic links and existing files.
- **No `draft` state.** Creating an exercise already checks everything, so it begins as `ready`.
- **`completed` describes the simulation.** The investigation has its own state.
- **One exercise at a time.** Activity from two exercises could not be told apart in Wazuh.
- **Pausing stops the clock** for the time limit.
- **The user chooses the local agent.** A matching host name is only suggested, because names are not
  unique. The choice is dropped when the Manager's address changes.
- **One `investigations` table.** The original design had separate tables for notes and evidence. The
  draft is always saved as a whole, so one row keeps it consistent.
- **Stopped exercises cannot be submitted.** Their evidence may be incomplete, and a score would be
  unfair. The draft stays readable and editable.
- **Polling instead of WebSockets.** One local user and one request a second need no second channel.
- **One AI provider at a time.** `/ai/provider` replaces the `/ai/providers` list of the original
  design. A choice for every request would add settings without a use.
- **AI keys stay with their server**, like the Wazuh passwords. Plain HTTP is accepted only for this
  computer. Redirects are not followed.
- **No `reports` table.** The original design had one. A second copy of stored results could only
  become different from them. The API uses the exercise ID for the report.
- **PDF through the browser.** A print style replaces a PDF library.
- **TypeScript 6.0.** `typescript-eslint` does not support TypeScript 7 yet.

## Still to do

- Phase 2: run `tests/live` against a real Wazuh 4.14 server.
- Later: an adapter for Wazuh 5.
- Local telemetry: run the SSH exercise on Debian or Ubuntu, where the service has another name.
- Phase 4: run the native exercises against the real SSH server and a real Wazuh agent.
- Phase 5: confirm the matching rules with real alerts from Wazuh 4.14.
- Phase 8: try a real local model and a real Claude key. Only stand-ins were used so far.
- If WebSockets are added: check `Origin` on them; the current guard covers HTTP only.

## Releases

`scripts/build-release.sh` builds one Python wheel. The files that live outside the Python package in
the repository, the built frontend and the migrations, are copied into `app/bundle` inside it.
`resource_dir` in `core/config.py` uses that directory when it exists.

`packaging/install.sh` creates a new virtual environment for every installation and switches the
command to it only when everything succeeded, so a failed upgrade leaves the old version working.
Dependencies are pinned in `packaging/requirements.txt` and pip checks their hashes. A distribution
package (RPM or DEB) was left out: it would need root and a separate build for each distribution.
