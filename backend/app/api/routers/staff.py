"""Staff account administration.

A member may read and edit **their own** profile, but only somebody with
`settings.manage_staff` may administer anybody else. Nobody may change
their own roles — that is the administrator's job, and it is the
permission `settings.manage_staff` guards (api-contracts §2.9).
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.errors import ApiError
from app.core.logging import get_logger
from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission, require_csrf
from app.schemas.auth import ChangePasswordRequest
from app.schemas.staff import (
    ResetPasswordRequest,
    StaffCreate,
    StaffDetail,
    StaffProfile,
    StaffRoleAssignment,
    StaffRoleSummary,
    StaffStatusUpdate,
    StaffSummary,
    StaffUpdate,
)
from app.services import (
    audit_service,
    auth_service,
    session_service,
    staff_service,
)

router = APIRouter(prefix="/staff", tags=["staff"])
log = get_logger("bunotiq.staff")

# Every staff-management route needs this permission.
_manage_staff = RequirePermission("settings.manage_staff")


def _client_ip(request: Request) -> str | None:
    client = request.client
    return client.host if client else None


def _summary(member: Any) -> StaffSummary:
    """A staff member as the list shows them."""
    return StaffSummary(
        id=member.id,
        staff_code=member.staff_code,
        full_name=member.full_name,
        email=member.email,
        username=member.username,
        phone=member.phone,
        language=member.language,
        status=member.status,
        is_owner=member.is_owner,
        two_factor_enabled=member.two_factor_enabled,
        must_change_password=member.must_change_password,
        last_login_at=member.last_login_at,
        created_at=member.created_at,
    )


async def _roles_of(
    session: SessionDep, staff_member_id: uuid.UUID
) -> list[StaffRoleSummary]:
    """The roles a member holds."""
    from sqlalchemy import select

    from app.models.roles import Role
    from app.models.staff_roles import StaffRole

    result = await session.execute(
        select(Role)
        .join(StaffRole, StaffRole.role_id == Role.id)
        .where(StaffRole.staff_member_id == staff_member_id)
        .order_by(Role.role_key)
    )
    return [
        StaffRoleSummary(role_id=role.id, role_key=role.role_key, role_name=role.name)
        for role in result.scalars().all()
    ]


@router.get(
    "/me",
    response_model=StaffProfile,
    summary="Your own profile",
)
async def read_own_profile(
    session: SessionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    """The caller's own profile, with their roles and permissions."""
    member = await staff_service.get_staff_member(session, user.staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    return {
        "id": member.id,
        "staff_code": member.staff_code,
        "full_name": member.full_name,
        "email": member.email,
        "username": member.username,
        "phone": member.phone,
        "language": member.language,
        "status": member.status,
        "is_owner": member.is_owner,
        "two_factor_enabled": member.two_factor_enabled,
        "must_change_password": member.must_change_password,
        "roles": await _roles_of(session, member.id),
        "permissions": sorted(user.permissions),
        "last_login_at": member.last_login_at,
    }


@router.patch(
    "/me",
    response_model=StaffProfile,
    summary="Edit your own profile",
)
async def update_own_profile(
    payload: StaffUpdate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> dict[str, Any]:
    """Edit your own name, phone and language.

    Roles and permissions are **not** editable here — that is the
    administrator's job.
    """
    member = await staff_service.get_staff_member(session, user.staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    if payload.full_name is not None:
        member.full_name = payload.full_name
    if payload.phone is not None:
        member.phone = payload.phone
    if payload.language is not None:
        member.language = payload.language
    if payload.notification_preferences is not None:
        member.notification_preferences = payload.notification_preferences

    await session.flush()
    await audit_service.record_audit(
        session,
        action="staff.profile_updated",
        entity_type="staff_member",
        entity_id=member.id,
        actor_id=user.staff_member_id,
    )
    await session.commit()

    return {
        "id": member.id,
        "staff_code": member.staff_code,
        "full_name": member.full_name,
        "email": member.email,
        "username": member.username,
        "phone": member.phone,
        "language": member.language,
        "status": member.status,
        "is_owner": member.is_owner,
        "two_factor_enabled": member.two_factor_enabled,
        "must_change_password": member.must_change_password,
        "roles": await _roles_of(session, member.id),
        "permissions": sorted(user.permissions),
        "last_login_at": member.last_login_at,
    }


@router.post(
    "/me/password",
    status_code=status.HTTP_200_OK,
    summary="Change your own password",
)
async def change_own_password(
    payload: ChangePasswordRequest,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> dict[str, str]:
    """Change your own password.

    Every **other** session is revoked, so a stolen session dies with the
    password change.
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
    await session.commit()

    return {"message": "The password has been changed."}


@router.get(
    "",
    response_model=list[StaffSummary],
    dependencies=[Depends(_manage_staff)],
    summary="List staff",
)
async def list_staff(
    session: SessionDep,
    user: CurrentUser,
    status_filter: Annotated[str | None, Query(alias="status", max_length=20)] = None,
) -> list[StaffSummary]:
    """Every staff account."""
    from sqlalchemy import select

    from app.models.staff_members import StaffMember

    statement = select(StaffMember).where(StaffMember.deleted_at.is_(None))
    if status_filter is not None:
        statement = statement.where(StaffMember.status == status_filter)
    statement = statement.order_by(StaffMember.full_name)

    result = await session.execute(statement)
    return [_summary(member) for member in result.scalars().all()]


@router.post(
    "",
    response_model=StaffSummary,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_staff)],
    summary="Create a staff account",
)
async def create_staff(
    payload: StaffCreate,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> StaffSummary:
    """Create a staff account.

    The password is validated against the policy and then hashed with
    Argon2id. The plain password is never stored and never logged.
    """
    existing = await staff_service.find_by_identifier(session, payload.email)
    if existing is not None:
        raise ApiError(
            "conflict.duplicate",
            "A staff member with that email or username already exists.",
            params={"email": payload.email},
        )

    member = await staff_service.create_staff_member(
        session,
        staff_code=payload.staff_code,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
        username=payload.username,
        phone=payload.phone,
        language=payload.language,
        role_ids=payload.role_ids,
        created_by=user.staff_member_id,
    )

    await audit_service.record_audit(
        session,
        action="staff.created",
        entity_type="staff_member",
        entity_id=member.id,
        actor_id=user.staff_member_id,
        after_data={
            "staff_code": member.staff_code,
            "full_name": member.full_name,
            "email": member.email,
            "status": member.status,
        },
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

    return _summary(member)


@router.get(
    "/{staff_member_id}",
    response_model=StaffDetail,
    dependencies=[Depends(_manage_staff)],
    summary="Read one staff account",
)
async def read_staff(
    staff_member_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> StaffDetail:
    """One staff account, with their roles."""
    member = await staff_service.get_staff_member(session, staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    summary = _summary(member)
    return StaffDetail(
        **summary.model_dump(),
        roles=await _roles_of(session, member.id),
        updated_at=member.updated_at,
    )


@router.patch(
    "/{staff_member_id}",
    response_model=StaffSummary,
    dependencies=[Depends(_manage_staff)],
    summary="Edit a staff account",
)
async def update_staff(
    staff_member_id: uuid.UUID,
    payload: StaffUpdate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> StaffSummary:
    """Edit a staff account's name, phone, language or status."""
    member = await staff_service.get_staff_member(session, staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    before = {
        "full_name": member.full_name,
        "phone": member.phone,
        "language": member.language,
    }

    if payload.full_name is not None:
        member.full_name = payload.full_name
    if payload.phone is not None:
        member.phone = payload.phone
    if payload.language is not None:
        member.language = payload.language
    if payload.notification_preferences is not None:
        member.notification_preferences = payload.notification_preferences

    await session.flush()

    await audit_service.record_audit(
        session,
        action="staff.updated",
        entity_type="staff_member",
        entity_id=member.id,
        actor_id=user.staff_member_id,
        before_data=before,
        after_data={
            "full_name": member.full_name,
            "phone": member.phone,
            "language": member.language,
        },
    )
    await session.commit()

    return _summary(member)


@router.patch(
    "/{staff_member_id}/status",
    response_model=StaffSummary,
    dependencies=[Depends(_manage_staff)],
    summary="Change a staff account's status",
)
async def update_staff_status(
    staff_member_id: uuid.UUID,
    payload: StaffStatusUpdate,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> StaffSummary:
    """Activate, deactivate or disable a staff account.

    Disabling an account **revokes its sessions**, so the change is
    immediate rather than at the member's next login.
    """
    valid = {
        staff_service.STATUS_ACTIVE,
        staff_service.STATUS_INACTIVE,
        staff_service.STATUS_DISABLED,
    }
    if payload.status not in valid:
        raise ApiError(
            "validation.failed",
            "The status is not supported.",
            params={"status": payload.status, "supported": sorted(valid)},
        )

    member = await staff_service.get_staff_member(session, staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    if member.is_owner and payload.status != staff_service.STATUS_ACTIVE:
        raise ApiError(
            "conflict.duplicate",
            "The owner account cannot be disabled.",
            params={"staff_member_id": str(staff_member_id)},
        )

    previous_status = member.status
    member.status = payload.status
    await session.flush()

    if payload.status == staff_service.STATUS_DISABLED:
        await session_service.revoke_all_for_member(
            session,
            member.id,
            session_service.REVOKED_DISABLED,
        )

    await audit_service.record_audit(
        session,
        action="staff.status_changed",
        entity_type="staff_member",
        entity_id=member.id,
        actor_id=user.staff_member_id,
        before_data={"status": previous_status},
        after_data={"status": member.status},
        reason=payload.reason,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

    return _summary(member)


@router.post(
    "/{staff_member_id}/roles",
    response_model=list[StaffRoleSummary],
    dependencies=[Depends(_manage_staff)],
    summary="Replace a member's roles",
)
async def set_staff_roles(
    staff_member_id: uuid.UUID,
    payload: StaffRoleAssignment,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> list[StaffRoleSummary]:
    """Replace a member's roles with the given set.

    Changing a member's roles **revokes their sessions**, so the new
    permissions take effect on their next request (F-03).
    """
    member = await staff_service.get_staff_member(session, staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    if member.is_owner and payload.role_ids:
        raise ApiError(
            "conflict.duplicate",
            "The owner account's roles cannot be replaced.",
            params={"staff_member_id": str(staff_member_id)},
        )

    await staff_service.set_roles(
        session,
        staff_member_id=staff_member_id,
        role_ids=payload.role_ids,
        assigned_by=user.staff_member_id,
    )

    await audit_service.record_audit(
        session,
        action="staff.roles_changed",
        entity_type="staff_member",
        entity_id=member.id,
        actor_id=user.staff_member_id,
        after_data={
            "role_ids": [str(role_id) for role_id in payload.role_ids],
        },
    )
    await audit_service.record_security_event(
        session,
        event_type=audit_service.SECURITY_EVENT_PERMISSION_CHANGED,
        staff_member_id=member.id,
        actor_id=user.staff_member_id,
    )
    await session.commit()

    return await _roles_of(session, member.id)


@router.post(
    "/{staff_member_id}/reset-password",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(_manage_staff)],
    summary="Reset a member's password",
)
async def reset_staff_password(
    staff_member_id: uuid.UUID,
    payload: ResetPasswordRequest,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> dict[str, str]:
    """Reset a member's password.

    Every session the member holds is revoked, so a reset locks out
    whoever prompted it.
    """
    member = await staff_service.get_staff_member(session, staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    await staff_service.set_password(
        session,
        staff_member_id=staff_member_id,
        password=payload.new_password,
        must_change_password=payload.must_change_password,
    )

    await session_service.revoke_all_for_member(
        session,
        member.id,
        session_service.REVOKED_PASSWORD_CHANGE,
    )

    await audit_service.record_security_event(
        session,
        event_type=audit_service.SECURITY_EVENT_PASSWORD_RESET,
        staff_member_id=member.id,
        actor_id=user.staff_member_id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await audit_service.record_audit(
        session,
        action="staff.password_reset",
        entity_type="staff_member",
        entity_id=member.id,
        actor_id=user.staff_member_id,
    )
    await session.commit()

    return {"message": "The password has been reset."}
