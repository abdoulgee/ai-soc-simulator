"""Command-line entry point: run the application as a single local process."""

import argparse
import asyncio
import signal
import socket
import sys
import webbrowser
from collections.abc import Sequence

import httpx
import uvicorn
from pydantic import ValidationError

from app import APP_NAME, __version__
from app.api.router import API_PREFIX
from app.core.config import Settings
from app.main import create_app


class _Server(uvicorn.Server):
    def __init__(self, config: uvicorn.Config, url: str, open_browser: bool) -> None:
        super().__init__(config)
        self._url = url
        self._open_browser = open_browser

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        await super().startup(sockets)
        if not self.started:
            return
        print(f"{APP_NAME} is running at {self._url} (press Ctrl+C to stop)", file=sys.stderr)
        if self._open_browser:
            await asyncio.to_thread(webbrowser.open, self._url)


def _already_running(url: str) -> bool:
    """Whether this application, and not some other program, already answers at ``url``."""
    try:
        response = httpx.get(f"{url}{API_PREFIX}/openapi.json", timeout=2, trust_env=False)
        return bool(response.json()["info"]["title"] == APP_NAME)
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return False


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="ai-soc-simulator", description=f"Run {APP_NAME}.")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    parser.add_argument("--open", action="store_true", help="open the application in the browser")
    options = parser.parse_args(arguments)

    try:
        settings = Settings()
    except ValidationError as error:
        # Report the setting and the reason only, never the rejected value.
        for item in error.errors(include_input=False):
            name = ".".join(str(part) for part in item["loc"])
            print(f"Invalid setting SOCSIM_{name.upper()}: {item['msg']}", file=sys.stderr)
        raise SystemExit(2) from None

    url = f"http://{settings.host}:{settings.port}"
    if _already_running(url):
        print(f"{APP_NAME} is already running at {url}", file=sys.stderr)
        if not options.open:
            raise SystemExit(1)
        webbrowser.open(url)
        return

    # Closing the terminal window must stop and clean up an exercise, exactly like Ctrl+C.
    signal.signal(signal.SIGHUP, lambda *_: signal.raise_signal(signal.SIGTERM))

    server = _Server(
        uvicorn.Config(
            create_app(settings),
            host=settings.host,
            port=settings.port,
            log_config=None,
            access_log=False,
            server_header=False,
        ),
        url,
        options.open,
    )
    try:
        server.run()
    except KeyboardInterrupt:
        return
    if not server.started:
        raise SystemExit(3)


if __name__ == "__main__":
    main()
