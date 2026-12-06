"""HTTP middleware.

Each request gets a correlation ID, which is bound to the logging context for
the duration of the request and echoed back on the response. The ID comes from
the `X-Correlation-ID` header when the client supplies one, so that a trace
spans the frontend, the API and the reverse proxy.
"""

import time
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.config import logging_settings
from app.core.logging import (
    get_logger,
    new_correlation_id,
    reset_correlation_id,
    set_correlation_id,
)


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Bind a correlation ID to every request and echo it back.

    The response carries the ID in the `X-Correlation-ID` header whether the
    client supplied one or not, so a caller always has something to quote in
    a bug report.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        header_name = logging_settings.CORRELATION_ID_HEADER
        correlation_id = request.headers.get(header_name) or new_correlation_id()

        token = set_correlation_id(correlation_id)
        log = get_logger("bunotiq.request").bind(
            correlation_id=correlation_id,
            method=request.method,
            path=request.url.path,
        )
        try:
            started = time.perf_counter()
            response = await call_next(request)
        except Exception:
            elapsed_ms = (time.perf_counter() - started) * 1000
            log.exception(
                "request.failed",
                elapsed_ms=round(elapsed_ms, 2),
            )
            raise
        finally:
            reset_correlation_id(token)

        elapsed_ms = (time.perf_counter() - started) * 1000
        log.info(
            "request.completed",
            status_code=response.status_code,
            elapsed_ms=round(elapsed_ms, 2),
        )
        response.headers[header_name] = correlation_id
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach conservative security headers to every response.

    The API serves JSON, so the strictest content-type policy is safe here.
    The frontend's own CSP lives in `frontend/next.config.ts` and is not
    affected by these headers (spec §10 — do not weaken it).
    """

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        # The API returns JSON and serves uploaded files from `/media`. Nothing
        # it serves should be executed as script or embedded as a frame.
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        return response
