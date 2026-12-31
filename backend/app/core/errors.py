"""Every error leaves the API in the same shape, without internal details."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError
from starlette.exceptions import HTTPException

UNIQUE_VIOLATION = "23505"  # Postgres's own code for a value that must be unique


class AppError(Exception):
    """An expected problem with a message that is safe to show to the user."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.details = details or {}
        self.headers = headers


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
            "request_id": getattr(request.state, "request_id", None),
        }
    }
    return JSONResponse(body, status_code=status, headers=headers)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def on_app_error(request: Request, exc: AppError) -> JSONResponse:
        return error_response(request, exc.status, exc.code, exc.message, exc.details, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def on_invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Pydantic's own errors repeat the submitted value, which could be a password.
        # Only the field's location and the reason are returned.
        fields = [
            {"field": ".".join(str(part) for part in e["loc"][1:]), "reason": e["msg"]}
            for e in exc.errors()
        ]
        return error_response(
            request,
            422,
            "invalid_request",
            "Some values are missing or not valid.",
            {"fields": fields},
        )

    @app.exception_handler(DataError)
    async def on_unsavable_value(request: Request, exc: DataError) -> JSONResponse:
        # For example a NUL character, which Postgres can't store. The value isn't repeated.
        return error_response(request, 422, "invalid_request", "A value here can't be used.")

    @app.exception_handler(IntegrityError)
    async def on_equal_saves(request: Request, exc: IntegrityError) -> JSONResponse:
        # Services check for a duplicate first. Two saves at the same moment both pass that check,
        # and a unique index stops the second. Any other broken rule is a fault, so it stays a 500.
        if getattr(exc.orig, "sqlstate", None) != UNIQUE_VIOLATION:
            raise exc
        message = "Someone saved the same thing at this moment. Look at the latest and try again."
        return error_response(request, 409, "saved_at_the_same_time", message)

    @app.exception_handler(HTTPException)
    async def on_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        messages = {404: ("not_found", "Not found."), 405: ("not_allowed", "Method not allowed.")}
        code, message = messages.get(exc.status_code, ("request_failed", "The request failed."))
        return error_response(request, exc.status_code, code, message, headers=exc.headers)
