"""The health and readiness endpoints (api-contracts §14.2).

Both are public — no permission is required — and neither may leak version or
dependency detail to an unauthenticated caller (spec §10).
"""

import pytest
from httpx import AsyncClient


async def test_health_returns_ok(client: AsyncClient) -> None:
    """`/health` is `200` when the process is up."""
    response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_health_does_not_leak_version_or_dependency_detail(
    client: AsyncClient,
) -> None:
    """The health body carries nothing beyond its own status.

    An unauthenticated caller must not learn the application version, the
    Python version, the database version or the driver in use (spec §10).
    """
    response = await client.get("/api/v1/health")

    body = response.text.lower()
    for leak in ("version", "python", "postgres", "asyncpg", "sqlalchemy"):
        assert leak not in body


async def test_readiness_returns_ok_when_the_database_answers(
    client: AsyncClient,
) -> None:
    """`/readiness` is `200` when the database is reachable."""
    response = await client.get("/api/v1/readiness")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["dependencies"]["database"] == "ok"


async def test_readiness_reports_503_when_the_database_is_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`/readiness` is `503` when the database does not answer.

    The body names the failing dependency and nothing else — no credentials,
    no connection string (api-contracts §14.2).
    """
    from sqlalchemy.exc import OperationalError

    from app.api.routers import health

    def _fail() -> None:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(health.AsyncSessionLocal, "_get_session", _fail, raising=False)

    # Replace the session factory with one whose execute always fails.
    class _FailingSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(health, "AsyncSessionLocal", lambda: _FailingSession())

    from httpx import ASGITransport

    from app.main import create_app

    app = create_app()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as failing_client:
        response = await failing_client.get("/api/v1/readiness")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["dependencies"]["database"] == "unavailable"

    # No credentials and no connection string in the failure body.
    text = response.text.lower()
    for leak in ("postgresql", "password", "://", "5432", "asyncpg"):
        assert leak not in text


async def test_health_endpoints_require_no_permission(client: AsyncClient) -> None:
    """Neither endpoint is behind a session.

    A liveness probe cannot carry a cookie (api-contracts §14.2, §16).
    """
    for path in ("/api/v1/health", "/api/v1/readiness"):
        response = await client.get(path)
        assert response.status_code == 200
        assert "set-cookie" not in response.headers
