"""Health, readiness, and the version the operator is running.

Two public endpoints, no permission required (api-contracts §14.2):

- `GET /api/v1/health` — `200` if the process is up.
- `GET /api/v1/readiness` — `200` if the database answers, `503` otherwise.

Neither leaks version or dependency detail to an unauthenticated caller
(spec §10). The readiness failure names the failing dependency and
nothing else — no credentials, no connection string.

**The version is not on either of them.** A version number tells an
attacker which advisories apply to this installation, and these two
endpoints need no session, so anything on them is public. The version
is served from `GET /api/v1/system/version`, which needs a signed-in
staff member with the `settings.general_settings` permission — the same
permission that guards the business settings, because knowing what is
running is an operator's question, not a stranger's.
"""

from typing import Any

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.logging import get_logger
from app.core.version import APP_VERSION
from app.database.session import AsyncSessionLocal
from app.dependencies.auth import CurrentUser, RequirePermission

router = APIRouter(tags=["health"])
log = get_logger("bunotiq.health")

#: The right to ask what the installation is running.
_manage_settings = RequirePermission("settings.general_settings")


@router.get("/health", summary="Process liveness")
async def health() -> dict[str, Any]:
    """The process is running.

    Deliberately does not touch the database — that is what `/readiness`
    is for. A liveness probe that fails when the database is down causes the
    orchestrator to restart a perfectly healthy process.
    """
    return {"status": "ok"}


@router.get("/readiness", summary="Dependency readiness")
async def readiness(response: Response) -> dict[str, Any]:
    """The process is up and its dependencies are reachable.

    Returns `503` with the failing dependency named when the database does
    not answer. The body carries no credentials and no connection string.

    **A schema mismatch is reported here too.** The process is up, but it
    is not serving, because the code and the database disagree about the
    shape of the data. The orchestrator takes the container out of the
    load balancer on a `503`, and the operator sees which dependency is
    at fault.
    """
    from app.main import schema_status

    status_object = schema_status()
    if status_object is not None and not status_object.matches:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {
            "status": "unavailable",
            "dependencies": {"schema": "mismatch"},
        }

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


@router.get(
    "/system/version",
    dependencies=[Depends(_manage_settings)],
    summary="The version this installation is running",
)
async def system_version(
    response: Response,
    user: CurrentUser,
) -> dict[str, Any]:
    """What this installation is running.

    The **application** version and the **schema** version are two
    different numbers, and the operator needs both: the first to know
    which release they are on, the second to know whether the database
    matches it.

    The comparison is made **here**, against the live database, rather
    than relying on the startup check — the operator is asking the
    question precisely when something is wrong, and the answer has to be
    current.

    The body carries the two versions and whether they agree. It does
    **not** carry the connection string, the credential, or any
    dependency detail.
    """
    from app.core.version import compare_schema
    from app.services import schema_service

    actual = ""
    try:
        async with AsyncSessionLocal() as session:
            actual = await schema_service.live_revision(session)
    except Exception as exc:
        log.warning("version.database_unavailable", error=str(exc))

    comparison = compare_schema(actual)

    if not comparison.matches:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "data": {
            "app_version": APP_VERSION,
            "schema_version": comparison.actual,
            "expected_schema_version": comparison.expected,
            "schema_matches": comparison.matches,
            "detail": comparison.describe(),
        }
    }
