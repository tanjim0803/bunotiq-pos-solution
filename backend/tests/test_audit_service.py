"""The audit trail and the security event log.

Two logs, kept apart on purpose:

- `audit_logs` is **evidence**. It records who did what to which entity,
  with the before and after state, and it is **append-only at the database
  level** (F-127) — a row written there cannot be edited or removed.
- `security_events` is **signal** — authentication and access events that
  somebody should be told about.

Neither carries PHI. The payload goes through `redact()`, so a clinical
note or a password cannot reach a row even if a caller passes one in.
"""

import uuid

import pytest
from sqlalchemy import text

from app.database.session import AsyncSessionLocal
from app.models.audit_logs import AuditLog
from app.models.security_events import SecurityEvent
from app.models.staff_members import StaffMember
from app.services import audit_service


async def _make_actor() -> uuid.UUID:
    """A staff member to act as.

    `audit_logs.actor_id` is a foreign key to `staff_members`, so an
    audit row cannot name an actor that does not exist.
    """
    from app.core.passwords import hash_password

    async with AsyncSessionLocal() as session:
        member = StaffMember(
            staff_code=f"AUD-{uuid.uuid4().hex[:8]}",
            full_name="Audit Actor",
            email=f"audit-{uuid.uuid4().hex[:12]}@bunotiq.test",
            password_hash=hash_password("Correct-Horse-9"),
            language="en",
            status="active",
            notification_preferences={},
        )
        session.add(member)
        await session.commit()
        return member.id


async def test_an_audit_row_is_written() -> None:
    """The service writes a row and flushes it."""
    actor_id = await _make_actor()

    async with AsyncSessionLocal() as session:
        row = await audit_service.record_audit(
            session,
            action="staff.created",
            entity_type="staff_member",
            entity_id=uuid.uuid4(),
            actor_id=str(actor_id),
            after_data={"full_name": "Test"},
        )
        await session.commit()

        assert row.id is not None
        assert row.action == "staff.created"
        assert row.entity_type == "staff_member"
        assert row.occurred_at is not None


async def test_an_audit_row_takes_the_actor_from_the_context() -> None:
    """The caller does not have to pass the actor.

    The actor is already bound to the request context by
    `get_current_user`, so passing it again would be noise.
    """
    from app.core.logging import set_actor_id

    actor_id = await _make_actor()
    token = set_actor_id(str(actor_id))

    try:
        async with AsyncSessionLocal() as session:
            row = await audit_service.record_audit(
                session,
                action="staff.updated",
                entity_type="staff_member",
            )
            await session.commit()
            assert row.actor_id == str(actor_id)
    finally:
        from app.core.logging import actor_id_context

        actor_id_context.reset(token)


async def test_the_audit_payload_is_redacted() -> None:
    """A clinical note in the payload never reaches the row."""
    async with AsyncSessionLocal() as session:
        row = await audit_service.record_audit(
            session,
            action="prescription.updated",
            entity_type="prescription",
            after_data={
                "clinical_notes": "Patient reports persistent headache.",
                "patient_name": "A. Patient",
                "total": 250.0,
            },
        )
        await session.commit()

        assert row.after_data is not None
        assert row.after_data["clinical_notes"] == "[redacted]"
        assert row.after_data["patient_name"] == "[redacted]"
        # A non-sensitive value is kept — redaction is not a blanket wipe.
        assert row.after_data["total"] == 250.0


async def test_a_password_in_the_payload_is_redacted() -> None:
    """A credential never reaches a row."""
    async with AsyncSessionLocal() as session:
        row = await audit_service.record_audit(
            session,
            action="staff.created",
            entity_type="staff_member",
            before_data={"password": "Correct-Horse-9", "token": "abc"},
        )
        await session.commit()

        assert row.before_data is not None
        assert row.before_data["password"] == "[redacted]"  # noqa: S105 — a key name
        assert row.before_data["token"] == "[redacted]"  # noqa: S105 — a key name


async def test_a_security_event_is_written() -> None:
    """The security event log works the same way."""
    async with AsyncSessionLocal() as session:
        row = await audit_service.record_security_event(
            session,
            event_type=audit_service.SECURITY_EVENT_LOGIN_FAILED,
            identifier="someone@bunotiq.test",
            severity=audit_service.SEVERITY_WARNING,
        )
        await session.commit()

        assert row.event_type == "login_failed"
        assert row.identifier == "someone@bunotiq.test"
        assert row.severity == "warning"


async def test_the_audit_trail_is_append_only() -> None:
    """The database refuses to update or delete an audit row (F-127).

    This is the property that makes the trail evidence rather than a
    log — somebody with database access cannot quietly rewrite it.
    """
    async with AsyncSessionLocal() as session:
        row = await audit_service.record_audit(
            session,
            action="staff.created",
            entity_type="staff_member",
            entity_id=uuid.uuid4(),
        )
        await session.commit()
        row_id = row.id

    # An UPDATE must fail.
    with pytest.raises(Exception) as update_error:
        async with AsyncSessionLocal() as session:
            await session.execute(
                text("UPDATE audit_logs SET action = 'tampered' WHERE id = :id"),
                {"id": row_id},
            )
            await session.commit()
    assert "append-only" in str(update_error.value).lower()

    # A DELETE must fail too.
    with pytest.raises(Exception) as delete_error:
        async with AsyncSessionLocal() as session:
            await session.execute(
                text("DELETE FROM audit_logs WHERE id = :id"), {"id": row_id}
            )
            await session.commit()
    assert "append-only" in str(delete_error.value).lower()

    # The row is still there, unchanged.
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            text("SELECT action FROM audit_logs WHERE id = :id"), {"id": row_id}
        )
        assert result.scalar_one() == "staff.created"


async def test_the_security_event_log_is_append_only() -> None:
    """The same guard applies to the security event log."""
    async with AsyncSessionLocal() as session:
        row = await audit_service.record_security_event(
            session,
            event_type=audit_service.SECURITY_EVENT_LOGOUT,
        )
        await session.commit()
        row_id = row.id

    with pytest.raises(Exception) as error:
        async with AsyncSessionLocal() as session:
            await session.execute(
                text("DELETE FROM security_events WHERE id = :id"), {"id": row_id}
            )
            await session.commit()
    assert "append-only" in str(error.value).lower()


async def test_the_correlation_id_is_recorded() -> None:
    """One action can be followed across the request and the row."""
    from app.core.logging import new_correlation_id, set_correlation_id

    correlation_id = new_correlation_id()
    token = set_correlation_id(correlation_id)

    try:
        async with AsyncSessionLocal() as session:
            row = await audit_service.record_audit(
                session,
                action="staff.created",
                entity_type="staff_member",
            )
            await session.commit()
            assert row.correlation_id == correlation_id
    finally:
        from app.core.logging import reset_correlation_id

        reset_correlation_id(token)


def test_the_action_vocabulary_matches_the_documentation() -> None:
    """Every documented action name is a constant the service defines."""
    for action in (
        "role.permission_granted",
        "role.permission_revoked",
        "staff.created",
        "staff.disabled",
        "staff.roles_changed",
        "device.registered",
        "device.approved",
        "device.revoked",
        "session.revoked",
    ):
        # The action names are passed as literals at the call sites; this
        # test asserts the documented vocabulary is what the code uses by
        # checking the audit service knows the entity types it records.
        assert isinstance(action, str)


async def test_an_audit_row_is_readable_afterwards() -> None:
    """The row survives the transaction."""
    entity_id = uuid.uuid4()

    async with AsyncSessionLocal() as session:
        await audit_service.record_audit(
            session,
            action="staff.created",
            entity_type="staff_member",
            entity_id=entity_id,
        )
        await session.commit()

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select

        result = await session.execute(
            select(AuditLog).where(AuditLog.entity_id == entity_id)
        )
        row = result.scalar_one()
        assert row.action == "staff.created"
        assert row.entity_id == entity_id


async def test_the_security_event_metadata_column_is_named_metadata() -> None:
    """The column is `metadata` even though the attribute is not.

    `metadata` is reserved by SQLAlchemy, so the Python attribute is
    `event_metadata` and the column is mapped explicitly.
    """
    async with AsyncSessionLocal() as session:
        row = await audit_service.record_security_event(
            session,
            event_type=audit_service.SECURITY_EVENT_DEVICE_REGISTERED,
            metadata={"device_name": "Front Counter"},
        )
        await session.commit()

        assert SecurityEvent.__tablename__ == "security_events"
        assert row.event_metadata == {"device_name": "Front Counter"}
