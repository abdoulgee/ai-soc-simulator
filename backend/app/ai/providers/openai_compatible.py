"""Servers with the Chat Completions API, such as Ollama, LM Studio, llama.cpp and OpenAI."""

import asyncio
import json
from typing import Any, Literal

import httpx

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

MAX_RESPONSE_BYTES = 2 * 1024 * 1024


class OpenAiCompatibleProvider:
    def __init__(self, config: ProviderConfig) -> None:
        self._model = config.model
        headers = {"Authorization": f"Bearer {config.api_key}"} if config.api_key else {}
        self._client = httpx.AsyncClient(
            base_url=config.base_url or "",
            headers=headers,
            timeout=httpx.Timeout(GENERATE_TIMEOUT_SECONDS, connect=5.0),
            # Never send the key or the prompt to a proxy or to a redirect target.
            trust_env=False,
            follow_redirects=False,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def generate(self, request: Generation) -> Generated:
        # Some servers ignore the schema, so the prompt contains it as well.
        prompt = (
            f"{request.prompt}\n\nAnswer with one JSON object that follows this JSON schema:\n"
            f"{json.dumps(request.schema)}"
        )
        reply = await self._request(
            "POST",
            "chat/completions",
            GENERATE_TIMEOUT_SECONDS,
            {
                "model": self._model,
                "messages": [
                    {"role": "system", "content": request.system},
                    {"role": "user", "content": prompt},
                ],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": request.schema_name,
                        "strict": True,
                        "schema": request.schema,
                    },
                },
            },
        )
        try:
            choice = reply["choices"][0]
            message, reason = choice["message"], choice.get("finish_reason")
            if message.get("refusal") or reason == "content_filter":
                raise refused()
            if reason == "length":
                raise truncated()
            data = json.loads(message["content"])
        except (
            KeyError, IndexError, TypeError, AttributeError, ValueError, RecursionError,
        ) as error:  # fmt: skip
            raise unusable() from error
        if not isinstance(data, dict):
            raise unusable()
        model = reply.get("model")
        return Generated(data, model if isinstance(model, str) and model else self._model)

    async def models(self) -> list[str]:
        reply = await self._request("GET", "models", LIST_TIMEOUT_SECONDS)
        items = reply.get("data")
        if not isinstance(items, list):
            raise AiError(
                "invalid_response",
                "The server answered, but not like this API. The address usually ends in /v1.",
            )
        return [
            item["id"]
            for item in items
            if isinstance(item, dict) and isinstance(item.get("id"), str)
        ]

    async def _request(
        self,
        method: Literal["GET", "POST"],
        path: str,
        seconds: float,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        content = bytearray()
        try:
            async with (
                asyncio.timeout(seconds),
                self._client.stream(method, path, json=body) as response,
            ):
                status = response.status_code
                async for chunk in response.aiter_bytes():
                    content += chunk
                    if len(content) > MAX_RESPONSE_BYTES:
                        raise unusable()
        except (httpx.TimeoutException, TimeoutError) as error:
            raise timeout_error() from error
        except httpx.HTTPError as error:
            raise connection_error() from error
        if status != 200:
            raise http_error(status)
        try:
            data = json.loads(content)
        except (ValueError, RecursionError) as error:
            raise unusable() from error
        if not isinstance(data, dict):
            raise unusable()
        return data
