"""A migration round-trip check on a throwaway database.

Creates a scratch database, upgrades it to head, downgrades it to base and
upgrades it again, then drops it. Used to verify that the migration chain
is reversible, which the CI migrations job also asserts.
"""

import asyncio
import os
import re
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

# The script is run from the `backend` directory, so the application package
# is one level up.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

SCRATCH_DB = os.getenv("SCRATCH_DB_NAME", "bunotiq_migration_scratch")

#: What a scratch database's name is allowed to be.
#:
#: PostgreSQL cannot bind an identifier as a parameter, so the name has
#: to be validated rather than parameterised. The name reaches
#: `DROP DATABASE` and `CREATE DATABASE` as an identifier, so a name
#: carrying a quote would break out of it — and the name comes from the
#: environment, which is not a trusted place to take an identifier from.
_SCRATCH_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def _validate_scratch_name(name: str) -> str:
    """Check that a scratch database's name is safe to act on.

    The name is also refused if it is the live database's own name: the
    script drops the scratch database before creating it, so a
    mistyped `SCRATCH_DB_NAME` would otherwise drop the pharmacy's
    records.
    """
    if not _SCRATCH_NAME.match(name):
        raise ValueError(
            f"Refusing to use that scratch database name {name!r}: it is not a "
            "plain identifier."
        )

    from app.config import db_settings

    live = db_settings.DATABASE_NAME
    if live and name == live:
        raise ValueError(
            "Refusing to use the live database as the scratch database. "
            "Set SCRATCH_DB_NAME to a different name."
        )

    return name


def _password() -> str:
    """The database password, read from the environment or the `.env`."""
    from app.config import db_settings

    return db_settings.DATABASE_PASSWORD.get_secret_value()


def _url(database: str) -> str:
    from app.config import db_settings

    return (
        f"postgresql+asyncpg://{db_settings.DATABASE_USER}:{_password()}"
        f"@{db_settings.DATABASE_HOST}:{db_settings.DATABASE_PORT}/{database}"
    )


async def _drop_and_create() -> None:
    """Drop the scratch database if it exists and create it empty."""
    _validate_scratch_name(SCRATCH_DB)
    admin = create_async_engine(_url("postgres"), isolation_level="AUTOCOMMIT")
    try:
        async with admin.connect() as connection:
            await connection.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :name AND pid <> pg_backend_pid()"
                ),
                {"name": SCRATCH_DB},
            )
            await connection.execute(text(f'DROP DATABASE IF EXISTS "{SCRATCH_DB}"'))
            await connection.execute(text(f'CREATE DATABASE "{SCRATCH_DB}"'))
    finally:
        await admin.dispose()


async def _drop() -> None:
    """Drop the scratch database."""
    _validate_scratch_name(SCRATCH_DB)
    admin = create_async_engine(_url("postgres"), isolation_level="AUTOCOMMIT")
    try:
        async with admin.connect() as connection:
            await connection.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :name AND pid <> pg_backend_pid()"
                ),
                {"name": SCRATCH_DB},
            )
            await connection.execute(text(f'DROP DATABASE IF EXISTS "{SCRATCH_DB}"'))
    finally:
        await admin.dispose()


async def main() -> int:
    """Run the round trip and report."""
    from alembic import command
    from alembic.config import Config

    await _drop_and_create()

    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", _url(SCRATCH_DB))

    try:
        await asyncio.to_thread(command.upgrade, config, "head")
        print("upgrade to head: OK")

        await asyncio.to_thread(command.downgrade, config, "base")
        print("downgrade to base: OK")

        await asyncio.to_thread(command.upgrade, config, "head")
        print("upgrade to head again: OK")

        await asyncio.to_thread(command.check, config)
        print("alembic check: OK")
    except Exception as exc:
        print(f"FAILED: {exc}")
        return 1
    finally:
        await _drop()

    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
