# API

Base path: `/api/v1`. The OpenAPI schema is at `/api/v1/openapi.json`.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Application and database health. Returns 200 whenever the backend runs; read `status` (`ok` or `degraded`). |
| `GET /system/info` | Version, runtime details, storage paths, and integration status. |
| `GET /setup/status` | Whether initial setup is complete. Always `false` until the Phase 2 setup flow exists. |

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
