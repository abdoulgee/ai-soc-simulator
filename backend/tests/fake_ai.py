"""A stand-in for a server with the Chat Completions API. It answers what the test prepares."""

import asyncio
import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from tests.fake_wazuh import serve_app

KEY = "test-key-123"
MODEL = "test-model"


def plan(delay: float = 8, names: list[str] | None = None) -> dict[str, Any]:
    names = names or [f"training-user{n}" for n in range(9)]
    return {
        "steps": [
            {
                "action_id": "linux.ssh_invalid_user_login",
                "parameters": {"username": name},
                "delay_seconds": delay,
            }
            for name in names
        ],
        "summary": "Varied names.",
    }


class FakeAi:
    def __init__(self) -> None:
        self.port = 0
        self.answers: list[Any] = []  # used in order; the last one repeats
        self.override: Response | None = None
        self.finish_reason = "stop"
        self.release = threading.Event()  # generated answers wait for this
        self.release.set()
        self.require_key = True
        self.requests: list[dict[str, Any]] = []
        self.authorization: list[str | None] = []

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/v1"

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            response = await self._respond(Request(scope, receive))
            await response(scope, receive, send)

    async def _respond(self, request: Request) -> Response:
        self.authorization.append(request.headers.get("authorization"))
        if self.require_key and self.authorization[-1] != f"Bearer {KEY}":
            return JSONResponse({"error": {"message": f"bad key {KEY}"}}, 401)
        if self.override is not None:
            return self.override
        if request.url.path == "/v1/models":
            return JSONResponse({"data": [{"id": MODEL}, {"id": "other"}]})
        self.requests.append(json.loads(await request.body()))
        await asyncio.to_thread(self.release.wait)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        content = answer if isinstance(answer, str) else json.dumps(answer)
        choice = {"message": {"content": content}, "finish_reason": self.finish_reason}
        return JSONResponse({"model": MODEL, "choices": [choice]})


@contextmanager
def fake_ai() -> Iterator[FakeAi]:
    server = FakeAi()
    with serve_app(server) as port:
        server.port = port
        yield server
        server.release.set()
