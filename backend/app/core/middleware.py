"""HTTP middleware.

Each request gets a correlation ID, which is bound to the logging context for
the duration of the request and echoed back on the response. The ID comes from
the `X-Correlation-ID` header when the client supplies one, so that a trace
spans the frontend, the API and the reverse proxy.

The `OriginCheckMiddleware` is the second layer of the CSRF defence. The
double-submit token proves the request came from a page that could read the
cookie; this proves it came from a page on **this** site. CORS does not do
that job — a browser will happily send a same-site request with an
`Origin` the server does not like, and simply refuse to let the *other*
side read the answer.
"""

import time
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.config import cors_settings, logging_settings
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

    #: The policy for API responses. The API returns JSON and serves uploaded
    #: files from `/media`. Nothing it serves should be executed as script or
    #: embedded as a frame.
    API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"

    #: The policy for the interactive documentation pages. `/docs` and `/redoc`
    #: are HTML documents, not API responses: Swagger UI and ReDoc are single
    #: pages that load their JavaScript and CSS from a CDN and run an inline
    #: bootstrap script. Under the API policy above, `default-src 'none'`
    #: blocks both, and the browser renders a blank page with no error — the
    #: strict policy is correct for the API and wrong for these two routes.
    #:
    #: `script-src` and `style-src` are widened only for these routes, and
    #: only to the CDN that serves the docs bundle. `connect-src 'self'` keeps
    #: the page talking to this API only, so the spec is fetched same-origin.
    DOCS_CSP = (
        "default-src 'none'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "img-src 'self' data: https://fastapi.tiangolo.com; "
        "font-src 'self' data: https://cdn.jsdelivr.net; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'"
    )

    #: The routes that serve an HTML page rather than API data.
    DOCS_PATHS = frozenset({"/docs", "/redoc", "/docs/oauth2-redirect"})

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        policy = self.DOCS_CSP if request.url.path in self.DOCS_PATHS else self.API_CSP
        response.headers.setdefault(
            "Content-Security-Policy",
            policy,
        )
        return response


class OriginCheckMiddleware(BaseHTTPMiddleware):
    """Refuse a state-changing request from an origin we do not serve.

    A browser sends `Origin` on every cross-origin request and on every
    same-origin **write** (`POST`, `PUT`, `PATCH`, `DELETE`). A request
    that carries an `Origin` outside the allowlist came from a page on
    another site, and the answer is no.

    A request with **no** `Origin` is let through: a native client, a
    server-to-server call, and `curl` all omit it, and refusing those
    would break the offline terminal's own sync. The CSRF token is what
    protects those callers — it is a header a cross-site page cannot set
    without a pre-flight, which the CORS allowlist refuses.

    The allowlist is the same one CORS uses, so there is one answer to
    "which sites are ours" rather than two.
    """

    #: The methods that change something. A `GET` cannot.
    STATE_CHANGING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if request.method in self.STATE_CHANGING_METHODS:
            origin = request.headers.get("origin")
            allowed = cors_settings.CORS_ORIGINS
            if origin and allowed and origin not in allowed:
                get_logger("bunotiq.security").warning(
                    "request.origin_refused",
                    origin=origin,
                    path=request.url.path,
                )
                return Response(
                    content=(
                        '{"error":{"code":"auth.origin_refused",'
                        '"message":"The request came from a site this pharmacy '
                        'does not serve."}}'
                    ),
                    status_code=403,
                    media_type="application/json",
                )

        return await call_next(request)
