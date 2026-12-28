"""A stand-in for Wazuh 4.14 used by automated tests and manual UI checks.

This is test equipment. Its alerts are invented and say so; the application never uses it.
Run it with ``python -m tests.fake_wazuh <directory>`` to try the interface without Wazuh.
"""

import base64
import datetime as dt
import fnmatch
import socket
import ssl
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

USERNAME, PASSWORD = "analyst", "test-password"
TOKEN = "fake.jwt.token"
INDEX = "wazuh-alerts-4.x-2026.01.01"


@dataclass(frozen=True)
class KeyPair:
    certificate: Path
    key: Path

    @property
    def pem(self) -> str:
        return self.certificate.read_text()


@dataclass(frozen=True)
class Certificates:
    wazuh: KeyPair  # like the one the Wazuh Manager generates: self-signed, "localhost" only
    other: KeyPair  # same shape, different key
    ca: KeyPair
    signed: KeyPair  # signed by ``ca`` for 127.0.0.1
    signed_wrong_host: KeyPair


def create_certificates(directory: Path) -> Certificates:
    now = dt.datetime.now(dt.UTC)

    def create(
        name: str, issuer: str | None, san: x509.GeneralName | None, is_ca: bool = False
    ) -> KeyPair:
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
        issuer_name, issuer_key = subject, key
        if issuer:
            issuer_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, issuer)])
            loaded = serialization.load_pem_private_key(
                (directory / f"{issuer}.key").read_bytes(), None
            )
            assert isinstance(loaded, rsa.RSAPrivateKey)
            issuer_key = loaded
        builder = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer_name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(minutes=5))
            .not_valid_after(now + dt.timedelta(days=30))
        )
        if san:
            builder = builder.add_extension(x509.SubjectAlternativeName([san]), critical=False)
        if is_ca:
            builder = builder.add_extension(x509.BasicConstraints(True, None), critical=False)
        pair = KeyPair(directory / f"{name}.crt", directory / f"{name}.key")
        pair.certificate.write_bytes(
            builder.sign(issuer_key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM)
        )
        pair.key.write_bytes(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        return pair

    import ipaddress

    localhost = x509.DNSName("localhost")
    address = x509.IPAddress(ipaddress.ip_address("127.0.0.1"))
    return Certificates(
        wazuh=create("wazuh.com", None, localhost),
        other=create("other", None, localhost),
        ca=create("ca", None, None, is_ca=True),
        signed=create("signed", "ca", address),
        signed_wrong_host=create("signed-wrong", "ca", x509.DNSName("elsewhere.test")),
    )


def make_alert(number: int, when: dt.datetime, level: int, **overrides: Any) -> dict[str, Any]:
    source: dict[str, Any] = {
        "id": f"1700000000.{number:06}",
        "timestamp": when.strftime("%Y-%m-%dT%H:%M:%S.000+0000"),
        "rule": {
            "id": str(5700 + level),
            "level": level,
            "description": f"TEST FIXTURE alert {number}, level {level}",
            "groups": ["test_fixture", "sshd"],
            "mitre": {"id": ["T1110"], "tactic": ["Credential Access"],
                      "technique": ["Brute Force"]},
        },
        "agent": {"id": f"00{number % 2 + 1}", "name": f"test-host-{number % 2 + 1}",
                  "ip": "192.0.2.10"},
        "manager": {"name": "test-manager"},
        "decoder": {"name": "sshd"},
        "location": "journald",
        "data": {"srcip": "192.0.2.99"},
        "full_log": "TEST FIXTURE: not real telemetry",
        "custom": {"kept": True},
    }  # fmt: skip
    return {"_index": INDEX, "_id": f"doc-{number}", "_source": source | overrides}


@dataclass
class FakeWazuh:
    version: str = "4.14.12"
    documents: list[dict[str, Any]] = field(default_factory=list)
    has_indices: bool = True
    agents: list[dict[str, Any]] = field(
        default_factory=lambda: [
            {"id": "000", "name": "test-manager", "ip": "127.0.0.1", "status": "active"},
            {"id": "001", "name": "test-host-1", "ip": "192.0.2.10", "status": "active"},
            {"id": "002", "name": "test-host-2", "ip": "192.0.2.11", "status": "disconnected"},
        ]
    )
    # Path prefix -> response sent instead of the normal one.
    replies: dict[str, Response] = field(default_factory=dict)
    requests: list[tuple[str, str]] = field(default_factory=list)
    searches: list[dict[str, Any]] = field(default_factory=list)
    port: int = 0

    def app(self) -> Starlette:
        return Starlette(routes=[Route("/{path:path}", self._handle, methods=["GET", "POST"])])

    async def _handle(self, request: Request) -> Response:
        path = request.url.path
        self.requests.append((request.method, path))
        for prefix, reply in self.replies.items():
            if path.startswith(prefix):
                return reply

        basic = "Basic " + base64.b64encode(f"{USERNAME}:{PASSWORD}".encode()).decode()
        authorization = request.headers.get("authorization")
        unauthorized = JSONResponse({"title": "Unauthorized"}, 401)
        if path == "/security/user/authenticate" and request.method == "POST":
            if authorization != basic:
                return unauthorized
            return JSONResponse({"data": {"token": TOKEN}, "error": 0})
        if path in ("/", "/agents"):
            if authorization != f"Bearer {TOKEN}":
                return unauthorized
            data = (
                {"title": "Wazuh API REST", "api_version": self.version}
                if path == "/"
                else self._list_agents(request)
            )
            return JSONResponse({"data": data, "error": 0})
        if path.endswith("/_search") and request.method == "POST":
            if authorization != basic:
                return Response("Unauthorized", 401)
            body = await request.json()
            self.searches.append(body)
            return JSONResponse(self._search(body))
        return JSONResponse({}, 404)

    def _list_agents(self, request: Request) -> dict[str, Any]:
        start = int(request.query_params.get("offset", 0))
        end = start + int(request.query_params["limit"])
        return {
            "affected_items": self.agents[start:end],
            "total_affected_items": len(self.agents),
        }

    def _search(self, body: dict[str, Any]) -> dict[str, Any]:
        reply: dict[str, Any] = {
            "timed_out": False,
            "_shards": {"total": 3 if self.has_indices else 0, "failed": 0},
        }
        found = [d for d in self.documents if _matches(d, body.get("query", {}))]
        if "aggs" in body and self.has_indices:
            filters = body["aggs"]["severity"]["filters"]["filters"]
            reply["aggregations"] = {"severity": {"buckets": {
                name: {"doc_count": sum(_matches(d, clause) for d in found)}
                for name, clause in filters.items()
            }}}  # fmt: skip
        found = [d for d in found if _matches(d, body.get("post_filter", {}))]
        for rule in reversed(body.get("sort", [])):
            [(name, options)] = rule.items()
            found.sort(key=lambda d: _value(d, name), reverse=options["order"] == "desc")
        start = body.get("from", 0)
        total = min(len(found), body.get("track_total_hits", 10_000))
        reply["hits"] = {
            "total": {"value": total, "relation": "eq" if total == len(found) else "gte"},
            "hits": found[start : start + body.get("size", 10)],
        }
        return reply


def _value(document: dict[str, Any], name: str) -> Any:
    value: Any = document["_source"]
    for part in name.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value


def _matches(document: dict[str, Any], query: dict[str, Any]) -> bool:
    """Evaluate the small part of the query language that the application uses."""
    if not query:
        return True
    [(kind, clause)] = query.items()
    if kind == "bool":
        if "should" in clause:
            return any(_matches(document, item) for item in clause["should"])
        return all(_matches(document, item) for item in clause["filter"])
    if kind == "ids":
        return document["_id"] in clause["values"]
    [(name, wanted)] = clause.items()
    value = _value(document, name)
    if kind == "term":
        return bool(value == wanted)
    if kind == "wildcard":
        pattern = wanted["value"].replace("[", "[[]").replace("\\*", "[*]").replace("\\?", "[?]")
        return fnmatch.fnmatchcase(str(value).lower(), pattern.lower())
    if kind == "range":
        if name == "timestamp":
            value = dt.datetime.fromisoformat(value)
            wanted = {k: dt.datetime.fromisoformat(v) for k, v in wanted.items()}
        checks = {
            "gte": lambda b: value >= b,
            "lte": lambda b: value <= b,
            "lt": lambda b: value < b,
        }
        return all(checks[op](bound) for op, bound in wanted.items())
    raise AssertionError(f"unsupported query: {kind}")


@contextmanager
def serve_app(app: Any, port: int = 0, **options: Any) -> Iterator[int]:
    """Run an ASGI app on the loopback address and return its port."""
    listener = socket.create_server(("127.0.0.1", port))
    config = uvicorn.Config(app, log_config=None, access_log=False, lifespan="off", **options)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    try:
        yield listener.getsockname()[1]
    finally:
        server.should_exit = True
        thread.join(5)
        listener.close()


@contextmanager
def serve(wazuh: FakeWazuh, pair: KeyPair, port: int = 0) -> Iterator[None]:
    with serve_app(
        wazuh.app(), port,
        ssl_certfile=str(pair.certificate), ssl_keyfile=str(pair.key),
        ssl_version=ssl.PROTOCOL_TLS_SERVER,
    ) as wazuh.port:  # fmt: skip
        yield


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.UTC)
    fake = FakeWazuh(
        documents=[make_alert(n, now - dt.timedelta(minutes=7 * n), n % 16) for n in range(400)]
    )
    with serve(fake, create_certificates(folder).wazuh, 55999):
        print(f"Fake Wazuh on 127.0.0.1:55999, certificate {folder / 'wazuh.com.crt'}")
        threading.Event().wait()
