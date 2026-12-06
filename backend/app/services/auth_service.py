"""Login, logout, password change and password reset.

The rules that matter here:

- **The login failure is indistinguishable.** A wrong password and an
  unknown identifier produce byte-identical bodies, so the endpoint cannot
  be used to enumerate accounts (api-contracts §2.1).
- **The attempt row is committed before the error is raised.** If the
  transaction rolled back with the error, the failure count would never
  grow and the lockout would never engage.
- **The session token never appears in a response body.** It goes into an
  `HttpOnly` cookie and nowhere else.
- **The lockout is a backoff, not a permanent lockout.** A local install
  with no mail server must not be lockable by someone guessing a password.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import security_settings
from app.core.crypto import hash_secret, mint_token
from app.core.errors import ApiError
from app.core.passwords import (
    hash_password,
    validate_password_strength,
    verify_password,
)
from app.models.staff_members import StaffMember
from app.models.staff_password_resets import StaffPasswordReset
from app.models.staff_sessions import StaffSession
from app.services import (
    permission_service,
    rate_limit_service,
    session_service,
    staff_service,
    two_factor_service,
)

# The message every failed login returns. One string, so the response cannot
# vary with the reason.
INVALID_CREDENTIALS_MESSAGE = "The identifier or password is incorrect."


def _now() -> datetime:
    return datetime.now(UTC)


async def _commit(session: AsyncSession) -> None:
    """Commit the current transaction.

    Services never commit on their own — the router's session dependency
    owns the transaction boundary. This helper exists for the one place
    that must commit *early*: a failed login attempt has to be durable
    before the error propagates.
    """
    await session.commit()


async def authenticate(
    session: AsyncSession,
    *,
    identifier: str,
    password: str,
    totp_code: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    device_id: uuid.UUID | None = None,
) -> tuple[StaffMember, StaffSession, str]:
    """Authenticate a member and open a session.

    Returns the member, the session row and the **raw** session token. The
    raw token goes into the `HttpOnly` cookie and is never logged.

    Raises `auth.invalid_credentials` for a wrong password *and* for an
    unknown identifier, with the same message, so the endpoint cannot be
    used to find out which accounts exist.
    """
    normalised = identifier.strip().lower()

    if await rate_limit_service.is_locked_out(session, normalised):
        # The attempt is recorded, but the lockout itself is what we
        # report — a 429 says "too many tries", not "wrong password".
        await rate_limit_service.record_attempt(
            session,
            identifier=normalised,
            outcome=rate_limit_service.OUTCOME_LOCKED,
            ip_address=ip_address,
            user_agent=user_agent,
            device_id=device_id,
        )
        await _commit(session)
        raise ApiError(
            "auth.rate_limited",
            "Too many login attempts. Try again later.",
        )

    member = await staff_service.find_by_identifier(session, normalised)

    if member is None:
        await rate_limit_service.record_attempt(
            session,
            identifier=normalised,
            outcome=rate_limit_service.OUTCOME_UNKNOWN_USER,
            ip_address=ip_address,
            user_agent=user_agent,
            device_id=device_id,
        )
        await _commit(session)
        raise ApiError("auth.invalid_credentials", INVALID_CREDENTIALS_MESSAGE)

    if member.status == staff_service.STATUS_DISABLED:
        await rate_limit_service.record_attempt(
            session,
            identifier=normalised,
            outcome=rate_limit_service.OUTCOME_INACTIVE,
            staff_member_id=member.id,
            ip_address=ip_address,
            user_agent=user_agent,
            device_id=device_id,
        )
        await _commit(session)
        raise ApiError(
            "auth.account_disabled",
            "This account is disabled. Contact the owner.",
        )

    if member.status == staff_service.STATUS_INACTIVE:
        await rate_limit_service.record_attempt(
            session,
            identifier=normalised,
            outcome=rate_limit_service.OUTCOME_INACTIVE,
            staff_member_id=member.id,
            ip_address=ip_address,
            user_agent=user_agent,
            device_id=device_id,
        )
        await _commit(session)
        raise ApiError(
            "auth.account_inactive",
            "This account is inactive. Contact the owner.",
        )

    if not verify_password(member.password_hash, password):
        await rate_limit_service.record_attempt(
            session,
            identifier=normalised,
            outcome=rate_limit_service.OUTCOME_INVALID_CREDENTIALS,
            staff_member_id=member.id,
            ip_address=ip_address,
            user_agent=user_agent,
            device_id=device_id,
        )
        await _commit(session)
        raise ApiError("auth.invalid_credentials", INVALID_CREDENTIALS_MESSAGE)

    # The password is right. From here on, the failures are distinguishable
    # because the caller has already proven they know the password.
    if member.two_factor_enabled:
        if not totp_code:
            await rate_limit_service.record_attempt(
                session,
                identifier=normalised,
                outcome=rate_limit_service.OUTCOME_TWO_FACTOR_REQUIRED,
                staff_member_id=member.id,
                ip_address=ip_address,
                user_agent=user_agent,
                device_id=device_id,
            )
            await _commit(session)
            raise ApiError(
                "auth.two_factor_required",
                "A two-factor code is required.",
            )

        if not await two_factor_service.check_code(
            session, staff_member_id=member.id, code=totp_code
        ):
            await rate_limit_service.record_attempt(
                session,
                identifier=normalised,
                outcome=rate_limit_service.OUTCOME_INVALID_CREDENTIALS,
                staff_member_id=member.id,
                ip_address=ip_address,
                user_agent=user_agent,
                device_id=device_id,
            )
            await _commit(session)
            raise ApiError(
                "auth.two_factor_invalid",
                "The two-factor code is not valid.",
            )

    session_row, raw_token = await session_service.create_session(
        session,
        staff_member_id=member.id,
        ip_address=ip_address,
        user_agent=user_agent,
        device_id=device_id,
    )

    member.last_login_at = _now()
    await session.flush()

    await rate_limit_service.record_attempt(
        session,
        identifier=normalised,
        outcome=rate_limit_service.OUTCOME_SUCCESS,
        staff_member_id=member.id,
        ip_address=ip_address,
        user_agent=user_agent,
        device_id=device_id,
    )

    return member, session_row, raw_token


async def change_own_password(
    session: AsyncSession,
    *,
    staff_member_id: uuid.UUID,
    current_password: str,
    new_password: str,
    exclude_session_id: uuid.UUID | None = None,
) -> None:
    """Change a member's own password.

    Every **other** session is revoked, so a stolen session dies with the
    password change. The session making the change keeps working.
    """
    member = await staff_service.get_staff_member(session, staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    if not verify_password(member.password_hash, current_password):
        raise ApiError(
            "auth.invalid_credentials",
            "The current password is incorrect.",
        )

    if current_password == new_password:
        raise ApiError(
            "auth.password_mismatch",
            "The new password must differ from the current one.",
        )

    violations = validate_password_strength(new_password)
    if violations:
        raise ApiError(
            "auth.password_weak",
            "The password does not meet the password policy.",
            params={"violations": violations},
        )

    member.password_hash = hash_password(new_password)
    member.password_changed_at = _now()
    member.must_change_password = False
    await session.flush()

    await session_service.revoke_all_for_member(
        session,
        staff_member_id,
        session_service.REVOKED_PASSWORD_CHANGE,
        exclude_session_id=exclude_session_id,
    )


async def request_password_reset(
    session: AsyncSession,
    *,
    identifier: str,
) -> tuple[StaffMember | None, str | None]:
    """Mint a password-reset token.

    Returns the member and the **raw** token, or `(None, None)` when the
    identifier is unknown. The caller must not tell the two apart — there
    is no SMTP in v1, so `POST /auth/password/forgot` always answers `200`
    and the token is collected through the CLI
    (api-contracts §2.4).
    """
    normalised = identifier.strip().lower()
    member = await staff_service.find_by_identifier(session, normalised)
    if member is None or member.status == staff_service.STATUS_DISABLED:
        return None, None

    raw_token = mint_token()
    reset = StaffPasswordReset(
        staff_member_id=member.id,
        token_hash=hash_secret(raw_token),
        expires_at=_now() + timedelta(minutes=security_settings.PASSWORD_RESET_TTL_MIN),
    )
    session.add(reset)
    await session.flush()
    return member, raw_token


async def reset_password(
    session: AsyncSession,
    *,
    token: str,
    new_password: str,
) -> StaffMember:
    """Spend a reset token and set a new password.

    The token is single-use and expires after
    `PASSWORD_RESET_TTL_MIN`. Every session the member holds is revoked,
    so a reset locks out whoever prompted it.
    """
    result = await session.execute(
        select(StaffPasswordReset).where(
            StaffPasswordReset.token_hash == hash_secret(token)
        )
    )
    reset = result.scalar_one_or_none()

    if reset is None or reset.used_at is not None or reset.expires_at <= _now():
        raise ApiError(
            "validation.failed",
            "The reset token is not valid or has expired.",
        )

    member = await staff_service.get_staff_member(session, reset.staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    violations = validate_password_strength(new_password)
    if violations:
        raise ApiError(
            "auth.password_weak",
            "The password does not meet the password policy.",
            params={"violations": violations},
        )

    member.password_hash = hash_password(new_password)
    member.password_changed_at = _now()
    member.must_change_password = True
    reset.used_at = _now()
    await session.flush()

    await session_service.revoke_all_for_member(
        session,
        member.id,
        session_service.REVOKED_PASSWORD_CHANGE,
    )

    return member


async def load_session_actor(
    session: AsyncSession,
    staff_member_id: uuid.UUID,
) -> tuple[StaffMember, tuple[str, ...], frozenset[str]]:
    """The member, their role keys and their effective permissions.

    The permission set is resolved **per request**, never cached in the
    session row, so a role-permission toggle takes effect on the next
    request (F-83).
    """
    member = await staff_service.get_staff_member(session, staff_member_id)
    if member is None:
        raise ApiError("auth.session_expired", "The session is no longer valid.")

    role_keys = await permission_service.effective_role_keys(session, staff_member_id)
    permissions = await permission_service.effective_permissions(
        session, staff_member_id
    )
    permissions = permission_service.with_owner_bypass(
        permissions, is_owner=member.is_owner
    )
    return member, role_keys, permissions
