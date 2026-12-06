"""The audit trail.

`GET /audit-logs` is guarded by `audit_logs.view`. The trail is
**append-only** — the database refuses an `UPDATE` or a `DELETE` on it
(F-127), so a row written here cannot be edited or removed afterwards.

The trail is evidence, not a debugging aid: it records who did what, to
which entity, with the before and after state.
"""

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission
from app.models.audit_logs import AuditLog

router = APIRouter(prefix="/audit-logs", tags=["audit"])

_view_audit_logs = RequirePermission("audit_logs.view")


@router.get(
    "",
    response_model=list[dict[str, Any]],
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
) -> list[dict[str, Any]]:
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

    return [
        {
            "id": row.id,
            "actor_id": row.actor_id,
            "actor_role": row.actor_role,
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "before_data": row.before_data,
            "after_data": row.after_data,
            "reason": row.reason,
            "ip_address": row.ip_address,
            "device_id": row.device_id,
            "correlation_id": row.correlation_id,
            "occurred_at": row.occurred_at,
        }
        for row in result.scalars().all()
    ]


@router.get(
    "/{audit_log_id}",
    response_model=dict[str, Any],
    dependencies=[Depends(_view_audit_logs)],
    summary="Read one audit row",
)
async def read_audit_log(
    audit_log_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    """One audit row."""
    result = await session.execute(select(AuditLog).where(AuditLog.id == audit_log_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise ApiError("not_found", "The audit log was not found.")

    return {
        "id": row.id,
        "actor_id": row.actor_id,
        "actor_role": row.actor_role,
        "action": row.action,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "before_data": row.before_data,
        "after_data": row.after_data,
        "reason": row.reason,
        "ip_address": row.ip_address,
        "device_id": row.device_id,
        "correlation_id": row.correlation_id,
        "occurred_at": row.occurred_at,
    }
