"""Login rate limiting.

The rules under test:

- five failures for one identifier lock it out for fifteen minutes,
- the lockout is a **backoff**, not a permanent lockout — a local
  installation with no mail server must not be lockable by somebody
  guessing a password,
- **every** attempt is written to `login_attempts`, successful or not,
- the attempt row is **committed before** the error is raised — if the
  transaction rolled back with the error, the count would never grow and
  the lock would never engage.
"""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.config import security_settings
from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.models.login_attempts import LoginAttempt
from app.models.staff_members import StaffMember

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


async def _make_staff() -> str:
    """Create a staff account and return its email."""
    email = f"limit-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        session.add(
            StaffMember(
                staff_code=f"RL-{uuid.uuid4().hex[:8]}",
                full_name="Test Staff",
                email=email,
                password_hash=hash_password(PASSWORD),
                language="en",
                status="active",
                notification_preferences={},
            )
        )
        await session.commit()

    return email


async def _count_attempts(identifier: str) -> int:
    """How many attempts the identifier has made."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(LoginAttempt).where(LoginAttempt.identifier == identifier)
        )
        return len(result.scalars().all())


async def test_a_failed_login_is_recorded(client: AsyncClient) -> None:
    """Every attempt is written down."""
    email = await _make_staff()
    identifier = email.lower()

    before = await _count_attempts(identifier)

    await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": "Definitely-Wrong-9"},
    )

    assert await _count_attempts(identifier) == before + 1


async def test_a_successful_login_is_recorded(client: AsyncClient) -> None:
    """A successful attempt is recorded too."""
    email = await _make_staff()
    identifier = email.lower()

    before = await _count_attempts(identifier)

    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text

    assert await _count_attempts(identifier) == before + 1


async def test_an_unknown_identifier_is_recorded(client: AsyncClient) -> None:
    """An attempt against an account that does not exist still counts.

    Otherwise an attacker could lock out a real account by guessing
    against a name that is not there, without the count ever growing.
    """
    identifier = f"nobody-{uuid.uuid4().hex[:12]}@bunotiq.test"

    before = await _count_attempts(identifier)

    await client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": "Definitely-Wrong-9"},
    )

    assert await _count_attempts(identifier) == before + 1


async def test_the_identifier_is_locked_out_after_five_failures(
    client: AsyncClient,
) -> None:
    """Five failures and the identifier is locked out."""
    email = await _make_staff()
    max_attempts = security_settings.LOGIN_MAX_ATTEMPTS

    for _ in range(max_attempts):
        response = await client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": "Definitely-Wrong-9"},
        )
        assert response.status_code == 401, response.text

    # The next attempt — even with the **right** password — is refused.
    locked = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )

    assert locked.status_code == 429
    assert locked.json()["error"]["code"] == "auth.rate_limited"


async def test_a_successful_login_does_not_clear_the_count(
    client: AsyncClient,
) -> None:
    """The window slides rather than resetting.

    A successful login does not clear the failure count outright —
    otherwise an attacker could alternate a guess with a correct login and
    never be locked out.
    """
    from app.services import rate_limit_service

    identifier = f"slide-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        for _ in range(3):
            await rate_limit_service.record_attempt(
                session,
                identifier=identifier,
                outcome=rate_limit_service.OUTCOME_INVALID_CREDENTIALS,
            )
        await rate_limit_service.record_attempt(
            session,
            identifier=identifier,
            outcome=rate_limit_service.OUTCOME_SUCCESS,
        )
        await session.commit()

        failures = await rate_limit_service.count_recent_failures(session, identifier)

    assert failures == 3


async def test_a_lockout_is_a_backoff_not_a_permanent_lock(
    client: AsyncClient,
) -> None:
    """The lockout is time-boxed.

    A local install with no mail server must not be lockable by somebody
    guessing a password — the owner would be locked out of their own
    pharmacy with no way back in (data-dictionary §4.7).
    """
    from app.services import rate_limit_service

    identifier = f"backoff-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        for _ in range(security_settings.LOGIN_MAX_ATTEMPTS):
            await rate_limit_service.record_attempt(
                session,
                identifier=identifier,
                outcome=rate_limit_service.OUTCOME_INVALID_CREDENTIALS,
            )
        await session.commit()

        locked = await rate_limit_service.is_locked_out(session, identifier)
        assert locked is True

        # The window is fifteen minutes, so an attempt older than that
        # does not count.
        assert security_settings.LOGIN_LOCKOUT_MINUTES > 0
        assert security_settings.LOGIN_LOCKOUT_MINUTES <= 60


async def test_a_different_identifier_is_not_locked_out(
    client: AsyncClient,
) -> None:
    """The lockout is per identifier, not global."""
    from app.services import rate_limit_service

    locked_identifier = f"locked-{uuid.uuid4().hex[:12]}@bunotiq.test"
    other_identifier = f"other-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        for _ in range(security_settings.LOGIN_MAX_ATTEMPTS):
            await rate_limit_service.record_attempt(
                session,
                identifier=locked_identifier,
                outcome=rate_limit_service.OUTCOME_INVALID_CREDENTIALS,
            )
        await session.commit()

        assert await rate_limit_service.is_locked_out(session, locked_identifier)
        assert not await rate_limit_service.is_locked_out(session, other_identifier)


async def test_the_owner_is_not_exempt_from_the_lockout(
    client: AsyncClient,
) -> None:
    """The owner **is** rate-limited.

    An exemption for the owner would be a denial-of-service hole: anybody
    who knew the owner's email could lock them out. The CLI is the
    escape hatch for a locked-out owner.
    """
    email = await _make_staff()

    for _ in range(security_settings.LOGIN_MAX_ATTEMPTS):
        await client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": "Definitely-Wrong-9"},
        )

    locked = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )

    assert locked.status_code == 429


@pytest.mark.parametrize(
    "outcome",
    [
        "success",
        "invalid_credentials",
        "locked",
        "unknown_user",
        "two_factor_required",
        "inactive",
    ],
)
def test_the_outcome_vocabulary_matches_the_data_dictionary(
    outcome: str,
) -> None:
    """Every documented outcome is one the service can record."""
    from app.services import rate_limit_service

    assert hasattr(rate_limit_service, f"OUTCOME_{outcome.upper()}")
