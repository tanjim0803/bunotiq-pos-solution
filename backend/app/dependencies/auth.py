"""Authentication and authorisation dependencies.

This is where a request becomes an *authenticated actor*. The rules:

- The **session cookie** is the only credential. There is no JWT, no
  `Authorization` header, no bearer token.
- **Permissions are resolved per request**, never cached in the session
  row, so a role-permission toggle takes effect on the **next** request
  (F-83). Nothing needs invalidating when a role changes.
- A **denied** request is `403 permission.denied` — never a `404` used as
  a cover, because a `404` would tell the caller the resource exists.
- The **CSRF token** is required on every mutating, cookie-authenticated
  request. It is a double-submit: the header value must match the cookie.
"""

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from app.config import security_settings
from app.core.crypto import constant_time_equals
from app.core.errors import ApiError
from app.core.logging import set_actor_id
from app.core.permissions import (
    CLINICAL_NOTES_PERMISSION,
    PERMISSION_KEYS,
)
from app.database.session import SessionDep
from app.models.devices import Device
from app.services import device_service, session_service, staff_service


@dataclass(frozen=True)
class AuthContext:
    """The authenticated actor for one request.

    Everything a handler needs to know about *who* is acting. The
    permission set is a snapshot taken for this request only.
    """

    staff_member_id: uuid.UUID
    full_name: str
    email: str
    language: str
    is_owner: bool
    role_keys: tuple[str, ...]
    permissions: frozenset[str]
    session_id: uuid.UUID
    device_id: uuid.UUID | None = None
    must_change_password: bool = False

    def has_permission(self, key: str) -> bool:
        """Whether the actor holds a permission.

        The owner holds every permission — the check short-circuits before
        the key is looked up, so an owner is never blocked by a typo in
        the catalogue.
        """
        if self.is_owner:
            return True
        return key in self.permissions


async def get_current_user(request: Request, session: SessionDep) -> AuthContext:
    """Resolve the session cookie into an authenticated actor.

    Raises `401 auth.session_expired` when there is no live session and
    `401 auth.session_revoked` when one was revoked. The distinction is
    deliberate: a revoked session means something happened (a password
    change, a role change) and the user should be told to log in again.
    """
    token = request.cookies.get(security_settings.SESSION_COOKIE_NAME)
    if not token:
        raise ApiError(
            "auth.session_expired",
            "You are not signed in. Sign in to continue.",
        )

    try:
        session_row = await session_service.resolve_session(session, token)
    except session_service.SessionRevokedError as exc:
        raise ApiError(
            "auth.session_revoked",
            "This session has been revoked. Sign in again.",
        ) from exc
    except session_service.SessionExpiredError as exc:
        raise ApiError(
            "auth.session_expired",
            "Your session has expired. Sign in again.",
        ) from exc

    if session_row is None:
        raise ApiError(
            "auth.session_expired",
            "You are not signed in. Sign in to continue.",
        )

    # Throttled — a busy session does not write on every request.
    await session_service.touch_session(session, session_row)

    member = await staff_service.get_staff_member(session, session_row.staff_member_id)
    if member is None:
        raise ApiError(
            "auth.session_expired",
            "This session is no longer valid.",
        )

    if member.status == staff_service.STATUS_DISABLED:
        raise ApiError(
            "auth.account_disabled",
            "This account is disabled. Contact the owner.",
        )

    if member.status == staff_service.STATUS_INACTIVE:
        raise ApiError(
            "auth.account_inactive",
            "This account is inactive. Contact the owner.",
        )

    # The permission set is resolved per request, so a toggle takes effect
    # on the next request without invalidating anything (F-83).
    from app.services import permission_service

    role_keys = await permission_service.effective_role_keys(session, member.id)
    permissions = await permission_service.effective_permissions(session, member.id)
    if member.is_owner:
        permissions = permission_service.with_owner_bypass(permissions, is_owner=True)

    # Bind the actor so that every log line and every audit row carries it.
    set_actor_id(str(member.id))

    return AuthContext(
        staff_member_id=member.id,
        full_name=member.full_name,
        email=member.email,
        language=member.language,
        is_owner=member.is_owner,
        role_keys=role_keys,
        permissions=frozenset(permissions),
        session_id=session_row.id,
        device_id=session_row.device_id,
        must_change_password=member.must_change_password,
    )


CurrentUser = Annotated[AuthContext, Depends(get_current_user)]


async def require_csrf(request: Request) -> None:
    """Enforce the double-submit CSRF check.

    The header value must match the CSRF cookie. Both are compared in
    constant time so that the check does not leak the token through
    timing.
    """
    header_value = request.headers.get(security_settings.CSRF_HEADER_NAME)
    cookie_value = request.cookies.get(security_settings.CSRF_COOKIE_NAME)

    if not header_value or not cookie_value:
        raise ApiError(
            "auth.csrf_failed",
            "The CSRF token is missing from the request.",
        )

    if not constant_time_equals(header_value, cookie_value):
        raise ApiError(
            "auth.csrf_failed",
            "The CSRF token is not valid.",
        )


CSRFProtected = Annotated[None, Depends(require_csrf)]


class RequirePermission:
    """A dependency that demands one permission.

    Used as a dependency factory:

    ```python
    @router.get("/staff", dependencies=[Depends(RequirePermission("settings.manage_staff"))])
    ```

    The permission key is validated **at import time** — a typo becomes a
    startup failure rather than a route that silently lets everybody
    through.
    """

    def __init__(self, permission_key: str) -> None:
        if permission_key not in PERMISSION_KEYS:
            raise ValueError(
                f"Unknown permission key {permission_key!r}. Add it to "
                f"PERMISSION_KEYS in app/core/permissions.py before using it."
            )
        self.permission_key = permission_key

    async def __call__(self, user: CurrentUser) -> AuthContext:
        """Check the permission, or refuse."""
        if not user.has_permission(self.permission_key):
            raise ApiError(
                "permission.denied",
                "You do not have permission to do this.",
                params={"permission": self.permission_key},
            )
        return user


class RequirePhiPermission:
    """A dependency that demands the clinical-notes permission.

    Clinical notes are protected separately from the ordinary
    prescription permission (DEC-9): a cashier may read a prescription but
    may not open the clinical notes attached to it. The refusal uses its
    own error code so the frontend can render a distinct message.
    """

    def __init__(self, permission_key: str = CLINICAL_NOTES_PERMISSION) -> None:
        if permission_key not in PERMISSION_KEYS:
            raise ValueError(
                f"Unknown permission key {permission_key!r}. Add it to "
                f"PERMISSION_KEYS in app/core/permissions.py before using it."
            )
        self.permission_key = permission_key

    async def __call__(self, user: CurrentUser) -> AuthContext:
        """Check the clinical-notes permission, or refuse."""
        if not user.has_permission(self.permission_key):
            raise ApiError(
                "permission.phi_denied",
                "You do not have permission to view clinical notes.",
                params={"permission": self.permission_key},
            )
        return user


async def get_current_device(request: Request, session: SessionDep) -> Device:
    """Resolve the device credential header into an approved device.

    A pending device is `403 device.not_approved` and a revoked one is
    `403 device.revoked` — the caller knows exactly what to do about it.
    """
    raw_key = request.headers.get(security_settings.DEVICE_KEY_HEADER_NAME)
    if not raw_key:
        raise ApiError(
            "not_found",
            "The device was not found.",
        )

    from app.core.crypto import hash_secret

    device = await device_service.get_device_by_key_hash(session, hash_secret(raw_key))
    if device is None:
        raise ApiError(
            "not_found",
            "The device was not found.",
        )

    if device.status == device_service.STATUS_REVOKED:
        raise ApiError(
            "device.revoked",
            "This device has been revoked.",
        )

    if device.status != device_service.STATUS_ACTIVE:
        raise ApiError(
            "device.not_approved",
            "This device has not been approved yet.",
        )

    return device


CurrentDevice = Annotated[Device, Depends(get_current_device)]


async def bind_session_to_device(
    user: CurrentUser, device: CurrentDevice, session: SessionDep
) -> AuthContext:
    """Bind the calling session to the device it is talking through.

    A session that has never been bound to a device cannot be revoked
    along with one. That is the gap this closes: a member signs in on
    a shop terminal, the terminal is later stolen, and the revocation
    sweeps the device's sessions — but the stolen terminal's session was
    never *its* session, so it stayed alive.

    The binding is written on the first sync through a device and kept
    thereafter. It is not re-bound to a different device: a session
    that moves to another terminal is a different thing, and letting it
    wander would let one stolen terminal's revocation be dodged by
    moving to another.

    The binding is **flushed, not committed**. Committing inside a
    dependency would persist the binding even when the request it was
    made for failed, and the codebase's rule is that the router owns
    the transaction boundary. The route commits the binding along with
    its own work — the sync routes do, and the read-only ones commit
    the binding explicitly.
    """
    row = await session_service.get_session_by_id(session, user.session_id)
    if row is None:
        raise ApiError(
            "auth.session_expired",
            "This session is no longer valid.",
        )

    if row.device_id is None:
        row.device_id = device.id
        await session.flush()
    elif row.device_id != device.id:
        raise ApiError(
            "sync.device_mismatch",
            "This session is bound to a different device.",
        )

    return user
