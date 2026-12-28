import socket
import sqlite3
import stat
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.responses import JSONResponse, Response

from app.core.config import Settings
from tests.fake_wazuh import PASSWORD, USERNAME, Certificates, FakeWazuh, serve

URL = "/api/v1/wazuh/connections"


def details(port: int, certificates: Certificates, /, **changes: Any) -> dict[str, Any]:
    return {
        "host": "127.0.0.1",
        "port": port,
        "username": USERNAME,
        "password": PASSWORD,
        "tls_mode": "pinned",
        "certificate_pem": certificates.wazuh.pem,
    } | changes


def save(client: TestClient, kind: str, data: dict[str, Any]) -> dict[str, Any]:
    response = client.put(f"{URL}/{kind}", json=data)
    assert response.status_code == 200, response.text
    return dict(response.json())


def check(client: TestClient, kind: str) -> dict[str, Any]:
    response = client.post(f"{URL}/{kind}/test")
    assert response.status_code == 200, response.text
    return dict(response.json())


def test_both_connections_work_and_are_independent(
    client: TestClient, fake: FakeWazuh, certificates: Certificates
) -> None:
    save(client, "manager", details(fake.port, certificates))
    states = client.get("/api/v1/system/info").json()["integrations"]
    assert states["wazuh_manager"]["state"] == "not_checked"
    assert states["wazuh_indexer"]["state"] == "not_configured"

    manager = check(client, "manager")
    assert (manager["state"], manager["version"]) == ("check_passed", "4.14.12")
    assert client.get("/api/v1/setup/status").json() == {"completed": False}

    save(client, "indexer", details(fake.port, certificates, password="wrong"))
    indexer = check(client, "indexer")
    assert (indexer["state"], indexer["error_code"]) == ("check_failed", "authentication_failed")
    assert client.get(URL).json()["manager"]["check"]["state"] == "check_passed"

    save(client, "indexer", details(fake.port, certificates))
    assert check(client, "indexer")["state"] == "check_passed"
    assert client.get("/api/v1/setup/status").json() == {"completed": True}


def test_only_read_requests_are_sent(
    client: TestClient, fake: FakeWazuh, certificates: Certificates
) -> None:
    for kind in ("manager", "indexer"):
        save(client, kind, details(fake.port, certificates))
        check(client, kind)
    assert fake.requests == [
        ("POST", "/security/user/authenticate"),
        ("GET", "/"),
        ("GET", "/agents"),
        ("POST", "/wazuh-alerts-4.x-*/_search"),
    ]


def test_password_is_never_returned_logged_or_put_in_the_database(
    client: TestClient,
    settings: Settings,
    fake: FakeWazuh,
    certificates: Certificates,
    capfd: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    saved = client.put(f"{URL}/manager", json=details(fake.port, certificates))
    tested = client.post(f"{URL}/manager/test")
    listed = client.get(URL)
    rejected = client.put(
        f"{URL}/manager", json=details(fake.port, certificates, port="x", password=[PASSWORD])
    )
    assert rejected.status_code == 422
    for response in (saved, tested, listed, rejected):
        assert PASSWORD not in response.text
    assert saved.json()["has_password"] is True
    assert PASSWORD not in capfd.readouterr().err + caplog.text

    connection = sqlite3.connect(settings.database_path)
    assert PASSWORD not in "\n".join(connection.iterdump())
    connection.close()

    secrets = settings.data_dir / "secrets.json"
    assert PASSWORD in secrets.read_text()
    assert stat.S_IMODE(secrets.stat().st_mode) == 0o600


def test_saved_password_and_certificate_are_kept(
    client: TestClient, fake: FakeWazuh, certificates: Certificates
) -> None:
    save(client, "manager", details(fake.port, certificates))
    unchanged = details(fake.port, certificates)
    del unchanged["password"], unchanged["certificate_pem"]
    output = save(client, "manager", unchanged)
    assert output["certificate_fingerprint"].count(":") == 31
    assert check(client, "manager")["state"] == "check_passed"


def test_saved_password_is_not_reused_for_another_server(
    client: TestClient, certificates: Certificates
) -> None:
    save(client, "manager", details(5000, certificates))
    for change in ({"host": "other.example"}, {"port": 5001}):
        moved = details(5000, certificates, **change)
        del moved["password"]
        response = client.put(f"{URL}/manager", json=moved)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "password_required"
    assert client.get(URL).json()["manager"]["host"] == "127.0.0.1"


def test_changing_details_clears_the_old_result(
    client: TestClient, fake: FakeWazuh, certificates: Certificates
) -> None:
    save(client, "manager", details(fake.port, certificates))
    check(client, "manager")
    output = save(client, "manager", details(fake.port, certificates, username="someone"))
    assert output["check"]["state"] == "not_checked"
    assert output["check"]["version"] is None


def test_delete_removes_the_password(
    client: TestClient, settings: Settings, certificates: Certificates
) -> None:
    save(client, "indexer", details(5000, certificates))
    assert client.delete(f"{URL}/indexer").status_code == 204
    assert client.get(URL).json()["indexer"] is None
    assert PASSWORD not in (settings.data_dir / "secrets.json").read_text()
    assert client.delete(f"{URL}/indexer").status_code == 409
    assert client.post(f"{URL}/indexer/test").json()["error"]["code"] == "not_configured"


def test_failing_secret_store_leaves_nothing_half_saved(
    client: TestClient, settings: Settings, certificates: Certificates
) -> None:
    (settings.data_dir / "secrets.json").write_text("not json")
    response = client.put(f"{URL}/manager", json=details(5000, certificates))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "secret_store_unavailable"
    assert client.get(URL).json()["manager"] is None


@pytest.mark.parametrize(
    "change",
    [
        {"host": "https://wazuh.example"}, {"host": "wazuh.example:55000"}, {"host": "a/b"},
        {"host": ""}, {"host": "user@host"}, {"port": 0}, {"port": 70000}, {"username": "a:b"},
        {"username": ""}, {"password": ""}, {"tls_mode": "off"}, {"certificate_pem": "nonsense"},
        {"certificate_pem": "-----BEGIN PRIVATE KEY-----"},
    ],
)  # fmt: skip
def test_invalid_details_are_rejected(
    client: TestClient, certificates: Certificates, change: dict[str, Any]
) -> None:
    response = client.put(f"{URL}/manager", json=details(5000, certificates, **change))
    assert response.status_code == 422


def test_certificate_is_required_for_certificate_modes(
    client: TestClient, certificates: Certificates
) -> None:
    data = details(5000, certificates, certificate_pem=None)
    response = client.put(f"{URL}/manager", json=data)
    assert response.json()["error"]["code"] == "certificate_required"


# TLS, against real HTTPS servers.


@pytest.mark.parametrize(
    ("server", "mode", "trusted", "works"),
    [
        ("wazuh", "system", None, False),
        ("wazuh", "custom_ca", "wazuh", False),  # valid for "localhost", not for 127.0.0.1
        ("wazuh", "pinned", "wazuh", True),
        ("wazuh", "pinned", "other", False),
        ("wazuh", "insecure", None, True),
        ("signed", "system", None, False),
        ("signed", "custom_ca", "ca", True),
        ("signed_wrong_host", "custom_ca", "ca", False),
        # The Indexer certificate is only valid for the address used at installation.
        ("signed_wrong_host", "pinned", "ca", True),
    ],
)
def test_tls_modes(
    client: TestClient,
    certificates: Certificates,
    server: str,
    mode: str,
    trusted: str | None,
    works: bool,
) -> None:
    fake = FakeWazuh()
    pem = getattr(certificates, trusted).pem if trusted else None
    with serve(fake, getattr(certificates, server)):
        save(
            client, "manager", details(fake.port, certificates, tls_mode=mode, certificate_pem=pem)
        )
        result = check(client, "manager")
    assert result["state"] == ("check_passed" if works else "check_failed")
    if not works:
        assert result["error_code"] == "tls_error"
        assert fake.requests == []  # no credentials were sent


def test_connection_failures_have_distinct_codes(
    client: TestClient, certificates: Certificates
) -> None:
    with socket.create_server(("127.0.0.1", 0)) as listener:
        closed_port = listener.getsockname()[1]
    save(client, "manager", details(closed_port, certificates))
    assert check(client, "manager")["error_code"] == "connection_refused"

    save(client, "manager", details(55000, certificates, host="does-not-exist.invalid"))
    assert check(client, "manager")["error_code"] == "host_not_found"


def test_silent_server_times_out(
    client: TestClient, certificates: Certificates, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.integrations.wazuh.transport.TIMEOUT", 0.3)
    with socket.create_server(("127.0.0.1", 0)) as listener:
        save(client, "manager", details(listener.getsockname()[1], certificates))
        assert check(client, "manager")["error_code"] == "timeout"


@pytest.mark.parametrize(
    ("path", "reply", "code"),
    [
        ("/agents", JSONResponse({"title": "Permission Denied"}, 403), "permission_denied"),
        ("/security", JSONResponse({}, 429), "rate_limited"),
        ("/security", JSONResponse({}, 500), "server_error"),
        ("/security", JSONResponse({}, 404), "query_error"),
        ("/security", Response("<html>"), "invalid_response"),
        ("/security", JSONResponse([]), "invalid_response"),
        ("/security", JSONResponse({"data": {}}), "invalid_response"),
        ("/security", Response(status_code=302, headers={"Location": "/"}), "server_error"),
    ],
)
def test_manager_error_replies(
    client: TestClient, fake: FakeWazuh, certificates: Certificates,
    path: str, reply: Response, code: str,
) -> None:  # fmt: skip
    fake.replies[path] = reply
    save(client, "manager", details(fake.port, certificates))
    assert check(client, "manager")["error_code"] == code


def test_wazuh_5_is_reported_as_unsupported(
    client: TestClient, fake: FakeWazuh, certificates: Certificates
) -> None:
    fake.version = "5.0.0"
    save(client, "manager", details(fake.port, certificates))
    result = check(client, "manager")
    assert result["error_code"] == "unsupported_version"
    assert "5.0.0" in result["message"]


def test_indexer_without_alert_indices_says_so(
    client: TestClient, fake: FakeWazuh, certificates: Certificates
) -> None:
    fake.has_indices = False
    save(client, "indexer", details(fake.port, certificates))
    result = check(client, "indexer")
    assert result["state"] == "check_passed"
    assert "no Wazuh 4.x alert indices" in result["message"]


def test_file_store_is_private_from_creation(tmp_path: Path) -> None:
    from app.core.secrets import FileSecretStore

    store = FileSecretStore(tmp_path / "secrets.json")
    assert store.get("a") is None
    store.set("a", "1")
    store.set("b", "2")
    store.delete("a")
    store.delete("missing")
    assert (store.get("a"), store.get("b")) == (None, "2")
    assert [p.name for p in tmp_path.iterdir()] == ["secrets.json"]


def test_auto_store_falls_back_to_a_file(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    import keyring
    from keyring.backends.fail import Keyring as NoKeyring

    from app.core.secrets import create_secret_store

    monkeypatch.setattr(keyring, "get_keyring", NoKeyring)
    automatic = settings.model_copy(update={"secret_store": "auto"})
    assert create_secret_store(automatic).kind == "file"


@pytest.mark.parametrize(
    ("version", "code"),
    [
        ("4.3.0", None),
        ("v4.9.2", None),
        ("4.14.12-rc1", None),
        ("3.13.6", "unsupported_version"),
        ("5.0.0-beta1", "unsupported_version"),
        ("40.1.0", "unsupported_version"),
        ("", "invalid_response"),
        (None, "invalid_response"),
        (4, "invalid_response"),
    ],
)
def test_version_support(
    client: TestClient, fake: FakeWazuh, certificates: Certificates, version: Any, code: str | None
) -> None:
    fake.version = version
    save(client, "manager", details(fake.port, certificates))
    assert check(client, "manager")["error_code"] == code
