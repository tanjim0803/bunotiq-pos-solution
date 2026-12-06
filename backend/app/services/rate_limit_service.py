"""Login rate limiting.

Five failed attempts for one identifier, then a fifteen-minute lockout
(`LOGIN_MAX_ATTEMPTS` and `LOGIN_LOCKOUT_MINUTES`).

The lockout is a **backoff, not a permanent lockout**. A local
installation with no email server must not be lockable by someone guessing
a password — the owner would be locked out of their own pharmacy with no
way back in (data-dictionary §4.7).

Every attempt, successful or not, is written to `login_attempts`. The row
is **committed before** the error is raised: if the transaction rolled
back with the error, the count would never grow and the lock would never
engage.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import security_settings
from app.models.login_attempts import LoginAttempt

# The outcomes recorded in `login_attempts` (data-dictionary §4.7).
OUTCOME_SUCCESS = "success"
OUTCOME_INVALID_CREDENTIALS = "invalid_credentials"
OUTCOME_LOCKED = "locked"
OUTCOME_UNKNOWN_USER = "unknown_user"
OUTCOME_TWO_FACTOR_REQUIRED = "two_factor_required"
OUTCOME_INACTIVE = "inactive"


def _now() -> datetime:
    return datetime.now(UTC)


async def count_recent_failures(session: AsyncSession, identifier: str) -> int:
    """How many failures the identifier has made inside the window.

    Only failures count. A successful login does not clear the count
    outright — the window slides, which is what stops an attacker from
    alternating a guess with a correct login.
    """
    window_start = _now() - timedelta(minutes=security_settings.LOGIN_LOCKOUT_MINUTES)

    result = await session.execute(
        select(func.count())
        .select_from(LoginAttempt)
        .where(
            LoginAttempt.identifier == identifier,
            LoginAttempt.outcome != OUTCOME_SUCCESS,
            LoginAttempt.attempted_at >= window_start,
        )
    )
    return int(result.scalar_one())


async def is_locked_out(session: AsyncSession, identifier: str) -> bool:
    """Whether the identifier is currently locked out."""
    failures = await count_recent_failures(session, identifier)
    return failures >= security_settings.LOGIN_MAX_ATTEMPTS


async def record_attempt(
    session: AsyncSession,
    *,
    identifier: str,
    outcome: str,
    staff_member_id: object | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    device_id: object | None = None,
) -> LoginAttempt:
    """Record one login attempt.

    The caller commits. For a failed attempt the commit must happen
    **before** the error is raised, or the attempt is rolled back with it
    and the lockout never engages.
    """
    attempt = LoginAttempt(
        staff_member_id=staff_member_id,
        identifier=identifier,
        outcome=outcome,
        ip_address=ip_address,
        user_agent=user_agent,
        device_id=device_id,
        attempted_at=_now(),
    )
    session.add(attempt)
    await session.flush()
    return attempt
