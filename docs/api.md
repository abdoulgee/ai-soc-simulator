# API

Base path: `/api/v1`. The OpenAPI schema is at `/api/v1/openapi.json`.

Any request that needs the database can return 503 with the code `database_error`, for example when
the disk is full.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Application and database health. Returns 200 whenever the backend runs; read `status` (`ok` or `degraded`). |
| `GET /system/info` | Version, runtime details, storage paths, and integration status. |
| `GET /setup/status` | Whether both Wazuh connections have worked with their current details. |
| `GET /wazuh/connections` | Both connections, without passwords. |
| `PUT /wazuh/connections/{kind}` | Save the `manager` or `indexer` connection. Leave out `password` or `certificate_pem` to keep the saved one. |
| `DELETE /wazuh/connections/{kind}` | Delete the connection and its password. |
| `POST /wazuh/connections/{kind}/test` | Check the saved connection. A failed check returns 200 with `state: "check_failed"`. |
| `GET /wazuh/agents` | Agents known to the Manager. `has_local_name` is a hint that the agent has this computer's host name. |
| `GET /wazuh/endpoint`, `PUT /wazuh/endpoint` | The agent of this computer. Choose it with `agent_id`. |
| `GET /wazuh/alerts` | Search alerts. Requires `start` and `end` with a time zone. Optional: `severity`, `rule_id`, `agent`, `text`, `sort`, `order`, `offset`, `limit` (up to 100). |
| `GET /wazuh/alerts/{index}/{document_id}` | One alert with its unmodified source document in `raw`. |
| `GET /scenarios` | Scenario summaries, and files that were rejected with the reasons. `telemetry_sources` lists who can detect the activity, the default first. |
| `GET /scenarios/{id}` | One scenario, without its ground truth. |
| `POST /scenarios/validate` | Check scenario YAML sent as `content`. Returns `valid` and `problems`; stores nothing. |
| `GET /exercises` | All exercises, newest first. |
| `POST /exercises` | Create an exercise from `scenario_id`. `approval_mode` is `automatic` (default) or `manual`. `planned_by` is `scenario` (default) or `ai`. `telemetry_source` is `local` or `wazuh`; without it, the scenario's default is used. Nothing runs yet. |
| `GET /exercises/{id}` | Status, simulation actions and synthetic records. Poll it while the exercise is active. |
| `POST /exercises/{id}/start` | Start. Activity on this computer needs `confirm_local_activity: true`. Wazuh telemetry also needs two passed checks and an active agent on this computer. With `planned_by: "ai"`, the AI provider is asked for the plan first, which can take minutes. |
| `POST /exercises/{id}/pause`, `/resume` | Hold and continue. A running action finishes first. |
| `POST /exercises/{id}/stop` | Cancel the current action, clean up and end. Discards an exercise that has not started. Also closes one whose end could not be saved. |
| `POST /exercises/{id}/actions/{action_id}/approve`, `/reject` | Decide on the action that is waiting. |
| `GET /exercises/{id}/alerts` | Related alerts found so far, with `confidence` and `reasons`. `origin` is `local` or `wazuh`. |
| `POST /exercises/{id}/alerts/refresh` | Search the Indexer again. Alerts found earlier are kept. With local telemetry this returns the stored alerts. |
| `GET /exercises/{id}/investigation` | The analyst's work and the questions, without the correct answers. |
| `PUT /exercises/{id}/investigation` | Save the whole draft. `revision` must be the latest one. |
| `POST /exercises/{id}/investigation/submit` | Submit that `revision`. Final. The work is scored in the same step. |
| `GET /exercises/{id}/evaluation` | Score, findings, correct answers and recommendations. Only after submission. |
| `GET /exercises/{id}/coaching` | The stored AI explanation, or `null`. |
| `POST /exercises/{id}/coaching` | Ask the AI provider for an explanation. Only after submission. Replaces the earlier one. Never changes the evaluation. |
| `GET /reports` | One summary for each submitted investigation, newest first. |
| `GET /reports/{id}` | The full report. `id` is the exercise ID. Returns 409 `not_submitted` before the submission, because it contains the answers. |
| `GET /reports/{id}/export` | The report as a file. `format` is `markdown` (default) or `json`. |
| `GET`, `PUT`, `DELETE /ai/provider` | The AI provider, without its key. Leave out `api_key` to keep the saved one. |
| `PUT /ai/provider/enabled` | Turn AI on or off with `enabled`. |
| `POST /ai/provider/test` | Check the saved provider by listing its models. A failed check returns 200 with `state: "check_failed"`. |
| `GET /ai/provider/models` | Model names that the provider offers. |

Exercise requests that do not fit the current state return 409: `invalid_state`, `exercise_active`,
`wazuh_not_ready`, `endpoint_not_chosen`, `endpoint_changed`, `endpoint_not_active`,
`no_wazuh_telemetry`, `revision_conflict`, `already_submitted`, `simulation_not_finished`,
`empty_investigation` or `not_submitted`. A missing confirmation returns
422 with `confirmation_required`, and a source that the scenario does not support returns 422 with
`telemetry_source_not_supported`.

Searches reach the first 10,000 matches. Failures from Wazuh return 502 with one of these codes:
`connection_refused`, `connection_failed`, `host_not_found`, `timeout`, `tls_error`,
`authentication_failed`, `permission_denied`, `rate_limited`, `unsupported_version`, `query_error`,
`server_error`, `invalid_response`, `response_too_large`.

AI requests return 409 with `ai_not_configured`, `ai_disabled` or `ai_busy`, and 422 with
`ai_planning_not_supported`. Failures of the provider return 502 with codes such as
`authentication_failed`, `model_not_found`, `rate_limited`, `timeout`, `refused`, `invalid_response`
or `invalid_plan`.

Every error has the same shape:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The request is not valid.",
    "request_id": "59ff1caca1de428d982a3318e3eb8c6c",
    "details": [{ "field": "query.limit", "message": "Input should be a valid integer" }]
  }
}
```

`request_id` matches the `X-Request-ID` response header and the backend log. The exception is an
untrusted `Host` header, which is rejected with a plain-text 400.
