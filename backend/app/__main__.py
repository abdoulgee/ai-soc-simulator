"""Command-line entry point: run the application as a single local process."""

import sys

import uvicorn
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


def main() -> None:
    try:
        settings = Settings()
    except ValidationError as error:
        # Report the setting and the reason only, never the rejected value.
        for item in error.errors(include_input=False):
            name = ".".join(str(part) for part in item["loc"])
            print(f"Invalid setting SOCSIM_{name.upper()}: {item['msg']}", file=sys.stderr)
        raise SystemExit(2) from None

    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        log_config=None,
        access_log=False,
        server_header=False,
    )


if __name__ == "__main__":
    main()
