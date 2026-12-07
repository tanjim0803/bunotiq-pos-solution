"""The audit trail.

`GET /audit-logs` is guarded by `audit_logs.view`. The trail is
**append-only** — the database refuses an `UPDATE` or a `DELETE` on it
(F-127), so a row written here cannot be edited or removed afterwards.

The trail is evidence, not a debugging aid: it records who did what, to
which entity, with the before and after state.

**Phase 8 adds the integrity check.** The append-only trigger stops an
`UPDATE` and a `DELETE`, but it cannot stop a `TRUNCATE`, a `DROP
TRIGGER` by a superuser, or a row written with a false story. So the
trail also carries a **hash chain**: each row holds the SHA-256 of its
own contents together with the previous row's hash.

`GET /audit-logs/verify` recomputes that chain and reports the first
break. It is guarded by `audit_logs.verify`, a permission of its own —
a staff member who may read the trail does not thereby gain the ability
to re-hash it.
"""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission, require_csrf
from app.models.audit_logs import AuditLog
from app.schemas.audit import (
    AuditLogRow,
    AuditVerifyRequest,
    AuditVerifyResponse,
)
from app.services import audit_integrity_service

router = APIRouter(prefix="/audit-logs", tags=["audit"])

_view_audit_logs = RequirePermission("audit_logs.view")
_verify_audit_logs = RequirePermission("audit_logs.verify")


def _row(row: AuditLog) -> AuditLogRow:
    """One audit row, as the response carries it."""
    return AuditLogRow(
        id=row.id,
        actor_id=row.actor_id,
        actor_role=row.actor_role,
        action=row.action,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        before_data=row.before_data,
        after_data=row.after_data,
        reason=row.reason,
        ip_address=row.ip_address,
        device_id=row.device_id,
        correlation_id=row.correlation_id,
        occurred_at=row.occurred_at,
    )


@router.get(
    "",
    response_model=list[AuditLogRow],
    dependencies=[Depends(_view_audit_logs)],
    summary="Read the audit trail",
)
async def list_audit_logs(
    session: SessionDep,
    user: CurrentUser,
    entity_type: Annotated[str | None, Query(max_length=60)] = None,
    entity_id: Annotated[uuid.UUID | None, Query()] = None,
    actor_id: Annotated[uuid.UUID | None, Query()] = None,
    action: Annotated[str | None, Query(max_length=80)] = None,
    since: Annotated[datetime | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[AuditLogRow]:
    """The audit trail, newest first.

    The list is deliberately unpaginated and capped at `limit` rows: this
    is a screen somebody reads, not a bulk export.
    """
    statement = select(AuditLog)
    if entity_type is not None:
        statement = statement.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        statement = statement.where(AuditLog.entity_id == entity_id)
    if actor_id is not None:
        statement = statement.where(AuditLog.actor_id == actor_id)
    if action is not None:
        statement = statement.where(AuditLog.action == action)
    if since is not None:
        statement = statement.where(AuditLog.occurred_at >= since)

    statement = statement.order_by(AuditLog.occurred_at.desc()).limit(limit)

    result = await session.execute(statement)

    return [_row(row) for row in result.scalars().all()]


@router.get(
    "/verify",
    response_model=AuditVerifyResponse,
    dependencies=[Depends(_verify_audit_logs)],
    summary="Verify the audit trail's integrity",
)
async def verify_audit_chain(
    session: SessionDep,
    user: CurrentUser,
    limit: Annotated[int | None, Query(ge=1, le=100_000)] = None,
) -> AuditVerifyResponse:
    """Check the audit trail's hash chain for tampering.

    The chain is verified by recomputing each row's hash from the row's
    own contents and comparing it with the hash the database recorded.

    A **discontinuity** means a row was removed: the row's `prev_hash`
    does not match the previous row's `row_hash`. A **hash mismatch**
    means a row was edited: the row's stored hash does not match its
    contents. A **head mismatch** means the recorded chain head does not
    match the last row.

    `limit` caps how many rows are read. It is used by the health check,
    which verifies the most recent rows rather than the whole trail.

    The response is a report, not a page of the trail. It carries the
    chain's health and the location of any break — not the contents of
    the rows, which `GET /audit-logs` is for.
    """
    result = await audit_integrity_service.verify_chain(session, limit=limit)
    return AuditVerifyResponse(**result.as_dict())


@router.post(
    "/verify/rebuild",
    response_model=AuditVerifyResponse,
    dependencies=[Depends(_verify_audit_logs), Depends(_view_audit_logs)],
    summary="Rebuild the audit trail's hash chain",
)
async def rebuild_audit_chain(
    payload: AuditVerifyRequest,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> AuditVerifyResponse:
    """Recompute the chain over the rows as they stand.

    This is what an operator runs **after** investigating a break and
    knowing why it happened. It rewrites the hashes so that the chain
    describes the trail that is actually there.

    It is not a repair that hides anything. The rewrite is itself an
    audited event — `audit.chain_rebuilt`, with the operator's reason
    attached — and the reason is required. An operator who rebuilds a
    chain without a reason cannot.

    Rebuilding needs **both** `audit_logs.verify` and `audit_logs.view`.
    Rewriting the evidence's own hashes is strictly stronger than reading
    it, and somebody who may alter the trail without being able to
    inspect it has the wrong set of rights.

    The rebuild is **not** undone by a downgrade: the rows keep their
    new hashes and the chain state keeps its new head. Downgrading
    removes the chain columns, and the trail becomes the plain
    append-only log it was before Phase 8.
    """
    result = await audit_integrity_service.rebuild_chain(
        session,
        reason=payload.reason,
        actor_id=user.staff_member_id,
    )

    # The commit is what makes the rebuild real. Without it the whole
    # rewrite — the new hashes, the new chain head, and the
    # `audit.chain_rebuilt` row that records it — is rolled back when
    # the session closes, and the operator is told the chain is intact
    # when nothing was written at all. The one action that must leave a
    # trace has to leave one.
    await session.commit()

    return AuditVerifyResponse(**result.as_dict())


@router.get(
    "/{audit_log_id}",
    response_model=AuditLogRow,
    dependencies=[Depends(_view_audit_logs)],
    summary="Read one audit row",
)
async def read_audit_log(
    audit_log_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> AuditLogRow:
    """One audit row."""
    result = await session.execute(select(AuditLog).where(AuditLog.id == audit_log_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise ApiError("not_found", "The audit log was not found.")

    return _row(row)
