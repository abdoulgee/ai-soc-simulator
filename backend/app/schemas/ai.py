import ipaddress
from datetime import datetime
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator

from app.ai.coach import CoachingContent
from app.ai.provider import ProviderKind
from app.schemas.wazuh import ConnectionCheck


def is_loopback(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host == "localhost"


class AiProviderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: ProviderKind
    base_url: str | None = Field(default=None, max_length=300)
    model: str = Field(min_length=1, max_length=200, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]*$")
    # Leave out to keep the saved key.
    api_key: SecretStr | None = Field(default=None, min_length=1, max_length=1024)

    @field_validator("base_url")
    @classmethod
    def _valid_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().rstrip("/")
        try:
            parts = urlsplit(value)
            _ = parts.port
        except ValueError:
            raise ValueError("this is not a valid address") from None
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ValueError("enter an address such as http://127.0.0.1:11434/v1")
        if parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError("the address must not contain a login, ? or #")
        if parts.scheme == "http" and not is_loopback(value):
            raise ValueError("an address on another computer must use https://")
        return value

    @field_validator("api_key")
    @classmethod
    def _valid_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            text = value.get_secret_value()
            if not text.isascii() or not text.isprintable() or " " in text:
                raise ValueError("this does not look like an API key")
        return value

    @model_validator(mode="after")
    def _address_fits_kind(self) -> Self:
        if self.kind == "anthropic":
            self.base_url = None
        elif self.base_url is None:
            raise ValueError("enter the address of the server")
        return self


class AiProviderOutput(BaseModel):
    """Never includes the API key."""

    kind: ProviderKind
    base_url: str | None
    model: str
    has_api_key: bool
    enabled: bool
    is_local: bool  # requests stay on this computer
    check: ConnectionCheck


class AiSettings(BaseModel):
    provider: AiProviderOutput | None
    secret_storage: Literal["keyring", "file"]


class EnabledInput(BaseModel):
    enabled: bool


class AiModels(BaseModel):
    models: list[str]


class Coaching(CoachingContent):
    """AI-written text. It is separate from the evaluation and has no influence on it."""

    origin: Literal["ai"] = "ai"
    model: str
    created_at: datetime
