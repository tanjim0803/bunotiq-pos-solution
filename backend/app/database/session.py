"""The async engine and the session dependency.

Every handler takes a `SessionDep`. The session is rolled back on an
unhandled exception, so a failed request never leaves a half-written
transaction behind (spec §11 — "transaction rollback leaves zero rows").
"""

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import db_settings

async_engine = create_async_engine(
    db_settings.DATABASE_URL,
    echo=db_settings.DATABASE_ECHO,
    pool_size=db_settings.DATABASE_POOL_SIZE,
    max_overflow=db_settings.DATABASE_MAX_OVERFLOW,
    pool_timeout=db_settings.DATABASE_POOL_TIMEOUT,
    # The session timezone stays on UTC so that TIMESTAMPTZ reads are
    # unambiguous. Business dates are computed in Asia/Dhaka in the
    # application layer (spec §4).
    connect_args={
        "server_settings": {
            "timezone": "UTC",
            "application_name": "bunotiq-pos-api",
        }
    },
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    expire_on_commit=False,
    class_=AsyncSession,
    autoflush=False,
)


async def get_session() -> AsyncGenerator[AsyncSession]:
    """Yield a session, rolling back if the request fails."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


SessionDep = Annotated[AsyncSession, Depends(get_session)]
