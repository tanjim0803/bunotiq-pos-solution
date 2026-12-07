"""The audit trail and the security event log.

Two logs, kept apart on purpose (data-dictionary §13.5 and §13.6):

- `audit_logs` is **evidence**. It records who did what to which entity, with
  the before and after state. It is append-only at the database level.
- `security_events` is **signal**. It records authentication and access
  events that somebody should be told about.

Both take the correlation ID from the request context, so one action can be
followed across the request, the service and the database.

**No PHI goes into either table.** The payload is passed through
`app.core.logging.redact`, which strips clinical notes, patient details and
credentials.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import (
    actor_id_context,
    get_correlation_id,
    redact,
    redact_reason,
)
from app.models.audit_logs import AuditLog
from app.models.security_events import SecurityEvent

# The security event vocabulary (data-dictionary §13.6).
SECURITY_EVENT_LOGIN_SUCCESS = "login_success"
SECURITY_EVENT_LOGIN_FAILED = "login_failed"
SECURITY_EVENT_LOGOUT = "logout"
SECURITY_EVENT_SESSION_REVOKED = "session_revoked"
SECURITY_EVENT_PASSWORD_CHANGED = "password_changed"  # noqa: S105 — an event name, not a password
SECURITY_EVENT_PASSWORD_RESET = "password_reset"  # noqa: S105 — an event name, not a password
SECURITY_EVENT_PERMISSION_CHANGED = "permission_changed"
SECURITY_EVENT_TWO_FACTOR_ENABLED = "two_factor_enabled"
SECURITY_EVENT_TWO_FACTOR_FAILED = "two_factor_failed"
SECURITY_EVENT_DEVICE_REGISTERED = "device_registered"
SECURITY_EVENT_DEVICE_APPROVED = "device_approved"
SECURITY_EVENT_DEVICE_REVOKED = "device_revoked"
SECURITY_EVENT_RATE_LIMIT_HIT = "rate_limit_hit"

# The severities.
SEVERITY_INFO = "info"
SEVERITY_WARNING = "warning"
SEVERITY_CRITICAL = "critical"


def _now() -> datetime:
    """The current UTC time.

    `datetime.now(UTC)` rather than `utcnow()`, which is deprecated.
    """
    return datetime.now(UTC)


async def record_audit(
    session: AsyncSession,
    *,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    actor_role: str | None = None,
    before_data: dict[str, Any] | None = None,
    after_data: dict[str, Any] | None = None,
    reason: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    device_id: uuid.UUID | None = None,
) -> AuditLog:
    """Write one row to the audit trail.

    The actor defaults to whoever is bound to the request context, so a
    handler does not have to pass it explicitly.
    """
    resolved_actor = actor_id if actor_id is not None else actor_id_context.get()

    row = AuditLog(
        actor_id=resolved_actor,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before_data=redact(before_data) if before_data else None,
        after_data=redact(after_data) if after_data else None,
        # The reason is free text typed by a staff member, so it can
        # carry a patient's name. The reason itself is the record of
        # *why*; the identifying detail inside it is not.
        reason=redact_reason(reason),
        ip_address=ip_address,
        user_agent=user_agent,
        device_id=device_id,
        correlation_id=get_correlation_id(),
        occurred_at=_now(),
    )
    session.add(row)
    await session.flush()

    # The hash chain is computed by a `BEFORE INSERT` trigger, which
    # modifies the row in the database. SQLAlchemy does not see that, so
    # the in-memory object still carries `row_hash = None`. The row is
    # refreshed so that a caller reading `row.row_hash` sees what the
    # database actually stored — otherwise the application would believe
    # the row is unchained when it is chained.
    await session.refresh(row, attribute_names=["prev_hash", "row_hash"])

    return row


async def record_security_event(
    session: AsyncSession,
    *,
    event_type: str,
    staff_member_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    severity: str = SEVERITY_INFO,
    identifier: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    device_id: uuid.UUID | None = None,
    metadata: dict[str, Any] | None = None,
) -> SecurityEvent:
    """Write one row to the security event log."""
    row = SecurityEvent(
        event_type=event_type,
        staff_member_id=staff_member_id,
        actor_id=actor_id,
        severity=severity,
        identifier=identifier,
        ip_address=ip_address,
        user_agent=user_agent,
        device_id=device_id,
        event_metadata=redact(metadata) if metadata else {},
        occurred_at=_now(),
    )
    session.add(row)
    await session.flush()
    return row
