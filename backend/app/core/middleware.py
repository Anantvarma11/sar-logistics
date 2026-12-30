"""What happens around every request: ID, origin check, safe failures, headers and one log line."""

import time
import traceback
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

from app.core.errors import error_response
from app.core.logging import current_request_id, log_event
from app.core.settings import get_settings

READ_ONLY_METHODS = {"GET", "HEAD", "OPTIONS"}


def has_foreign_origin(request: Request) -> bool:
    """True when another website is trying to change data using this visitor's cookie."""
    origin = request.headers.get("origin")
    return (
        request.method not in READ_ONLY_METHODS
        and origin is not None
        and origin != get_settings().app_origin
    )


def register_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def handle_request(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request.state.request_id = request_id = str(uuid.uuid4())
        current_request_id.set(request_id)
        started = time.perf_counter()
        if has_foreign_origin(request):
            response: Response = error_response(
                request, 403, "foreign_origin", "This request came from another site."
            )
        else:
            try:
                response = await call_next(request)
            except Exception as exc:
                # Log where it failed, not the exception text: database errors include row values.
                frame = traceback.extract_tb(exc.__traceback__)[-1]
                log_event(
                    "unhandled_error",
                    request_id=request_id,
                    error_type=type(exc).__name__,
                    location=f"{frame.filename}:{frame.lineno}",
                )
                response = error_response(
                    request, 500, "internal_error", "Something went wrong. Please try again."
                )
        response.headers["X-Request-ID"] = request_id
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        # The query string is left out because filters contain names.
        log_event(
            "request",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=round((time.perf_counter() - started) * 1000),
        )
        return response
