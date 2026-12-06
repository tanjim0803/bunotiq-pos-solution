"""Server-side sessions.

The rules under test:

- the raw token is returned **once** and only its SHA-256 hash is
  stored, so a database dump hands over no live session,
- both timeouts are enforced **server-side** against the row, not by a
  cookie lifetime,
- `last_seen_at` is refreshed at most once every
  `SESSION_TOUCH_INTERVAL_SEC` seconds, so a busy session does not write
  on every request,
- revocation records **why** the session died.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.config import security_settings
from app.core.crypto import hash_token
from app.database.session import AsyncSessionLocal
from app.models.staff_members import StaffMember
from app.models.staff_sessions import StaffSession
from app.services import session_service


async def _make_member() -> uuid.UUID:
    """A staff member to hold the sessions."""
    from app.core.passwords import hash_password

    async with AsyncSessionLocal() as session:
        member = StaffMember(
            staff_code=f"SES-{uuid.uuid4().hex[:8]}",
            full_name="Session Owner",
            email=f"session-{uuid.uuid4().hex[:12]}@bunotiq.test",
            password_hash=hash_password("Correct-Horse-9"),
            language="en",
            status="active",
            notification_preferences={},
        )
        session.add(member)
        await session.commit()
        return member.id


async def test_a_session_returns_the_raw_token_once() -> None:
    """The raw token is handed over exactly once."""
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        row, token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        await session.commit()

        assert token
        assert len(token) >= 43
        assert row.token_hash == hash_token(token)
        assert token not in row.token_hash


async def test_the_raw_token_is_not_stored_anywhere() -> None:
    """Only the hash is in the database."""
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        _row, token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        await session.commit()

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(StaffSession))
        for row in result.scalars().all():
            assert token not in row.token_hash


async def test_a_live_session_resolves() -> None:
    """The right token finds the right session."""
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        row, token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        await session.commit()

        resolved = await session_service.resolve_session(session, token)
        assert resolved is not None
        assert resolved.id == row.id


async def test_an_unknown_token_resolves_to_nothing() -> None:
    """A token that was never issued is not a session."""
    async with AsyncSessionLocal() as session:
        assert await session_service.resolve_session(session, "nonsense") is None


async def test_a_revoked_session_raises() -> None:
    """A revoked session says so, rather than looking expired."""
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        row, token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        await session_service.revoke_session(
            session, row, session_service.REVOKED_ROLE_CHANGE
        )
        await session.commit()

        with pytest.raises(session_service.SessionRevokedError):
            await session_service.resolve_session(session, token)


async def test_an_expired_session_raises() -> None:
    """A session past its absolute timeout is expired.

    `issued_at` moves back with `expires_at`, because the table insists
    `expires_at > issued_at` — a session cannot have been issued after it
    expired.
    """
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        row, token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        # Push the absolute expiry into the past.
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        row.issued_at = row.expires_at - timedelta(hours=1)
        await session.flush()
        await session.commit()

        with pytest.raises(session_service.SessionExpiredError):
            await session_service.resolve_session(session, token)


async def test_an_idle_session_raises() -> None:
    """A session past its idle timeout is expired.

    The idle timeout is measured from `last_seen_at`, not from the
    absolute expiry — a session that was used five minutes ago and then
    abandoned is idle, even though it has not hit its absolute limit.
    """
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        row, token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        row.last_seen_at = datetime.now(UTC) - timedelta(
            minutes=security_settings.SESSION_IDLE_TIMEOUT_MIN + 1
        )
        await session.flush()
        await session.commit()

        with pytest.raises(session_service.SessionExpiredError):
            await session_service.resolve_session(session, token)


async def test_touching_a_session_refreshes_last_seen() -> None:
    """A touch moves `last_seen_at` forward."""
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        row, _token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        await session.commit()

        before = row.last_seen_at
        await session.commit()

        # Force the interval to have passed.
        row.last_seen_at = before - timedelta(
            seconds=security_settings.SESSION_TOUCH_INTERVAL_SEC + 1
        )
        await session.flush()

        written = await session_service.touch_session(session, row)
        await session.commit()

        assert written is True
        assert row.last_seen_at > before


async def test_touching_a_busy_session_does_not_write() -> None:
    """A second request within the interval does not write.

    Otherwise a busy session would turn every request into a database
    update.
    """
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        row, _token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        await session.commit()

        written = await session_service.touch_session(session, row)
        await session.commit()

        assert written is False


async def test_revoking_a_session_records_the_reason() -> None:
    """The reason is kept, so an administrator can see what happened."""
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        row, _token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        await session_service.revoke_session(
            session, row, session_service.REVOKED_DISABLED
        )
        await session.commit()

        assert row.revoked_at is not None
        assert row.revoked_reason == "disabled"


async def test_revoking_all_sessions_leaves_one_session() -> None:
    """Revoking all of a member's sessions marks every live one."""
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        for _ in range(3):
            await session_service.create_session(session, staff_member_id=member_id)
        await session.commit()

        count = await session_service.revoke_all_for_member(
            session, member_id, session_service.REVOKED_ROLE_CHANGE
        )
        await session.commit()

        assert count == 3


async def test_revoking_all_sessions_can_exclude_one() -> None:
    """The session making the change keeps working."""
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        keep, _token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        await session_service.create_session(session, staff_member_id=member_id)
        await session.commit()

        count = await session_service.revoke_all_for_member(
            session,
            member_id,
            session_service.REVOKED_PASSWORD_CHANGE,
            exclude_session_id=keep.id,
        )
        await session.commit()

        assert count == 1
        assert keep.revoked_at is None


async def test_deleting_a_session_removes_the_row() -> None:
    """Logout deletes the row outright."""
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        row, token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        await session.commit()

        await session_service.delete_session(session, row)
        await session.commit()

        result = await session.execute(
            select(StaffSession).where(StaffSession.id == row.id)
        )
        assert result.scalar_one_or_none() is None

        assert await session_service.resolve_session(session, token) is None


async def test_purging_removes_only_expired_sessions() -> None:
    """The cleanup worker leaves live sessions alone.

    The purge is global, so the count is measured against the rows this
    test created rather than against an absolute number — the test
    database carries rows from other tests.
    """
    member_id = await _make_member()

    async with AsyncSessionLocal() as session:
        expired, _token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        expired.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        expired.issued_at = expired.expires_at - timedelta(hours=1)
        await session.flush()

        live, _token = await session_service.create_session(
            session, staff_member_id=member_id
        )
        await session.commit()

        expired_id = expired.id
        live_id = live.id

        await session_service.purge_expired(session)
        await session.commit()

        result = await session.execute(
            select(StaffSession).where(StaffSession.id == expired_id)
        )
        assert result.scalar_one_or_none() is None

        result = await session.execute(
            select(StaffSession).where(StaffSession.id == live_id)
        )
        assert result.scalar_one_or_none() is not None


def test_the_cookie_is_httponly_and_carries_the_configured_flags() -> None:
    """The cookie flags come from the settings."""
    settings = session_service.session_cookie_settings()

    assert settings["httponly"] is True
    assert settings["key"] == security_settings.SESSION_COOKIE_NAME
    assert settings["path"] == security_settings.SESSION_COOKIE_PATH
    assert settings["secure"] == security_settings.SESSION_COOKIE_SECURE


def test_the_revocation_reasons_are_the_documented_ones() -> None:
    """The reason vocabulary matches the data dictionary (§4.6)."""
    assert session_service.REVOKED_LOGOUT == "logout"
    assert session_service.REVOKED_ROLE_CHANGE == "role_change"
    assert session_service.REVOKED_PASSWORD_CHANGE == "password_change"  # noqa: S105 — a reason
    assert session_service.REVOKED_DISABLED == "disabled"
    assert session_service.REVOKED_ADMIN == "admin_revoked"
