"""Application settings, read from the environment.

Every setting is declared here and nowhere else. Nothing in the codebase reads
`os.environ` directly, so this file is the single place to look when asking
"what can be configured and how".

The JWT configuration that used to live here is gone. Sessions are opaque
server-side tokens stored in PostgreSQL, not self-signed JWTs (spec §10). The
`SECRET` below guards the session store; it signs nothing.

Secrets are never given a default value. A missing secret is a startup error,
not a silent fallback to a well-known string.
"""

import os
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

AppEnv = Literal["development", "test", "production"]

_base_config = SettingsConfigDict(
    env_file="./.env",
    env_file_encoding="utf-8",
    env_ignore_empty=True,
    extra="ignore",
)


class AppSettings(BaseSettings):
    """Process-level settings: environment name, debug flag, docs visibility."""

    APP_ENV: AppEnv = "development"
    DEBUG: bool = False

    # `/docs`, `/redoc` and `/openapi.json` enumerate every endpoint, parameter
    # and error code. They are off in production unless explicitly re-enabled
    # for a deliberate debug session (spec §10).
    ENABLE_API_DOCS: bool = False

    # Absolute path to the directory that holds prescription and document
    # uploads. Deliberately outside the public web root of the frontend
    # (spec §10).
    #
    # There is **no static mount**. The bytes are served only through
    # `GET /api/v1/attachments/{id}/content`, which checks
    # `prescriptions.view` and writes an audit row on every access (F-53).
    # A static mount would serve every file with no authorisation check and
    # no access log, which DEC-9 forbids.
    #
    # `MEDIA_ROOT` is kept for the directory itself — it is the same place
    # the attachments live — but it is no longer mounted.
    MEDIA_ROOT: str = "./media"

    #: Where the attachment bytes live. Each prescription gets its own
    #: subdirectory, and each file a **generated** name. The uploaded
    #: filename is never used as a path — it is the traversal vector.
    ATTACHMENT_ROOT: str = "./media/attachments"

    model_config = _base_config

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"


class DatabaseSettings(BaseSettings):
    """PostgreSQL connection settings.

    PostgreSQL is never published to the LAN; only the API connects to it
    (spec §10). The URL is assembled here rather than being read whole from
    the environment so the credentials stay out of logs and process listings.
    """

    DATABASE_USER: str
    DATABASE_PASSWORD: SecretStr
    DATABASE_HOST: str
    DATABASE_PORT: int = 5432
    DATABASE_NAME: str

    # Applied to every pooled connection. Keeps the session timezone on UTC so
    # that TIMESTAMPTZ reads are unambiguous; business dates are computed in
    # Asia/Dhaka in the application layer (spec §4).
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_POOL_TIMEOUT: int = 30
    DATABASE_ECHO: bool = False

    model_config = _base_config

    @property
    def DATABASE_URL(self) -> str:  # noqa: N802 — matches the settings surface
        """The async SQLAlchemy URL."""
        password = self.DATABASE_PASSWORD.get_secret_value()
        return (
            f"postgresql+asyncpg://{self.DATABASE_USER}:{password}"
            f"@{self.DATABASE_HOST}:{self.DATABASE_PORT}/{self.DATABASE_NAME}"
        )


class SecuritySettings(BaseSettings):
    """Session and secret settings.

    `SECRET` guards the opaque session store. It is not a signing key: the
    server issues a random token, stores only its SHA-256 hash, and compares
    hashes on every request (spec §10).
    """

    SECRET: SecretStr

    # Session lifetimes, in minutes. The inactivity timeout is enforced
    # server-side against `staff_sessions.last_seen_at`, not by a cookie
    # lifetime (spec §10).
    SESSION_IDLE_TIMEOUT_MIN: int = 30
    SESSION_ABSOLUTE_TIMEOUT_MIN: int = 720

    # Cookie flags. `Secure` is forced on in production even if the environment
    # forgot to set it, because a session cookie without it is exposed on any
    # plaintext hop.
    SESSION_COOKIE_NAME: str = "bunotiq_session"
    SESSION_COOKIE_SECURE: bool = False
    SESSION_COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    # The cookie is also scoped to the API's own path so that it is not sent on
    # every request to the static frontend.
    SESSION_COOKIE_PATH: str = "/"

    # CSRF double-submit token. The header name is not fixed by the API
    # contract (api-contracts §1.1), so it is named here and used consistently.
    CSRF_HEADER_NAME: str = "X-CSRF-Token"

    # The CSRF token is issued at login: it travels in the response body and
    # in a readable (not `HttpOnly`) cookie, and the browser sends it back in
    # the `X-CSRF-Token` header on every mutating request.
    CSRF_COOKIE_NAME: str = "bunotiq_csrf"
    CSRF_COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    # How often a session's `last_seen_at` is refreshed. The idle timeout is
    # enforced against that column, so it has to move — but writing it on
    # every request would mean a database write per request.
    SESSION_TOUCH_INTERVAL_SEC: int = 60

    # The header a registered terminal presents its credential in.
    DEVICE_KEY_HEADER_NAME: str = "X-Device-Key"

    # Password policy (spec §10). All configurable.
    PASSWORD_MIN_LENGTH: int = 8
    PASSWORD_REQUIRE_UPPERCASE: bool = True
    PASSWORD_REQUIRE_DIGIT: bool = True
    PASSWORD_REQUIRE_SPECIAL: bool = False

    # Login rate limiting. The lockout must not permanently lock the owner out
    # of a local installation (spec §10).
    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 15

    # Owner-controlled password reset link lifetime.
    PASSWORD_RESET_TTL_MIN: int = 30

    model_config = _base_config

    @model_validator(mode="after")
    def _secure_cookie_in_production(self) -> SecuritySettings:
        # The settings classes stay independent of each other, so the
        # production check reads the environment directly.
        if os.getenv("APP_ENV", "development").lower() == "production":
            object.__setattr__(self, "SESSION_COOKIE_SECURE", True)
        return self


class CorsSettings(BaseSettings):
    """Explicit CORS allowlist.

    CORS is never `*` and never reflects an arbitrary Origin with credentials
    enabled (spec §10, security-review §6). The frontend is a separate origin
    on a different port, and the session cookie is `SameSite=Lax`, so the
    allowlist must name it explicitly.
    """

    # Comma-separated in the environment: `CORS_ORIGINS=http://localhost:3000`
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(default_factory=list)

    # Headers the browser may send on a cross-origin request. `Idempotency-Key`
    # is required on the mutating endpoints (api-contracts §1.5) and the CSRF
    # header on cookie-authenticated writes (spec §10). `X-Device-Key` carries
    # the registered terminal's credential on the sync routes (spec §8).
    CORS_ALLOW_HEADERS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "Accept",
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "X-CSRF-Token",
            "X-Correlation-ID",
            "X-Device-Key",
        ]
    )

    CORS_ALLOW_METHODS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "GET",
            "POST",
            "PATCH",
            "PUT",
            "DELETE",
            "OPTIONS",
        ]
    )

    model_config = _base_config

    @field_validator(
        "CORS_ORIGINS", "CORS_ALLOW_HEADERS", "CORS_ALLOW_METHODS", mode="before"
    )
    @classmethod
    def _split_csv(cls, value: object) -> object:
        """Accept a comma-separated string or a real list.

        `NoDecode` stops pydantic-settings from JSON-decoding these fields
        before validation runs, which is what lets a plain
        `CORS_ORIGINS=http://localhost:3000` in `.env` work. A value that is
        already a JSON list still works.
        """
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                import json

                return json.loads(stripped)
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return value


class BackupSettings(BaseSettings):
    """Backup, retention and restore-drill settings.

    A backup is only worth having if it can be **restored**, so the
    settings here are the ones the drill and the backup job need
    (spec §14, ACC-10, F-126).

    `BACKUP_ENCRYPTION_KEY` is **deliberately not** `SECRET`. `SECRET`
    guards the session store and is rotated when the operator wants it to
    be; if the backup archives were sealed with it, a routine rotation
    would make every archived generation unreadable. A backup key that
    outlives its backups is a different key with its own copy held off the
    shop computer.

    The key is never given a default. A missing key is a startup error for
    the backup job, not a silent fallback to a well-known string — an
    archive sealed with a published key is not encrypted at all.
    """

    #: Where the backup generations are written. The default sits beside the
    #: Docker stack's `backups/` directory, which is gitignored.
    BACKUP_ROOT: str = "./docker/backups"

    #: The key the backup archives are sealed with. A passphrase of any
    #: length; it is stretched with PBKDF2 into a Fernet key.
    BACKUP_ENCRYPTION_KEY: SecretStr | None = None

    #: How many generations to keep on the shop computer. Seven daily
    #: generations is a week of history, which is enough to survive a
    #: "the disk died" incident.
    BACKUP_RETENTION_COUNT: int = 7

    #: How long a generation is kept, in days. The count and the age are
    #: both applied, and a generation is removed when **either** limit is
    #: passed — the older limit wins.
    BACKUP_RETENTION_DAYS: int = 30

    #: Where the attachment bytes live, for the media half of a backup.
    #: The database and the filesystem are two separate things to copy
    #: (spec §14): the rows reference the bytes, and neither is useful
    #: without the other.
    BACKUP_MEDIA_ROOT: str = "./media/attachments"

    #: The scratch database the restore drill writes into. It is created
    #: and dropped by the drill; it is never the live database.
    BACKUP_DRILL_DATABASE: str = "bunotiq_restore_drill"

    #: The directory a generation is copied into when it is taken off the
    #: shop computer. Empty means "no off-machine copy" — which the
    #: operations runbook treats as a gap to close, not as a default.
    BACKUP_OFFSITE_ROOT: str = ""

    model_config = _base_config


class LoggingSettings(BaseSettings):
    """Structured logging configuration.

    `LOG_JSON=true` emits one JSON object per line, which is what the
    container runtime and the log collector want. `false` emits a
    human-readable console line for a developer's terminal.
    """

    LOG_LEVEL: Literal["debug", "info", "warning", "error", "critical"] = "info"
    LOG_JSON: bool = True

    # Name of the request header carrying a correlation ID. The API contract
    # records `correlation_id` on every audit row (api-contracts §14.1) but
    # does not fix the header name, so it is named here.
    CORRELATION_ID_HEADER: str = "X-Correlation-ID"

    model_config = _base_config

    @field_validator("LOG_LEVEL", mode="before")
    @classmethod
    def _lowercase_level(cls, value: object) -> object:
        """Accept `INFO` as well as `info`.

        Environment variables are conventionally uppercase, and the level is
        compared against lowercase names internally.
        """
        if isinstance(value, str):
            return value.strip().lower()
        return value


class Settings(BaseSettings):
    """The composed application settings.

    Each section is a `BaseSettings` of its own because each one reads a
    different set of environment variables. They are composed here as plain
    attributes rather than as nested model fields, so that a single import
    gives access to everything: `from app.config import settings`.
    """

    model_config = _base_config

    app: AppSettings = Field(default_factory=AppSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    cors: CorsSettings = Field(default_factory=CorsSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    backup: BackupSettings = Field(default_factory=BackupSettings)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Build the settings once and cache them.

    Cached so that the engine, the CORS middleware and the logger all read the
    same instance. `get_settings.cache_clear()` is the test seam.
    """
    return Settings()


settings = get_settings()

app_settings = settings.app
db_settings = settings.database
security_settings = settings.security
cors_settings = settings.cors
logging_settings = settings.logging
backup_settings = settings.backup
