"""What every AI provider offers to the rest of the application."""

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from app.core.exceptions import AppError

ProviderKind = Literal["anthropic", "openai_compatible"]

# A complete answer, including retries. Local models can be slow.
GENERATE_TIMEOUT_SECONDS = 120.0
LIST_TIMEOUT_SECONDS = 15.0


class AiError(AppError):
    """A failed call to an AI provider, or an answer that cannot be used."""

    status_code = 502


@dataclass(frozen=True)
class ProviderConfig:
    kind: ProviderKind
    model: str
    base_url: str | None = None  # only for "openai_compatible"
    api_key: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Generation:
    """A request for one JSON object. The schema uses only what all providers support."""

    system: str
    prompt: str
    schema_name: str
    schema: dict[str, Any]


@dataclass(frozen=True)
class Generated:
    data: dict[str, Any]  # follows the schema at best; always validate it
    model: str  # the model that answered


class AiProvider(Protocol):
    async def generate(self, request: Generation) -> Generated: ...

    async def models(self) -> list[str]:
        """Usable model names. Does not generate text, so it costs nothing."""
        ...

    async def aclose(self) -> None: ...


def http_error(status: int) -> AiError:
    if status == 401:
        return AiError("authentication_failed", "The AI provider rejected the API key.")
    if status == 402:
        return AiError("payment_required", "The AI provider account has no credit left.")
    if status == 403:
        return AiError("permission_denied", "This API key may not use the model or the service.")
    if status == 404:
        return AiError("model_not_found", "The AI provider does not know this model or address.")
    if status == 429:
        return AiError(
            "rate_limited", "The AI provider limits requests or the credit is used up. Try later."
        )
    if status in (400, 413, 422):
        return AiError(
            "request_rejected",
            f"The AI provider did not accept the request (HTTP {status}). "
            "The model may not support structured answers. Try another model.",
        )
    return AiError("server_error", f"The AI provider reported an error (HTTP {status}).")


def timeout_error() -> AiError:
    return AiError("timeout", "The AI provider did not answer in time.")


def connection_error() -> AiError:
    return AiError(
        "connection_failed", "The AI provider cannot be reached. Check the address and network."
    )


def refused() -> AiError:
    return AiError("refused", "The AI model declined this request. Try again or use another model.")


def truncated() -> AiError:
    return AiError("invalid_response", "The AI model's answer was cut off.")


def unusable() -> AiError:
    return AiError("invalid_response", "The AI model's answer could not be used.")


def object_schema(properties: dict[str, Any]) -> dict[str, Any]:
    """Structured output needs every property to be required and no others to be allowed."""
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }
