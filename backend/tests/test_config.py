"""The settings module.

Settings come from the environment and nowhere else (spec §3). The rules
that matter most are the ones that protect secrets and the CORS allowlist.
"""

import pytest
from pydantic import ValidationError

from app.config import (
    AppSettings,
    CorsSettings,
    DatabaseSettings,
    SecuritySettings,
    get_settings,
)


def _without_env_file(settings_cls, **overrides):
    """Build a settings class that ignores `.env`.

    The `.env` file supplies values for every setting, so a test that wants
    to check what happens when a value is *missing* has to bypass it.
    """
    return settings_cls(_env_file=None, **overrides)


class TestDatabaseSettings:
    def test_database_url_is_async(self) -> None:
        settings = DatabaseSettings(
            DATABASE_USER="postgres",
            DATABASE_PASSWORD="secret",
            DATABASE_HOST="localhost",
            DATABASE_PORT=5432,
            DATABASE_NAME="bunotiq",
        )

        assert settings.DATABASE_URL.startswith("postgresql+asyncpg://")
        assert settings.DATABASE_URL.endswith("/bunotiq")

    def test_password_is_not_a_plain_string(self) -> None:
        """The password must not leak into a log line or a repr."""
        settings = DatabaseSettings(
            DATABASE_USER="postgres",
            DATABASE_PASSWORD="hunter2",
            DATABASE_HOST="localhost",
            DATABASE_PORT=5432,
            DATABASE_NAME="bunotiq",
        )

        assert "hunter2" not in repr(settings)
        assert settings.DATABASE_PASSWORD.get_secret_value() == "hunter2"

    def test_password_is_required(self) -> None:
        """A missing password is a startup error, not a silent fallback."""
        with pytest.raises(ValidationError):
            _without_env_file(
                DatabaseSettings,
                DATABASE_USER="postgres",
                DATABASE_HOST="localhost",
                DATABASE_PORT=5432,
                DATABASE_NAME="bunotiq",
            )


class TestSecuritySettings:
    def test_secret_is_required(self) -> None:
        """A missing secret is a startup error.

        There is no default, so the application cannot start with a
        well-known secret.
        """
        with pytest.raises(ValidationError):
            _without_env_file(SecuritySettings)

    def test_secret_is_not_a_plain_string(self) -> None:
        settings = SecuritySettings(SECRET="a-secret-value")

        assert "a-secret-value" not in repr(settings)

    def test_cookie_is_secure_in_production(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """`Secure` is forced on in production.

        A session cookie without it is exposed on any plaintext hop
        (spec §10).
        """
        monkeypatch.setenv("APP_ENV", "production")

        settings = SecuritySettings(SECRET="a-secret-value")

        assert settings.SESSION_COOKIE_SECURE is True

    def test_cookie_is_not_secure_in_development(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A local HTTP development server cannot set a `Secure` cookie."""
        monkeypatch.setenv("APP_ENV", "development")

        settings = SecuritySettings(SECRET="a-secret-value")

        assert settings.SESSION_COOKIE_SECURE is False


class TestCorsSettings:
    def test_origins_parse_from_a_comma_separated_string(self) -> None:
        """A human writes a comma-separated list into `.env`."""
        settings = CorsSettings(
            CORS_ORIGINS="http://localhost:3000,http://localhost:3001"
        )

        assert settings.CORS_ORIGINS == [
            "http://localhost:3000",
            "http://localhost:3001",
        ]

    def test_origins_parse_from_a_json_list(self) -> None:
        """A JSON list still works, for anyone who prefers it."""
        settings = CorsSettings(CORS_ORIGINS='["http://localhost:3000"]')

        assert settings.CORS_ORIGINS == ["http://localhost:3000"]

    def test_idempotency_and_csrf_headers_are_allowed(self) -> None:
        """The headers the API contract requires must be allowed.

        `Idempotency-Key` is required on the mutating endpoints
        (api-contracts §1.5) and the CSRF header on cookie-authenticated
        writes (spec §10). A browser that cannot send them cannot use the
        API.
        """
        settings = CorsSettings()

        assert "Idempotency-Key" in settings.CORS_ALLOW_HEADERS
        assert "X-CSRF-Token" in settings.CORS_ALLOW_HEADERS
        assert "X-Correlation-ID" in settings.CORS_ALLOW_HEADERS


class TestAppSettings:
    def test_debug_defaults_to_false(self) -> None:
        """Debug mode is off outside a developer's own machine (spec §10)."""
        assert _without_env_file(AppSettings).DEBUG is False

    def test_docs_are_off_by_default(self) -> None:
        """The interactive docs are not served unless asked for."""
        assert _without_env_file(AppSettings).ENABLE_API_DOCS is False

    def test_docs_can_be_turned_on_explicitly(self) -> None:
        """A deliberate debug session may re-enable them."""
        settings = _without_env_file(AppSettings, ENABLE_API_DOCS=True)

        assert settings.ENABLE_API_DOCS is True


class TestSettingsComposition:
    def test_every_section_is_present(self) -> None:
        settings = get_settings()

        assert settings.app is not None
        assert settings.database is not None
        assert settings.security is not None
        assert settings.cors is not None
        assert settings.logging is not None

    def test_settings_are_cached(self) -> None:
        """One instance, so the engine and the logger agree.

        `get_settings.cache_clear()` is the test seam for a test that needs
        different environment values.
        """
        assert get_settings() is get_settings()
