"""Claude models through Anthropic's official SDK."""

import asyncio
import json
from collections.abc import Iterator
from contextlib import contextmanager

import anthropic
from anthropic import AsyncAnthropic, DefaultAsyncHttpxClient, omit

from app.ai.provider import (
    GENERATE_TIMEOUT_SECONDS,
    LIST_TIMEOUT_SECONDS,
    AiError,
    Generated,
    Generation,
    ProviderConfig,
    connection_error,
    http_error,
    refused,
    timeout_error,
    truncated,
    unusable,
)

BASE_URL = "https://api.anthropic.com"  # fixed, so that the environment cannot redirect the key
MAX_TOKENS = 16_000
# Safety checks of these models can decline harmless security training. The service then repeats
# the request on a model that Anthropic recommends for the case.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODELS = ("claude-opus-5", "claude-sonnet-5-", "claude-fable-5")


class AnthropicProvider:
    def __init__(
        self, config: ProviderConfig, http_client: DefaultAsyncHttpxClient | None = None
    ) -> None:
        self._model = config.model
        self._client = AsyncAnthropic(
            api_key=config.api_key,
            base_url=BASE_URL,
            timeout=GENERATE_TIMEOUT_SECONDS,
            max_retries=1,
            http_client=http_client or DefaultAsyncHttpxClient(follow_redirects=False),
        )

    async def aclose(self) -> None:
        await self._client.close()

    async def generate(self, request: Generation) -> Generated:
        has_fallback = self._model.startswith(FALLBACK_MODELS)
        with _translated_errors():
            async with asyncio.timeout(GENERATE_TIMEOUT_SECONDS):
                message = await self._client.beta.messages.create(
                    model=self._model,
                    max_tokens=MAX_TOKENS,
                    system=request.system,
                    messages=[{"role": "user", "content": request.prompt}],
                    output_config={"format": {"type": "json_schema", "schema": request.schema}},
                    betas=[FALLBACK_BETA] if has_fallback else omit,
                    fallbacks="default" if has_fallback else omit,
                )
        if message.stop_reason == "refusal":
            raise refused()
        if message.stop_reason == "max_tokens":
            raise truncated()
        texts = [block.text for block in message.content if block.type == "text"]
        if message.stop_reason != "end_turn" or not texts:
            raise unusable()
        try:
            data = json.loads(texts[-1])
        except (ValueError, RecursionError) as error:
            raise unusable() from error
        if not isinstance(data, dict):
            raise unusable()
        return Generated(data, message.model)

    async def models(self) -> list[str]:
        with _translated_errors():
            async with asyncio.timeout(LIST_TIMEOUT_SECONDS):
                return [model.id async for model in self._client.models.list()]


@contextmanager
def _translated_errors() -> Iterator[None]:
    try:
        yield
    except (anthropic.APITimeoutError, TimeoutError) as error:
        raise timeout_error() from error
    except anthropic.APIStatusError as error:
        raise http_error(error.status_code) from error
    except anthropic.APIConnectionError as error:
        raise connection_error() from error
    except anthropic.AnthropicError as error:
        raise AiError("invalid_response", "The AI provider sent an unexpected answer.") from error
