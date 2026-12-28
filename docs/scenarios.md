# Writing scenarios

A scenario is one YAML file in `backend/app/scenarios`. The file name must match the scenario ID, for
example `ssh-login-attempts.yaml`. Files are loaded when the application starts. A file with mistakes
is left out and listed on the Scenarios page; the others still work.

Start from an existing file:

| File | Shows |
| --- | --- |
| `ssh-login-attempts.yaml` | Native activity, detected by Wazuh |
| `unexpected-file-changes.yaml` | Native activity, detected by the application or by Wazuh, with automatic cleanup |
| `stolen-account.yaml`, `unfamiliar-web-file.yaml`, `quiet-connections.yaml` | Synthetic records only, no Wazuh needed |

## Fields

| Field | Meaning |
| --- | --- |
| `id`, `version` | Lower-case ID with hyphens. Raise `version` whenever content or scoring changes. |
| `name`, `summary`, `description` | Shown in the library. Do not reveal the answer. |
| `category` | `authentication`, `privilege_escalation`, `file_integrity`, `process` or `network` |
| `difficulty`, `estimated_minutes` | `beginner`, `intermediate` or `advanced` |
| `objectives` | What the analyst learns |
| `telemetry_mode` | `native`, `synthetic` or `mixed` |
| `risk_level` | `none` (synthetic only), `low` or `medium`. High-risk scenarios are not supported. |
| `safety_notes` | Everything that happens on the user's computer, in plain language. Being honest here matters more than keeping the scenario a surprise. |
| `target_requirements` | The only target is `local_endpoint`. `setup` lists what the user must prepare for Wazuh, and the optional `local_setup` for local telemetry. |
| `required_wazuh_sources` | Log sources that Wazuh must collect |
| `allowed_action_ids` | Registered actions that may run. Never commands. |
| `action_plan` | The actions to run, in order. Each has an `action_id`, its `parameters` and `delay_seconds` to wait first. Part of the hidden ground truth. |
| `ai_planning` | Optional. What an AI model may vary. See below. |
| `execution_limits` | `maximum_duration_seconds` (60 to 3600) and `maximum_actions` (0 to 50) |
| `cleanup_policy` | `mode` is `none` or `automatic`, with a `description` |
| `expected_evidence` | What the analyst should find: Wazuh `rule_ids` with optional `local_rule_ids`, or synthetic `event_ids` |
| `synthetic_events` | Invented records |
| `analyst_tasks` | Questions: `single_choice`, `multiple_choice` or `text` |
| `evaluation_rubric` | The ground truth: `summary`, `criteria` and `penalties` |

## Actions

| Action | Parameters | Effect |
| --- | --- | --- |
| `linux.ssh_invalid_user_login` | `username`, starting with `training-` | One SSH login to 127.0.0.1 that fails. No password or key is sent. |
| `linux.training_file_create` | `name` | Creates `training-<name>.txt` in the training directory |
| `linux.training_file_modify` | `name` | Changes that file |
| `linux.training_file_delete` | `name` | Deletes that file |

A plan that uses an unknown or unlisted action, wrong parameters or more actions than allowed is
rejected when the file is loaded. A new action needs a reviewed handler in
`backend/app/engine/actions`; a scenario file cannot add one.

OpenSSH slows down clients that fail repeatedly. Leave at least 8 seconds between login attempts.

## Local telemetry

A native scenario can work without Wazuh when the application itself can detect its activity. Add
`local_rule_ids` next to `rule_ids` in **every** Wazuh evidence item, or in none. Users can then choose
the source, and local telemetry is the default.

| Local rule | Reports | ATT&CK |
| --- | --- | --- |
| `local-file-added` | A new file in the training directory | |
| `local-file-modified` | Different content in a file | T1565.001 |
| `local-file-deleted` | A deleted file | T1070.004, T1485 |
| `local-ssh-unknown-account` | One SSH login attempt with an account that does not exist | T1110.001, T1021.004 |
| `local-ssh-repeated-attempts` | 8 such attempts from one source within 120 seconds. Counting then starts again. | T1110 |

The directory is checked twice a second, so quicker changes to one file count as one. The scenario's
texts, answers and explanations must be true for both sources. The rules are in
`backend/app/engine/local_telemetry.py` and `ssh_monitor.py`; a scenario file cannot add one.

## AI variations

`ai_planning` lets an AI model write a different plan within fixed rules:

| Field | Meaning |
| --- | --- |
| `sequence` | The actions in their order, each with a `minimum` and `maximum` number of repetitions |
| `parameters` | `same` or `different` for all actions |
| `minimum_delay_seconds`, `maximum_delay_seconds` | The range for every pause |
| `guidance` | Advice for the model |

**The correct answers, the expected evidence and the safety notes must be true for every plan that
the rules permit.** Check the extremes: the fewest actions with the longest pauses must still raise
the expected Wazuh rules. The scenario's own plan must follow the rules too. Leave the field out if
this is not possible. Synthetic scenarios cannot have it.

## Ground truth and scoring

Each criterion is one of three types. Their points must add up to exactly 100.

- `answer`: the analyst selects exactly the `correct` options.
- `evidence`: the analyst links at least `minimum` records that match an `evidence_id`.
- `text`: the analyst writes at least `minimum_words`. The content is not judged.

Penalties subtract points for harmful wrong choices.

The scoring rules are in `backend/app/engine/scoring.py`:

- A criterion earns all of its points or none.
- The score is the sum of the criteria minus the penalties, and never below 0. Category scores show the
  criteria only; penalties are listed separately.
- Records marked outside the expected evidence are counted in the results, but cost nothing.
- Levels: excellent from 90, good from 75, developing from 50, otherwise beginning.
- `importance` does not change points. When a `critical` criterion is not met, the level is at most
  developing. `required` and `optional` are information for authors.
- If fewer matching alerts arrived than `minimum`, the points are still lost, and the results say why.

Everything in the rubric, all rule IDs and all
synthetic records stay hidden until an exercise
needs them. The correct answers appear only after the submission.

## Rules

- **Check every Wazuh rule ID** against the ruleset of the supported version, and record it in a
  comment. A test lists the verified IDs; extend it only after checking.
- **Never imitate Wazuh in synthetic records.** Their IDs start with `syn-`, and they have no rule IDs.
- Use documentation addresses: `192.0.2.x`, `198.51.100.x` or `203.0.113.x`.
- Unknown fields, repeated keys and YAML aliases are errors.

## Check a file

```bash
cd backend
.venv/bin/pytest tests/test_scenarios.py
```

`POST /api/v1/scenarios/validate` with `{"content": "<file content>"}` returns all mistakes without
storing anything.
