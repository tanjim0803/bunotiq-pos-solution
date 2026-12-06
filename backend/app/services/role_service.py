"""Managing roles and what they may do.

`PUT /roles/{id}/permissions` takes the **full** permission set and replaces
what the role holds (api-contracts §2.10). It is audited: every grant and
every revoke writes an `audit_logs` row.

The change takes effect on the **next request**, not after a re-login
(F-83) — the effective permission set is resolved per request, so nothing
needs to be invalidated when a role changes.

A **system role cannot be deleted**.
"""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.permissions import Permission
from app.models.role_permissions import RolePermission
from app.models.roles import Role


async def get_role(session: AsyncSession, role_id: uuid.UUID) -> Role | None:
    """One role by id."""
    result = await session.execute(select(Role).where(Role.id == role_id))
    return result.scalar_one_or_none()


async def get_role_by_key(session: AsyncSession, role_key: str) -> Role | None:
    """One role by its key."""
    result = await session.execute(select(Role).where(Role.role_key == role_key))
    return result.scalar_one_or_none()


async def list_roles(session: AsyncSession) -> list[Role]:
    """Every role, system roles first."""
    result = await session.execute(
        select(Role).order_by(Role.is_system.desc(), Role.role_key)
    )
    return list(result.scalars().all())


async def list_permissions(session: AsyncSession) -> list[Permission]:
    """Every permission in the catalogue, grouped for the settings screen."""
    result = await session.execute(
        select(Permission).order_by(Permission.group_key, Permission.permission_key)
    )
    return list(result.scalars().all())


async def role_permission_keys(session: AsyncSession, role_id: uuid.UUID) -> set[str]:
    """The permission keys a role currently holds."""
    result = await session.execute(
        select(Permission.permission_key)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role_id)
    )
    return set(result.scalars().all())


async def set_role_permissions(
    session: AsyncSession,
    *,
    role_id: uuid.UUID,
    permission_keys: list[str],
    granted_by: uuid.UUID | None = None,
) -> tuple[set[str], set[str]]:
    """Replace a role's permission set.

    Returns the granted and the revoked keys, so the caller can audit each
    one. Unknown permission keys are rejected — a typo would otherwise
    create a permission that no route can ever require.
    """
    role = await get_role(session, role_id)
    if role is None:
        raise ApiError("not_found", "The role was not found.")

    requested = set(permission_keys)

    result = await session.execute(select(Permission.permission_key))
    known = set(result.scalars().all())
    unknown = sorted(requested - known)
    if unknown:
        raise ApiError(
            "validation.failed",
            "One or more permissions do not exist.",
            params={"permission_keys": unknown},
        )

    current = await role_permission_keys(session, role_id)

    if requested == current:
        return set(), set()

    # Remove what is no longer granted.
    rows = await session.execute(
        select(RolePermission).where(RolePermission.role_id == role_id)
    )
    for row in rows.scalars().all():
        await session.delete(row)
    await session.flush()

    # Add what is newly granted.
    if requested:
        permission_rows = await session.execute(
            select(Permission).where(Permission.permission_key.in_(requested))
        )
        for permission in permission_rows.scalars().all():
            session.add(
                RolePermission(
                    role_id=role_id,
                    permission_id=permission.id,
                    granted_by=granted_by,
                )
            )
    await session.flush()

    return requested - current, current - requested


async def create_role(
    session: AsyncSession,
    *,
    role_key: str,
    name: str,
    description: str | None = None,
    is_system: bool = False,
) -> Role:
    """Create a role."""
    existing = await get_role_by_key(session, role_key)
    if existing is not None:
        raise ApiError(
            "conflict.duplicate",
            "A role with that key already exists.",
            params={"role_key": role_key},
        )

    role = Role(
        role_key=role_key,
        name=name,
        description=description,
        is_system=is_system,
        is_active=True,
    )
    session.add(role)
    await session.flush()
    return role


async def update_role(
    session: AsyncSession,
    *,
    role_id: uuid.UUID,
    name: str | None = None,
    description: str | None = None,
    is_active: bool | None = None,
) -> Role:
    """Change a role's name, description or active state.

    The role **key** is not editable: it is the identifier the frontend and
    the permission catalogue refer to.
    """
    role = await get_role(session, role_id)
    if role is None:
        raise ApiError("not_found", "The role was not found.")

    if name is not None:
        role.name = name
    if description is not None:
        role.description = description
    if is_active is not None:
        role.is_active = is_active

    await session.flush()
    return role


async def delete_role(session: AsyncSession, role_id: uuid.UUID) -> None:
    """Delete a custom role.

    A system role cannot be deleted.
    """
    role = await get_role(session, role_id)
    if role is None:
        raise ApiError("not_found", "The role was not found.")

    if role.is_system:
        raise ApiError(
            "conflict.duplicate",
            "A system role cannot be deleted.",
            params={"role_key": role.role_key},
        )

    await session.execute(
        delete(RolePermission).where(RolePermission.role_id == role_id)
    )
    await session.execute(delete(Role).where(Role.id == role_id))
    await session.flush()
