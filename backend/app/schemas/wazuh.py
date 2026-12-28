import hashlib
import ipaddress
import re
import ssl
from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator

from app.integrations.wazuh.transport import TlsMode, build_ssl_context

ConnectionKind = Literal["manager", "indexer"]
CheckState = Literal["not_configured", "not_checked", "check_passed", "check_failed"]

_HOSTNAME = re.compile(r"(?!-)[A-Za-z0-9_-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9_-]{1,63}(?<!-))*\.?")


class ConnectionInput(BaseModel):
    host: str = Field(max_length=253)
    port: int = Field(ge=1, le=65535)
    username: str = Field(min_length=1, max_length=128)
    # Leave out to keep the saved password.
    password: SecretStr | None = Field(default=None, min_length=1, max_length=1024)
    tls_mode: TlsMode = "system"
    # Leave out to keep the saved certificate.
    certificate_pem: str | None = Field(default=None, max_length=200_000)

    @field_validator("host")
    @classmethod
    def _valid_host(cls, value: str) -> str:
        value = value.strip()
        try:
            return str(ipaddress.ip_address(value.strip("[]")))
        except ValueError:
            if _HOSTNAME.fullmatch(value) is None:
                raise ValueError(
                    "enter only a host name or IP address, without https:// or a port"
                ) from None
        return value.lower()

    @field_validator("username")
    @classmethod
    def _valid_username(cls, value: str) -> str:
        if ":" in value or not value.isprintable():
            raise ValueError("must not contain a colon or control characters")
        return value

    @field_validator("certificate_pem")
    @classmethod
    def _valid_certificate(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "PRIVATE KEY" in value:
            raise ValueError("this file contains a private key; provide only the certificate")
        blocks = re.findall(
            r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", value, flags=re.DOTALL
        )
        pem = "\n".join(blocks) + "\n"
        try:
            if not blocks:
                raise ValueError
            build_ssl_context("custom_ca", pem)
        except (ValueError, ssl.SSLError):
            raise ValueError("this is not a PEM certificate") from None
        return pem

    @model_validator(mode="after")
    def _drop_unused_certificate(self) -> Self:
        if self.tls_mode not in ("custom_ca", "pinned"):
            self.certificate_pem = None
        return self


def certificate_fingerprint(pem: str) -> str:
    first = pem[: pem.index("-----END CERTIFICATE-----") + len("-----END CERTIFICATE-----")]
    digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(first)).hexdigest().upper()
    return ":".join(digest[i : i + 2] for i in range(0, len(digest), 2))


class ConnectionCheck(BaseModel):
    state: CheckState
    checked_at: datetime | None = None
    last_success_at: datetime | None = None
    error_code: str | None = None
    message: str | None = None
    version: str | None = None


class ConnectionOutput(BaseModel):
    """Never includes the password."""

    kind: ConnectionKind
    host: str
    port: int
    username: str
    has_password: bool
    tls_mode: TlsMode
    certificate_fingerprint: str | None
    check: ConnectionCheck


class ConnectionsOutput(BaseModel):
    manager: ConnectionOutput | None
    indexer: ConnectionOutput | None
    secret_storage: Literal["keyring", "file"]


class Agent(BaseModel):
    id: str
    name: str
    ip: str | None
    status: str  # Wazuh's own value, such as "active" or "disconnected"
    has_local_name: bool  # a hint only: the name equals this computer's host name


class LocalEndpoint(BaseModel):
    id: str
    name: str


class EndpointInput(BaseModel):
    agent_id: str = Field(pattern=r"^\d{3,10}$")


class EndpointOutput(BaseModel):
    chosen: LocalEndpoint | None
