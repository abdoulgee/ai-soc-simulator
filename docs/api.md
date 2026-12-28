# API

Base path: `/api/v1`. The OpenAPI schema is at `/api/v1/openapi.json`.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Application and database health. Returns 200 whenever the backend runs; read `status` (`ok` or `degraded`). |
| `GET /system/info` | Version, runtime details, storage paths, and integration status. |
| `GET /setup/status` | Whether both Wazuh connections have worked with their current details. |
| `GET /wazuh/connections` | Both connections, without passwords. |
| `PUT /wazuh/connections/{kind}` | Save the `manager` or `indexer` connection. Leave out `password` or `certificate_pem` to keep the saved one. |
| `DELETE /wazuh/connections/{kind}` | Delete the connection and its password. |
| `POST /wazuh/connections/{kind}/test` | Check the saved connection. A failed check returns 200 with `state: "check_failed"`. |
| `GET /wazuh/alerts` | Search alerts. Requires `start` and `end` with a time zone. Optional: `severity`, `rule_id`, `agent`, `text`, `sort`, `order`, `offset`, `limit` (up to 100). |
| `GET /wazuh/alerts/{index}/{document_id}` | One alert with its unmodified source document in `raw`. |
| `GET /scenarios` | Scenario summaries, and files that were rejected with the reasons. |
| `GET /scenarios/{id}` | One scenario, without its ground truth. |
| `POST /scenarios/validate` | Check scenario YAML sent as `content`. Returns `valid` and `problems`; stores nothing. |

Searches reach the first 10,000 matches. Failures from Wazuh return 502 with one of these codes:
`connection_refused`, `connection_failed`, `host_not_found`, `timeout`, `tls_error`,
`authentication_failed`, `permission_denied`, `rate_limited`, `unsupported_version`, `query_error`,
`server_error`, `invalid_response`, `response_too_large`.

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
