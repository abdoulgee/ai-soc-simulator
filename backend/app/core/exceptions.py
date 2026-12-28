"""One error format for every API failure: ``{"error": {code, message, request_id, details}}``."""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

from app.schemas.errors import ErrorBody, ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)


class AppError(Exception):
    """An expected failure with a stable code and a message that is safe to show."""

    status_code = 400

    def __init__(self, code: str, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        if status_code is not None:
            self.status_code = status_code


def error_response(
    status_code: int,
    code: str,
    message: str,
    request_id: str | None,
    details: list[ErrorDetail] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(code=code, message=message, request_id=request_id, details=details or [])
    )
    return JSONResponse(body.model_dump(), status_code=status_code)


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


async def _http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)  # noqa: S101 - narrows the type for mypy
    code = HTTPStatus(exc.status_code).name.lower()
    response = error_response(exc.status_code, code, str(exc.detail), _request_id(request))
    response.headers.update(exc.headers or {})
    return response


async def _app_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)  # noqa: S101 - narrows the type for mypy
    return error_response(exc.status_code, exc.code, exc.message, _request_id(request))


async def _validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101 - narrows the type for mypy
    # Do not echo the rejected input: it may contain a credential.
    details = [
        ErrorDetail(field=".".join(str(part) for part in item["loc"]), message=item["msg"])
        for item in exc.errors()
    ]
    return error_response(
        422, "validation_error", "The request is not valid.", _request_id(request), details
    )


async def _database_error(request: Request, exc: Exception) -> JSONResponse:
    request_id = _request_id(request)
    logger.error("Database error", exc_info=exc, extra={"request_id": request_id})
    return error_response(
        503,
        "database_error",
        "The database could not be read or changed. Check that the disk is not full, then retry.",
        request_id,
    )


async def _unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    request_id = _request_id(request)
    logger.error("Unhandled error", exc_info=exc, extra={"request_id": request_id})
    return error_response(
        500, "internal_error", "An unexpected error occurred. See the backend log.", request_id
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(OperationalError, _database_error)
    app.add_exception_handler(Exception, _unexpected_error)
