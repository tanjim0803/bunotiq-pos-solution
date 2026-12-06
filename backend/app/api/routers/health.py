"""Health and readiness.

Two public endpoints, no permission required (api-contracts §14.2):

- `GET /api/v1/health` — `200` if the process is up.
- `GET /api/v1/readiness` — `200` if the database answers, `503` otherwise.

Neither leaks version or dependency detail to an unauthenticated caller
(spec §10). The readiness failure names the failing dependency and nothing
else — no credentials, no connection string.
"""

from typing import Any

from fastapi import APIRouter, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.logging import get_logger
from app.database.session import AsyncSessionLocal

router = APIRouter(tags=["health"])
log = get_logger("bunotiq.health")


@router.get("/health", summary="Process liveness")
async def health() -> dict[str, Any]:
    """The process is running.

    Deliberately does not touch the database — that is what `/readiness` is
    for. A liveness probe that fails when the database is down causes the
    orchestrator to restart a perfectly healthy process.
    """
    return {"status": "ok"}


@router.get("/readiness", summary="Dependency readiness")
async def readiness(response: Response) -> dict[str, Any]:
    """The process is up and its dependencies are reachable.

    Returns `503` with the failing dependency named when the database does
    not answer. The body carries no credentials and no connection string.
    """
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        log.warning("readiness.database_unavailable")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {
            "status": "unavailable",
            "dependencies": {"database": "unavailable"},
        }

    return {"status": "ok", "dependencies": {"database": "ok"}}
