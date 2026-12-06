"""Test fixtures.

Integration tests run against **PostgreSQL**, not SQLite (spec §11). SQLite
cannot model the schema that matters here: `NUMERIC`, `JSONB`, `TSVECTOR`,
`INET`, partial unique indexes and the `CHECK` constraints that block negative
stock.

The schema is created once per session by running the Alembic migrations, so
the migration itself is under test. Each test then runs inside a transaction
that is rolled back afterwards, so the tests are independent and leave no rows
behind.
"""

import asyncio
import os
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# The test database is a separate database from the development one, so a
# mis-set environment variable can never wipe real data.
TEST_DATABASE_NAME = os.getenv("TEST_DATABASE_NAME", "bunotiq_pos_test")

# The application's own engine is bound to `DATABASE_URL` at import time, and
# the `client` fixture builds the app from that engine. The development
# `.env` points `DATABASE_NAME` at the *development* database, so without
# this line an API call in a test would write to the developer's real
# database.
#
# It has to be set **before** any `app.*` import, which is why it is at
# module scope rather than inside a fixture.
os.environ["DATABASE_NAME"] = TEST_DATABASE_NAME

# The application factory is imported at module scope so that every fixture
# builds the *same* application, and so that the engine is bound to the
# test database rather than the development one.
from app.main import create_app  # noqa: E402


def _admin_database_url() -> str:
    """The URL of the `postgres` maintenance database on the same server."""
    from app.config import db_settings

    password = db_settings.DATABASE_PASSWORD.get_secret_value()
    return (
        f"postgresql+asyncpg://{db_settings.DATABASE_USER}:{password}"
        f"@{db_settings.DATABASE_HOST}:{db_settings.DATABASE_PORT}/postgres"
    )


def _test_database_url() -> str:
    """The URL of the test database."""
    from app.config import db_settings

    password = db_settings.DATABASE_PASSWORD.get_secret_value()
    return (
        f"postgresql+asyncpg://{db_settings.DATABASE_USER}:{password}"
        f"@{db_settings.DATABASE_HOST}:{db_settings.DATABASE_PORT}/{TEST_DATABASE_NAME}"
    )


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def engine() -> AsyncIterator:
    """A session-scoped engine against a freshly migrated test database."""
    await _ensure_test_database_exists()

    test_engine = create_async_engine(_test_database_url())

    async with test_engine.begin() as connection:
        await connection.execute(text("DROP SCHEMA public CASCADE"))
        await connection.execute(text("CREATE SCHEMA public"))

    await _run_migrations(test_engine)

    yield test_engine

    await test_engine.dispose()


async def _ensure_test_database_exists() -> None:
    """Create the test database if it does not exist.

    A fresh CI runner has no test database; a local run may have one left over
    from a previous session.
    """
    admin_engine = create_async_engine(
        _admin_database_url(), isolation_level="AUTOCOMMIT"
    )
    try:
        async with admin_engine.connect() as connection:
            exists = await connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": TEST_DATABASE_NAME},
            )
            if not exists:
                await connection.execute(
                    text(f'CREATE DATABASE "{TEST_DATABASE_NAME}"')
                )
    finally:
        await admin_engine.dispose()


async def _run_migrations(test_engine) -> None:
    """Run the Alembic migrations against the test database.

    The migrations are the same ones that run in production, so testing the
    migration is part of the point (spec §11 — "migration from a clean
    database and from the previous schema version").

    `command.upgrade` is synchronous and opens its own connection, so it runs
    in a worker thread while the event loop stays free.
    """
    from alembic import command
    from alembic.config import Config

    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", _test_database_url())

    await asyncio.to_thread(command.upgrade, config, "head")


@pytest_asyncio.fixture
async def session(engine) -> AsyncIterator[AsyncSession]:
    """A session whose transaction is rolled back when the test ends."""
    connection = await engine.connect()
    transaction = await connection.begin()
    session_factory = async_sessionmaker(
        bind=connection, expire_on_commit=False, class_=AsyncSession
    )
    async with session_factory() as test_session:
        yield test_session
    await transaction.rollback()
    await connection.close()


@pytest_asyncio.fixture
async def client(engine) -> AsyncIterator[AsyncClient]:
    """An HTTP client bound to the application, without a live server.

    It depends on `engine` so that the test database exists and is migrated
    before the first request. The application's own engine is bound to the
    test database by the `DATABASE_NAME` override at the top of this file.
    """
    transport = ASGITransport(app=create_app())
    async with AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as http_client:
        yield http_client


# --- Phase 2: authentication fixtures -----------------------------------------
#
# **API writes through the `client` fixture are committed for real.** The
# `session` fixture's rollback does not undo them, because they run on the
# application's own engine rather than the test's transaction. Every test
# that creates an account therefore uses a **unique** identifier, so that
# two tests never collide on the unique indexes.

#: A password that satisfies the default policy.
STRONG_PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture

#: A password that does not.
WEAK_PASSWORD = "short"  # noqa: S105 — a test fixture


def unique_identifier(prefix: str = "user") -> str:
    """A unique email/username, safe to use in a test that commits."""
    return f"{prefix}-{uuid.uuid4().hex[:12]}@bunotiq.test"


@pytest.fixture
def unique_email() -> str:
    """A unique email address for a staff account."""
    return unique_identifier()


@pytest_asyncio.fixture
async def owner(engine) -> AsyncIterator[dict[str, object]]:
    """A signed-in owner, with the client and the CSRF headers.

    The owner holds every permission, so an owner client can exercise any
    route. The account is created **outside** the `client` fixture's
    request cycle — it is committed, so it needs a unique email.
    """
    from sqlalchemy import select

    from app.core.passwords import hash_password
    from app.database.session import AsyncSessionLocal
    from app.models.roles import Role
    from app.models.staff_members import StaffMember
    from app.models.staff_roles import StaffRole

    email = unique_identifier("owner")

    async with AsyncSessionLocal() as session:
        role = (
            await session.execute(select(Role).where(Role.role_key == "administrator"))
        ).scalar_one()

        member = StaffMember(
            staff_code=f"OWNER-{uuid.uuid4().hex[:8]}",
            full_name="Test Owner",
            email=email,
            password_hash=hash_password(STRONG_PASSWORD),
            password_changed_at=datetime.now(UTC),
            must_change_password=False,
            language="en",
            status="active",
            is_owner=True,
            two_factor_enabled=False,
            notification_preferences={},
        )
        session.add(member)
        await session.flush()

        session.add(
            StaffRole(
                staff_member_id=member.id,
                role_id=role.id,
                assigned_by=member.id,
            )
        )
        await session.commit()

    return {"email": email, "password": STRONG_PASSWORD, "staff_member_id": member.id}


@pytest_asyncio.fixture
async def owner_client(owner) -> AsyncIterator[tuple[AsyncClient, dict[str, str]]]:
    """A client signed in as the owner, plus the headers a write needs.

    The CSRF header is returned alongside so that a test can send a
    mutating request without re-deriving the token.
    """
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as http_client:
        response = await http_client.post(
            "/api/v1/auth/login",
            json={"identifier": owner["email"], "password": owner["password"]},
        )
        assert response.status_code == 200, response.text

        csrf_token = response.json()["csrf_token"]
        yield http_client, {"X-CSRF-Token": csrf_token}
