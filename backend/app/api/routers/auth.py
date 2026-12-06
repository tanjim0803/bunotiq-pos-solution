"""Authentication endpoints.

The contract (api-contracts §2):

| Method | Path                   | Guard                                   |
|--------|------------------------|-----------------------------------------|
| POST   | `/auth/login`           | public, rate-limited                    |
| POST   | `/auth/logout`          | authenticated → 204, **deletes** the row |
| GET    | `/auth/session`         | authenticated                           |
| POST   | `/auth/password/forgot` | public, always 200                      |
| POST   | `/auth/password/reset`  | public + a valid token                  |
| POST   | `/auth/2fa/enrol`       | authenticated                           |
| POST   | `/auth/2fa/verify`      | authenticated                           |
| POST   | `/auth/2fa/disable`     | authenticated + the current password    |

The session token is set as an `HttpOnly` cookie and appears in **no**
response body. The CSRF token is issued at login and echoed back on every
mutating request.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response, status

from app.config import security_settings
from app.core.crypto import generate_csrf_token
from app.core.errors import ApiError
from app.core.logging import get_logger
from app.core.passwords import verify_password
from app.database.session import SessionDep
from app.dependencies.auth import (
    AuthContext,
    CurrentUser,
    require_csrf,
)
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    PasswordForgotRequest,
    PasswordForgotResponse,
    PasswordResetRequest,
    SessionInfo,
    TwoFactorDisableRequest,
    TwoFactorEnrolResponse,
    TwoFactorVerifyRequest,
)
from app.services import (
    audit_service,
    auth_service,
    session_service,
    staff_service,
    two_factor_service,
)

router = APIRouter(prefix="/auth", tags=["auth"])
log = get_logger("bunotiq.auth")

# The response for a login that succeeds.
_SESSION_COOKIE_MAX_AGE = security_settings.SESSION_ABSOLUTE_TIMEOUT_MIN * 60


def _set_session_cookie(response: Response, token: str) -> None:
    """Put the raw session token in the `HttpOnly` cookie."""
    response.set_cookie(
        value=token,
        max_age=_SESSION_COOKIE_MAX_AGE,
        **session_service.session_cookie_settings(),
    )


def _set_csrf_cookie(response: Response, csrf_token: str) -> None:
    """Put the CSRF token in a **readable** cookie.

    It is deliberately not `HttpOnly`: the frontend has to read it to put
    it in the `X-CSRF-Token` header. It is not a credential on its own —
    without the session cookie it grants nothing.
    """
    response.set_cookie(
        value=csrf_token,
        max_age=_SESSION_COOKIE_MAX_AGE,
        key=security_settings.CSRF_COOKIE_NAME,
        httponly=False,
        secure=security_settings.SESSION_COOKIE_SECURE,
        samesite=security_settings.CSRF_COOKIE_SAMESITE,
        path=security_settings.SESSION_COOKIE_PATH,
    )


def _client_ip(request: Request) -> str | None:
    """The caller's IP address, if the socket has one."""
    client = request.client
    return client.host if client else None


def _session_body(
    user: AuthContext, session_expires_at: Any, csrf_token: str
) -> dict[str, Any]:
    """The shared body for `/auth/login` and `/auth/session`."""
    return {
        "staff_member_id": str(user.staff_member_id),
        "full_name": user.full_name,
        "email": user.email,
        "language": user.language,
        "is_owner": user.is_owner,
        "role_keys": list(user.role_keys),
        "permissions": sorted(user.permissions),
        "session_expires_at": session_expires_at,
        "csrf_token": csrf_token,
        "must_change_password": user.must_change_password,
    }


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Sign in",
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: SessionDep,
) -> dict[str, Any]:
    """Sign in and open a session.

    A wrong password and an unknown identifier produce **byte-identical**
    bodies, so the endpoint cannot be used to find out which accounts
    exist.
    """
    ip_address = _client_ip(request)
    user_agent = request.headers.get("user-agent")

    member, session_row, raw_token = await auth_service.authenticate(
        session,
        identifier=payload.identifier,
        password=payload.password,
        totp_code=payload.totp_code,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    from app.services import permission_service

    role_keys = await permission_service.effective_role_keys(session, member.id)
    permissions = permission_service.with_owner_bypass(
        await permission_service.effective_permissions(session, member.id),
        is_owner=member.is_owner,
    )

    await audit_service.record_security_event(
        session,
        event_type=audit_service.SECURITY_EVENT_LOGIN_SUCCESS,
        staff_member_id=member.id,
        actor_id=member.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    await audit_service.record_audit(
        session,
        action="auth.login",
        entity_type="staff_member",
        entity_id=member.id,
        actor_id=member.id,
    )
    await session.commit()

    csrf_token = generate_csrf_token()
    _set_session_cookie(response, raw_token)
    _set_csrf_cookie(response, csrf_token)

    return _session_body(
        AuthContext(
            staff_member_id=member.id,
            full_name=member.full_name,
            email=member.email,
            language=member.language,
            is_owner=member.is_owner,
            role_keys=role_keys,
            permissions=frozenset(permissions),
            session_id=session_row.id,
            must_change_password=member.must_change_password,
        ),
        session_row.expires_at,
        csrf_token,
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sign out",
)
async def logout(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> Response:
    """Sign out.

    **The session row is deleted**, not merely marked revoked: clearing a
    cookie is not logout, and the row has to go or the token would stay
    valid until it expired (api-contracts §2.2).
    """
    token = request.cookies.get(security_settings.SESSION_COOKIE_NAME)
    session_row = None
    if token:
        try:
            session_row = await session_service.resolve_session(session, token)
        except session_service.SessionExpiredError, session_service.SessionRevokedError:
            session_row = None

    if session_row is not None:
        await session_service.delete_session(session, session_row)

    await audit_service.record_security_event(
        session,
        event_type=audit_service.SECURITY_EVENT_LOGOUT,
        staff_member_id=user.staff_member_id,
        actor_id=user.staff_member_id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        security_settings.SESSION_COOKIE_NAME,
        path=security_settings.SESSION_COOKIE_PATH,
    )
    response.delete_cookie(
        security_settings.CSRF_COOKIE_NAME,
        path=security_settings.SESSION_COOKIE_PATH,
    )
    return response


@router.get(
    "/session",
    response_model=SessionInfo,
    summary="The current session",
)
async def current_session(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    """Who the caller is and what they may do.

    The permission list is the effective set for this request. It is the
    frontend's hint for what to show; the server re-checks every request
    regardless.
    """
    token = request.cookies.get(security_settings.SESSION_COOKIE_NAME)
    session_row = None
    if token:
        try:
            session_row = await session_service.resolve_session(session, token)
        except session_service.SessionExpiredError, session_service.SessionRevokedError:
            session_row = None

    csrf_token = request.cookies.get(security_settings.CSRF_COOKIE_NAME)
    if not csrf_token:
        csrf_token = generate_csrf_token()

    expires_at = session_row.expires_at if session_row else None
    return {
        "staff_member_id": str(user.staff_member_id),
        "full_name": user.full_name,
        "email": user.email,
        "language": user.language,
        "is_owner": user.is_owner,
        "role_keys": list(user.role_keys),
        "permissions": sorted(user.permissions),
        "session_expires_at": expires_at,
        "must_change_password": user.must_change_password,
    }


@router.post(
    "/password/forgot",
    response_model=PasswordForgotResponse,
    summary="Request a password reset",
)
async def password_forgot(
    payload: PasswordForgotRequest,
    request: Request,
    session: SessionDep,
) -> dict[str, str]:
    """Ask for a password reset.

    The answer is **always** `200` and never says whether the account
    exists — that would turn the endpoint into an account-enumeration
    oracle (api-contracts §2.4).

    There is no SMTP in v1, so the reset token is collected through the
    CLI (`python -m app.cli issue-reset-token`).
    """
    await auth_service.request_password_reset(session, identifier=payload.identifier)
    await session.commit()

    return {
        "message": (
            "If the account exists, a reset has been prepared. "
            "Contact the owner to collect it."
        )
    }


@router.post(
    "/password/reset",
    status_code=status.HTTP_200_OK,
    summary="Spend a password reset token",
)
async def password_reset(
    payload: PasswordResetRequest,
    request: Request,
    session: SessionDep,
) -> dict[str, str]:
    """Set a new password with a reset token.

    The token is single-use and expires after `PASSWORD_RESET_TTL_MIN`.
    Every session the member holds is revoked, so a reset locks out
    whoever prompted it.
    """
    member = await auth_service.reset_password(
        session,
        token=payload.token,
        new_password=payload.new_password,
    )

    await audit_service.record_security_event(
        session,
        event_type=audit_service.SECURITY_EVENT_PASSWORD_RESET,
        staff_member_id=member.id,
        actor_id=member.id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await audit_service.record_audit(
        session,
        action="auth.password_reset",
        entity_type="staff_member",
        entity_id=member.id,
        actor_id=member.id,
    )
    await session.commit()

    return {"message": "The password has been reset. Sign in with the new one."}


@router.post(
    "/password/change",
    status_code=status.HTTP_200_OK,
    summary="Change your own password",
)
async def password_change(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> dict[str, str]:
    """Change your own password.

    Every **other** session is revoked, so a stolen session dies with the
    password change. The session making the change keeps working.
    """
    await auth_service.change_own_password(
        session,
        staff_member_id=user.staff_member_id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        exclude_session_id=user.session_id,
    )

    await audit_service.record_security_event(
        session,
        event_type=audit_service.SECURITY_EVENT_PASSWORD_CHANGED,
        staff_member_id=user.staff_member_id,
        actor_id=user.staff_member_id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await audit_service.record_audit(
        session,
        action="auth.password_changed",
        entity_type="staff_member",
        entity_id=user.staff_member_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()

    return {"message": "The password has been changed."}


@router.post(
    "/2fa/enrol",
    response_model=TwoFactorEnrolResponse,
    summary="Start two-factor enrolment",
)
async def two_factor_enrol(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> dict[str, Any]:
    """Start two-factor enrolment.

    The secret and the recovery codes are returned **in this response
    only**. The stored copy of the secret is encrypted, so the plain
    secret never reaches the database.
    """
    (
        _record,
        provisioning_uri,
        qr_payload,
        recovery_codes,
    ) = await two_factor_service.enrol(
        session,
        staff_member_id=user.staff_member_id,
        full_name=user.full_name,
        email=user.email,
    )

    await audit_service.record_audit(
        session,
        action="auth.two_factor_enrolled",
        entity_type="staff_member",
        entity_id=user.staff_member_id,
        actor_id=user.staff_member_id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

    return {
        "provisioning_uri": provisioning_uri,
        "qr_payload": qr_payload,
        "recovery_codes": recovery_codes,
    }


@router.post(
    "/2fa/verify",
    status_code=status.HTTP_200_OK,
    summary="Activate two-factor",
)
async def two_factor_verify(
    payload: TwoFactorVerifyRequest,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> dict[str, str]:
    """Verify a code and turn two-factor on.

    The enrolment stays disabled until a code verifies.
    """
    record = await two_factor_service.verify(
        session,
        staff_member_id=user.staff_member_id,
        code=payload.code,
    )

    member = await staff_service.get_staff_member(session, user.staff_member_id)
    if member is not None:
        member.two_factor_enabled = record.is_enabled

    await audit_service.record_security_event(
        session,
        event_type=audit_service.SECURITY_EVENT_TWO_FACTOR_ENABLED,
        staff_member_id=user.staff_member_id,
        actor_id=user.staff_member_id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await audit_service.record_audit(
        session,
        action="auth.two_factor_enabled",
        entity_type="staff_member",
        entity_id=user.staff_member_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()

    return {"message": "Two-factor authentication is now on."}


@router.post(
    "/2fa/disable",
    status_code=status.HTTP_200_OK,
    summary="Turn two-factor off",
)
async def two_factor_disable(
    payload: TwoFactorDisableRequest,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> dict[str, str]:
    """Turn two-factor off.

    The current password is required — turning 2FA off must not be
    possible by somebody who merely walked up to an unlocked terminal.
    """
    member = await staff_service.get_staff_member(session, user.staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    if not verify_password(member.password_hash, payload.current_password):
        raise ApiError(
            "auth.invalid_credentials",
            "The current password is incorrect.",
        )

    await two_factor_service.disable(session, user.staff_member_id)
    member.two_factor_enabled = False

    await audit_service.record_audit(
        session,
        action="auth.two_factor_disabled",
        entity_type="staff_member",
        entity_id=user.staff_member_id,
        actor_id=user.staff_member_id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

    return {"message": "Two-factor authentication is now off."}
