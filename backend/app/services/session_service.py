"""Server-side sessions.

A session is an opaque random token. The client gets the raw token once,
in an `HttpOnly` cookie; the server keeps only its SHA-256 hash and
compares hashes on every request. A database dump therefore hands over no
live session.

Both timeouts are enforced **server-side**, against the row, not by a
cookie lifetime. A cookie expiry is a hint to the browser; the row is the
truth:

- the **idle timeout** is measured from `last_seen_at`,
- the **absolute timeout** is measured from `expires_at`.

`last_seen_at` is refreshed at most once every `SESSION_TOUCH_INTERVAL_SEC`
seconds, so a busy session does not write on every request.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, TypedDict, cast

from sqlalchemy import delete, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import security_settings
from app.core.crypto import hash_token, mint_token
from app.models.staff_sessions import StaffSession

# The revocation reasons (data-dictionary §4.6).
REVOKED_LOGOUT = "logout"
REVOKED_ROLE_CHANGE = "role_change"
REVOKED_PASSWORD_CHANGE = "password_change"  # noqa: S105 — a reason, not a password
REVOKED_DISABLED = "disabled"
REVOKED_ADMIN = "admin_revoked"


class SessionExpiredError(Exception):
    """The session is past its idle or absolute timeout."""


class SessionRevokedError(Exception):
    """The session was revoked before it expired."""


def _now() -> datetime:
    return datetime.now(UTC)


class SessionCookieSettings(TypedDict):
    """The cookie attributes for the session cookie.

    A `TypedDict` rather than a plain dict so that `**` unpacking into
    `Response.set_cookie` keeps the parameter types — mypy checks the
    call against `set_cookie`'s own signature.
    """

    key: str
    httponly: bool
    secure: bool
    samesite: Literal["lax", "strict", "none"]
    path: str


def session_cookie_settings() -> SessionCookieSettings:
    """The cookie attributes for the session cookie.

    `HttpOnly` so that script cannot read the session, `SameSite` from the
    settings so that a cross-site request cannot carry it, and `Secure`
    forced on in production.
    """
    return SessionCookieSettings(
        key=security_settings.SESSION_COOKIE_NAME,
        httponly=True,
        secure=security_settings.SESSION_COOKIE_SECURE,
        samesite=security_settings.SESSION_COOKIE_SAMESITE,
        path=security_settings.SESSION_COOKIE_PATH,
    )


async def create_session(
    session: AsyncSession,
    *,
    staff_member_id: uuid.UUID,
    ip_address: str | None = None,
    user_agent: str | None = None,
    device_id: uuid.UUID | None = None,
    rotated_from_id: uuid.UUID | None = None,
) -> tuple[StaffSession, str]:
    """Create a session and return it with its raw token.

    The raw token is returned **once**. Only its hash is stored.
    """
    now = _now()
    token = mint_token()

    row = StaffSession(
        staff_member_id=staff_member_id,
        token_hash=hash_token(token),
        issued_at=now,
        last_seen_at=now,
        expires_at=now
        + timedelta(minutes=security_settings.SESSION_ABSOLUTE_TIMEOUT_MIN),
        rotated_from_id=rotated_from_id,
        ip_address=ip_address,
        user_agent=user_agent,
        device_id=device_id,
    )
    session.add(row)
    await session.flush()
    return row, token


async def get_session_by_id(
    session: AsyncSession, session_id: uuid.UUID
) -> StaffSession | None:
    """One session row by its id.

    The row is returned whether or not it is live — the caller decides
    what a revoked row means for what it is doing.
    """
    result = await session.execute(
        select(StaffSession).where(StaffSession.id == session_id)
    )
    return result.scalar_one_or_none()


async def resolve_session(session: AsyncSession, token: str) -> StaffSession | None:
    """Find the live session for a raw token.

    Returns `None` when there is no such session, when it has expired, or
    when it has been revoked. The caller distinguishes the two cases by
    looking the row up itself when it needs to.
    """
    now = _now()
    result = await session.execute(
        select(StaffSession).where(StaffSession.token_hash == hash_token(token))
    )
    row = result.scalar_one_or_none()
    if row is None:
        return None

    if row.revoked_at is not None:
        raise SessionRevokedError("The session has been revoked.")

    idle_deadline = row.last_seen_at + timedelta(
        minutes=security_settings.SESSION_IDLE_TIMEOUT_MIN
    )
    if now >= row.expires_at or now >= idle_deadline:
        raise SessionExpiredError("The session has expired.")

    return row


async def touch_session(session: AsyncSession, row: StaffSession) -> bool:
    """Refresh `last_seen_at`, at most once per touch interval.

    Returns whether the row was written. Skipping the write keeps a busy
    session from turning every request into a database update.
    """
    now = _now()
    interval = timedelta(seconds=security_settings.SESSION_TOUCH_INTERVAL_SEC)
    if now - row.last_seen_at < interval:
        return False

    row.last_seen_at = now
    await session.flush()
    return True


async def revoke_session(
    session: AsyncSession,
    row: StaffSession,
    reason: str,
) -> None:
    """Revoke one session, keeping the row as evidence."""
    row.revoked_at = _now()
    row.revoked_reason = reason
    await session.flush()


async def revoke_all_for_member(
    session: AsyncSession,
    staff_member_id: uuid.UUID,
    reason: str,
    *,
    exclude_session_id: uuid.UUID | None = None,
) -> int:
    """Revoke every live session a member holds.

    Used when their role changes, when they are disabled, and when they
    change their password (api-contracts §2.8, §2.9).
    """
    now = _now()
    conditions = [
        StaffSession.staff_member_id == staff_member_id,
        StaffSession.revoked_at.is_(None),
    ]
    if exclude_session_id is not None:
        conditions.append(StaffSession.id != exclude_session_id)

    result = await session.execute(
        update(StaffSession)
        .where(*conditions)
        .values(revoked_at=now, revoked_reason=reason)
    )
    return int(cast("CursorResult[Any]", result).rowcount or 0)


async def delete_session(session: AsyncSession, row: StaffSession) -> None:
    """Delete a session row outright.

    **Logout deletes the row.** Clearing a cookie is not logout — the row
    has to go, or the token would stay valid until it expired
    (api-contracts §2.2).
    """
    await session.execute(delete(StaffSession).where(StaffSession.id == row.id))
    await session.flush()


async def purge_expired(session: AsyncSession) -> int:
    """Delete sessions that are past their absolute expiry.

    The cleanup worker runs this; the index on `expires_at` exists for it.
    """
    result = await session.execute(
        delete(StaffSession).where(StaffSession.expires_at < _now())
    )
    return int(cast("CursorResult[Any]", result).rowcount or 0)
