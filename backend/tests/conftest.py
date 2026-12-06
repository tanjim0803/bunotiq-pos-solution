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
from collections.abc import AsyncIterator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# The test database is a separate database from the development one, so a
# mis-set environment variable can never wipe real data.
TEST_DATABASE_NAME = os.getenv("TEST_DATABASE_NAME", "bunotiq_pos_test")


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
async def client() -> AsyncIterator[AsyncClient]:
    """An HTTP client bound to the application, without a live server."""
    from app.main import create_app

    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as http_client:
        yield http_client
