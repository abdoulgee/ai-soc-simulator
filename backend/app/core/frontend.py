"""Serve the built frontend from the backend, so the application is one process."""

from pathlib import PurePosixPath

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope


class FrontendFiles(StaticFiles):
    """Static files that return index.html for client-side routes such as /settings."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            is_page = not PurePosixPath(path).suffix and PurePosixPath(path).parts[:1] != ("api",)
            if error.status_code == 404 and is_page:
                return await super().get_response("index.html", scope)
            raise
