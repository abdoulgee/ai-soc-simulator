import sqlite3
from collections.abc import Iterator

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from tests.conftest import BASE_URL


def test_health_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"]["schema_revision"] == body["database"]["expected_revision"] == "0003"


def test_health_reports_schema_mismatch(client: TestClient, settings: Settings) -> None:
    with sqlite3.connect(settings.database_path) as connection:
        connection.execute("UPDATE alembic_version SET version_num = 'other'")
    connection.close()
    body = client.get("/api/v1/health").json()
    assert body["status"] == "degraded"
    assert body["database"]["status"] == "error"


def test_health_reports_unreadable_database(client: TestClient, settings: Settings) -> None:
    client.app.state.system_service._database.dispose()  # type: ignore[attr-defined]
    for suffix in ("-wal", "-shm"):
        settings.database_path.with_name(settings.database_path.name + suffix).unlink(
            missing_ok=True
        )
    settings.database_path.write_bytes(b"this is not a sqlite database" * 100)
    body = client.get("/api/v1/health").json()
    assert body["database"]["status"] == "error"
    assert str(settings.data_dir) not in body["database"]["message"]


def test_system_info(client: TestClient, settings: Settings) -> None:
    body = client.get("/api/v1/system/info").json()
    assert body["database_path"] == str(settings.database_path)
    assert {item["state"] for item in body["integrations"].values()} == {"not_configured"}


def test_setup_is_incomplete_on_a_new_install(client: TestClient) -> None:
    assert client.get("/api/v1/setup/status").json() == {"completed": False}


def test_start_and_stop_are_audited(settings: Settings) -> None:
    for _ in range(2):  # the second run also proves that a restart works
        with TestClient(create_app(settings), base_url=BASE_URL):
            pass
    connection = sqlite3.connect(settings.database_path)
    events = [row[0] for row in connection.execute("SELECT event FROM audit_logs ORDER BY id")]
    connection.close()
    assert events == ["application.started", "application.stopped"] * 2


def test_foreign_host_is_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Host": "evil.example"})
    assert response.status_code == 400


def test_cors_only_allows_the_configured_origin(client: TestClient) -> None:
    allowed = client.get("/api/v1/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
    denied = client.get("/api/v1/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in denied.headers


def _add_probe_routes(app: FastAPI) -> None:
    @app.post("/api/v1/probe")
    def probe(password: int) -> dict[str, int]:
        return {"password": password}

    @app.get("/api/v1/crash")
    def crash() -> None:
        raise RuntimeError("internal detail")

    # Routes match in order, and the frontend is mounted at "/".
    app.router.routes.sort(key=lambda route: getattr(route, "name", "") == "frontend")


def test_origin_guard(app: FastAPI) -> None:
    _add_probe_routes(app)
    with TestClient(app, base_url=BASE_URL) as client:
        url = "/api/v1/probe?password=1"
        for origin in ("https://evil.example", "null", "http://127.0.0.1:9999"):
            response = client.post(url, headers={"Origin": origin})
            assert response.status_code == 403
            assert response.json()["error"]["code"] == "untrusted_origin"
        for origin in ("http://127.0.0.1:8420", "http://127.0.0.1:5173"):
            assert client.post(url, headers={"Origin": origin}).status_code == 200
        assert client.post(url).status_code == 200


def test_errors_share_one_format_and_hide_internals(app: FastAPI) -> None:
    _add_probe_routes(app)
    with TestClient(app, base_url=BASE_URL, raise_server_exceptions=False) as client:
        missing = client.get("/api/v1/missing")
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "not_found"
        assert missing.json()["error"]["request_id"] == missing.headers["x-request-id"]

        invalid = client.post("/api/v1/probe?password=hunter2")
        assert invalid.status_code == 422
        assert invalid.json()["error"]["details"][0]["field"] == "query.password"
        assert "hunter2" not in invalid.text

        crashed = client.get("/api/v1/crash")
        assert crashed.status_code == 500
        assert crashed.json()["error"]["code"] == "internal_error"
        assert "internal detail" not in crashed.text


def test_frontend_routes(client: TestClient) -> None:
    for path in ("/", "/settings", "/exercises/42"):
        response = client.get(path)
        assert response.status_code == 200
        assert "frontend" in response.text
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert client.get("/app.js").text == "// script"
    assert client.get("/missing.js").status_code == 404
    assert client.get("/%2e%2e/data/socsim.db").status_code == 404


def test_api_runs_without_a_frontend_build(settings: Settings) -> None:
    bare = settings.model_copy(update={"frontend_dist": settings.data_dir / "none"})
    with TestClient(create_app(bare), base_url=BASE_URL) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/").status_code == 404


def test_oversized_bodies_are_rejected(client: TestClient) -> None:
    def chunks() -> Iterator[bytes]:  # sent without a Content-Length header
        for _ in range(20):
            yield b"x" * 100_000

    for content in (b"x" * 1_100_000, chunks()):
        response = client.put("/api/v1/wazuh/connections/manager", content=content)
        assert response.status_code == 413
