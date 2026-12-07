"""The application factory.

`create_app()` builds the FastAPI application: CORS from an explicit
allowlist, the correlation-ID and security-header middleware, and the
exception handlers that produce the API error shape.

**There is no static file mount.** The prescription attachments live on the
filesystem, but they are served only through
`GET /api/v1/attachments/{id}/content`, which checks `prescriptions.view`
and writes an audit row on every access (F-53, DEC-9). A static mount would
serve every file with no authorisation check and no access log.

The interactive API docs are off in production. `/docs`, `/redoc` and
`/openapi.json` enumerate every endpoint, parameter and error code — useful
while developing, unnecessary on a pharmacy's machine (spec §10).
"""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import master_router
from app.config import app_settings, cors_settings
from app.core.errors import ApiError, ErrorBody, ErrorDetail, ErrorResponse
from app.core.logging import configure_logging, get_logger
from app.core.middleware import (
    CorrelationIdMiddleware,
    OriginCheckMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.version import APP_VERSION, SchemaStatus

log = get_logger("bunotiq.app")


def _docs_enabled() -> bool:
    """Whether the interactive docs are served.

    Off in production unless explicitly re-enabled for a deliberate debug
    session. The check reads the environment directly so that it works before
    the settings object is built.
    """
    env = os.getenv("APP_ENV", "development").lower()
    if env != "production":
        return True
    return os.getenv("ENABLE_API_DOCS", "").lower() in {"1", "true", "yes"}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Configure logging on startup and check the schema matches the code.

    **The schema is checked here, and a mismatch is fatal.** A build
    whose code expects a column the database does not have will fail
    every request that touches it — at the moment the owner believes
    they are upgrading, and on the shop's live till. Failing at startup
    turns that into a clear message at the point where the operator can
    still do something about it.

    The application **refuses to serve** on a mismatch. It does not
    crash: the process stays up so that `/health` answers and the
    container's logs carry the reason, and `/readiness` reports the
    mismatch as an unavailable dependency. A container that crash-loops
    tells the operator nothing; a container that is up and refusing to
    serve tells them exactly what is wrong.

    A database with **no** schema at all is not a fatal error — it is a
    database the migrations have never been run against, and the
    operator may be about to run them. The check warns.
    """
    configure_logging()
    log.info(
        "app.started",
        environment=app_settings.APP_ENV,
        version=APP_VERSION,
        docs_enabled=_docs_enabled(),
    )

    status = await _check_schema()
    _schema_state["status"] = status

    if status is not None and not status.matches:
        log.error(
            "app.schema_mismatch",
            actual=status.actual or "(none)",
            expected=status.expected,
            ahead=status.ahead,
            detail=status.describe(),
        )

    yield
    log.info("app.stopped")


#: What the startup schema check found.
#:
#: The readiness probe reads this to decide whether the application is
#: serving. It is a module-level dict rather than a global because
#: `app.state` is not reachable from the router, and a router that
#: could not see it would have to reach through the request object.
_schema_state: dict[str, object] = {"status": None}


def schema_status() -> SchemaStatus | None:
    """The `SchemaStatus` the startup check found, or `None`."""
    return _schema_state.get("status")  # type: ignore[return-value]


async def _check_schema() -> SchemaStatus | None:
    """Compare the live schema with the one this build expects.

    Returns `None` when the database could not be reached or the
    comparison could not be made. A database that is merely *down* is
    the readiness probe's business, not the startup's — refusing to
    serve because the database is restarting would turn a brief outage
    into a crash loop.
    """
    from app.core.version import compare_schema
    from app.database.session import AsyncSessionLocal
    from app.services import schema_service

    try:
        async with AsyncSessionLocal() as session:
            actual = await schema_service.live_revision(session)
    except Exception as exc:
        log.warning("app.schema_unchecked", error=str(exc))
        return None

    status = compare_schema(actual)

    if status.matches:
        log.info("app.schema_ok", revision=status.actual)
    elif not actual:
        # Not fatal. The migrations may be about to be run.
        log.warning(
            "app.schema_absent",
            expected=status.expected,
            detail=status.describe(),
        )
    else:
        log.error("app.schema_mismatch", detail=status.describe())

    return status


def create_app() -> FastAPI:
    """Build the FastAPI application."""
    application = FastAPI(
        title="BunotiQ Pharmacy POS API",
        version="0.1.0",
        docs_url="/docs" if _docs_enabled() else None,
        redoc_url="/redoc" if _docs_enabled() else None,
        openapi_url="/openapi.json" if _docs_enabled() else None,
        lifespan=lifespan,
    )

    # CORS is an explicit allowlist. Never `*`, never reflecting an arbitrary
    # Origin with credentials enabled (spec §10, security-review §6).
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cors_settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=cors_settings.CORS_ALLOW_METHODS,
        allow_headers=cors_settings.CORS_ALLOW_HEADERS,
        expose_headers=["X-Correlation-ID"],
        max_age=600,
    )
    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(OriginCheckMiddleware)
    application.add_middleware(CorrelationIdMiddleware)

    _register_error_handlers(application)

    # The attachment directory is created but **never mounted**. The bytes
    # are reachable only through the authorising endpoint below.
    os.makedirs(app_settings.ATTACHMENT_ROOT, exist_ok=True)

    application.include_router(master_router)

    @application.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        """A pointer to the API, not a health check.

        `/api/v1/health` is the health check; `/api/v1/readiness` is the
        readiness probe.
        """
        return {"service": "bunotiq-pos-api", "api": "/api/v1"}

    return application


def _register_error_handlers(application: FastAPI) -> None:
    """Turn every error into the one API error shape (api-contracts §1.3)."""

    @application.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        """An error raised deliberately by a service."""
        log.info(
            "api.error",
            code=exc.code,
            status_code=exc.status_code,
            path=request.url.path,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_response().model_dump(),
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """A request body that failed schema validation.

        The Pydantic errors are converted to `details` entries so that the
        frontend can point at the offending field. The API never echoes the
        submitted value back.
        """
        details = [
            ErrorDetail(
                code="validation.failed",
                params={
                    "field": ".".join(str(part) for part in error.get("loc", ())),
                    "type": error.get("type", "value_error"),
                },
            )
            for error in exc.errors()
        ]
        body = ErrorResponse(
            error=ErrorBody(
                code="validation.failed",
                message="The request failed validation.",
                details=details,
            )
        )
        log.info(
            "api.validation_failed",
            path=request.url.path,
            field_count=len(details),
        )
        return JSONResponse(status_code=422, content=body.model_dump())

    @application.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        """A framework-raised HTTP error, in the same shape as everything else."""
        code = "not_found" if exc.status_code == 404 else "internal.error"
        if exc.status_code == 404:
            message = "The requested resource was not found."
        elif exc.status_code == 405:
            code = "not_found"
            message = "The requested resource was not found."
        else:
            message = str(exc.detail) if exc.detail else "The request failed."

        body = ErrorResponse(error=ErrorBody(code=code, message=message))
        return JSONResponse(status_code=exc.status_code, content=body.model_dump())

    @application.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        """An unexpected fault.

        The body carries the code and nothing else. The traceback goes to the
        log, never to the caller (api-contracts §1.3).
        """
        log.exception("api.unhandled_error", path=request.url.path)
        body = ErrorResponse(
            error=ErrorBody(
                code="internal.error",
                message="An unexpected server error occurred.",
            )
        )
        return JSONResponse(status_code=500, content=body.model_dump())


app = create_app()
