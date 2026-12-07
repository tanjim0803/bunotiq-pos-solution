"""Role and permission administration.

`PUT /roles/{id}/permissions` takes the **full** permission set and
replaces what the role holds (api-contracts §2.10). It is audited: every
grant and every revoke writes an `audit_logs` row.

The change takes effect on the **next request**, not after a re-login
(F-83) — the effective permission set is resolved per request, so nothing
needs to be invalidated when a role changes.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.errors import ApiError
from app.core.logging import get_logger
from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission, require_csrf
from app.schemas.roles import (
    PermissionSummary,
    RoleCreate,
    RoleDetail,
    RoleSummary,
    RoleUpdate,
    SetPermissionsRequest,
)
from app.services import audit_service, role_service

router = APIRouter(tags=["roles"])
log = get_logger("bunotiq.roles")

# Reading the catalogue is open to any signed-in member — the frontend
# needs it to decide what to show. Changing it needs the permission.
_manage_roles = RequirePermission("settings.manage_roles")

#: The right to **read** the role and permission catalogue.
#:
#: The catalogue is the shop's own vocabulary — which roles exist and
#: what each of them may do. Reading it is not changing it, but it is
#: still the map of who can do what in this pharmacy, so it is gated
#: separately from the right to change a role's permissions.
_view_roles = RequirePermission("settings.view_roles")


def _client_ip(request: Request) -> str | None:
    client = request.client
    return client.host if client else None


async def _summarise(
    session: SessionDep,
    role: Any,
    *,
    total_permission_keys: frozenset[str],
) -> RoleSummary:
    """A role as the roles list shows them.

    `has_all_permissions` is **computed**, not stored: whether the role
    holds every permission in the catalogue. The frontend's "All Access"
    tag reads this rather than hardcoding it.
    """
    keys = await role_service.role_permission_keys(session, role.id)
    return RoleSummary(
        id=role.id,
        role_key=role.role_key,
        name=role.name,
        description=role.description,
        is_system=role.is_system,
        is_active=role.is_active,
        permission_count=len(keys),
        has_all_permissions=bool(total_permission_keys)
        and keys == total_permission_keys,
        created_at=role.created_at.isoformat(),
    )


@router.get(
    "/roles",
    response_model=list[RoleSummary],
    dependencies=[Depends(_view_roles)],
    summary="List roles",
)
async def list_roles(
    session: SessionDep,
    user: CurrentUser,
) -> list[RoleSummary]:
    """Every role, system roles first."""
    roles = await role_service.list_roles(session)
    total = await role_service.list_permissions(session)
    total_keys = frozenset(permission.permission_key for permission in total)
    return [
        await _summarise(session, role, total_permission_keys=total_keys)
        for role in roles
    ]


@router.get(
    "/permissions",
    response_model=list[PermissionSummary],
    dependencies=[Depends(_view_roles)],
    summary="The permission catalogue",
)
async def list_permissions(
    session: SessionDep,
    user: CurrentUser,
) -> list[PermissionSummary]:
    """Every permission in the catalogue."""
    permissions = await role_service.list_permissions(session)
    return [
        PermissionSummary(
            id=permission.id,
            permission_key=permission.permission_key,
            group_key=permission.group_key,
            label=permission.label,
            description=permission.description,
            is_sensitive=permission.is_sensitive,
        )
        for permission in permissions
    ]


@router.get(
    "/roles/{role_id}",
    response_model=RoleDetail,
    dependencies=[Depends(_view_roles)],
    summary="Read one role",
)
async def read_role(
    role_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> RoleDetail:
    """One role, with the permission keys it holds."""
    role = await role_service.get_role(session, role_id)
    if role is None:
        raise ApiError("not_found", "The role was not found.")

    total = await role_service.list_permissions(session)
    total_keys = frozenset(permission.permission_key for permission in total)
    summary = await _summarise(session, role, total_permission_keys=total_keys)
    keys = await role_service.role_permission_keys(session, role_id)

    return RoleDetail(
        **summary.model_dump(),
        permission_keys=sorted(keys),
    )


@router.post(
    "/roles",
    response_model=RoleDetail,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_roles)],
    summary="Create a custom role",
)
async def create_role(
    payload: RoleCreate,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> RoleDetail:
    """Create a custom role and give it its permissions."""
    role = await role_service.create_role(
        session,
        role_key=payload.role_key,
        name=payload.name,
        description=payload.description,
    )

    if payload.permission_keys:
        granted, _revoked = await role_service.set_role_permissions(
            session,
            role_id=role.id,
            permission_keys=payload.permission_keys,
            granted_by=user.staff_member_id,
        )
        for key in sorted(granted):
            await audit_service.record_audit(
                session,
                action="role.permission_granted",
                entity_type="role",
                entity_id=role.id,
                actor_id=user.staff_member_id,
                after_data={"permission_key": key},
            )

    await audit_service.record_audit(
        session,
        action="role.created",
        entity_type="role",
        entity_id=role.id,
        actor_id=user.staff_member_id,
        after_data={"role_key": role.role_key, "name": role.name},
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

    total = await role_service.list_permissions(session)
    total_keys = frozenset(permission.permission_key for permission in total)
    summary = await _summarise(session, role, total_permission_keys=total_keys)
    keys = await role_service.role_permission_keys(session, role.id)
    return RoleDetail(**summary.model_dump(), permission_keys=sorted(keys))


@router.patch(
    "/roles/{role_id}",
    response_model=RoleDetail,
    dependencies=[Depends(_manage_roles)],
    summary="Edit a role",
)
async def update_role(
    role_id: uuid.UUID,
    payload: RoleUpdate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> RoleDetail:
    """Change a role's name, description or active state.

    The role **key** is not editable: it is the identifier the frontend
    and the permission catalogue refer to.
    """
    role = await role_service.update_role(
        session,
        role_id=role_id,
        name=payload.name,
        description=payload.description,
        is_active=payload.is_active,
    )

    await audit_service.record_audit(
        session,
        action="role.updated",
        entity_type="role",
        entity_id=role.id,
        actor_id=user.staff_member_id,
        after_data={
            "name": role.name,
            "description": role.description,
            "is_active": role.is_active,
        },
    )
    await session.commit()

    total = await role_service.list_permissions(session)
    total_keys = frozenset(permission.permission_key for permission in total)
    summary = await _summarise(session, role, total_permission_keys=total_keys)
    keys = await role_service.role_permission_keys(session, role.id)
    return RoleDetail(**summary.model_dump(), permission_keys=sorted(keys))


@router.put(
    "/roles/{role_id}/permissions",
    response_model=RoleDetail,
    dependencies=[Depends(_manage_roles)],
    summary="Replace a role's permissions",
)
async def set_role_permissions(
    role_id: uuid.UUID,
    payload: SetPermissionsRequest,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> RoleDetail:
    """Replace a role's permission set with the given one.

    The body carries the **full** set — anything not listed is revoked.
    Every grant and every revoke is audited.

    The change takes effect on the **next request** for everybody holding
    the role (F-83).
    """
    granted, revoked = await role_service.set_role_permissions(
        session,
        role_id=role_id,
        permission_keys=payload.permission_keys,
        granted_by=user.staff_member_id,
    )

    role = await role_service.get_role(session, role_id)
    if role is None:
        raise ApiError("not_found", "The role was not found.")

    for key in sorted(granted):
        await audit_service.record_audit(
            session,
            action="role.permission_granted",
            entity_type="role",
            entity_id=role.id,
            actor_id=user.staff_member_id,
            after_data={"permission_key": key},
            ip_address=_client_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
    for key in sorted(revoked):
        await audit_service.record_audit(
            session,
            action="role.permission_revoked",
            entity_type="role",
            entity_id=role.id,
            actor_id=user.staff_member_id,
            before_data={"permission_key": key},
            ip_address=_client_ip(request),
            user_agent=request.headers.get("user-agent"),
        )

    if granted or revoked:
        await audit_service.record_security_event(
            session,
            event_type=audit_service.SECURITY_EVENT_PERMISSION_CHANGED,
            actor_id=user.staff_member_id,
            metadata={
                "role_key": role.role_key,
                "granted": sorted(granted),
                "revoked": sorted(revoked),
            },
        )

    await session.commit()

    total = await role_service.list_permissions(session)
    total_keys = frozenset(permission.permission_key for permission in total)
    summary = await _summarise(session, role, total_permission_keys=total_keys)
    keys = await role_service.role_permission_keys(session, role.id)
    return RoleDetail(**summary.model_dump(), permission_keys=sorted(keys))


@router.delete(
    "/roles/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_manage_roles)],
    summary="Delete a custom role",
)
async def delete_role(
    role_id: uuid.UUID,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> Response:
    """Delete a custom role.

    A **system role cannot be deleted** — the seeded roles are what the
    permission catalogue and the frontend refer to.
    """
    role = await role_service.get_role(session, role_id)
    if role is None:
        raise ApiError("not_found", "The role was not found.")

    await role_service.delete_role(session, role_id)

    await audit_service.record_audit(
        session,
        action="role.deleted",
        entity_type="role",
        entity_id=role_id,
        actor_id=user.staff_member_id,
        before_data={"role_key": role.role_key, "name": role.name},
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
