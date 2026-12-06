"""Resolving what a staff member may do.

The effective permission set is resolved **per request**, never cached in
the session row. That is what makes a permission toggle take effect on the
**next request** rather than after a re-login (F-83) — a cashier whose
role is edited mid-shift loses access immediately.

One query joins `staff_roles` → `role_permissions` → `permissions`. The
owner bypasses the whole thing: `is_owner` grants everything.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import PERMISSION_KEYS
from app.models.permissions import Permission
from app.models.role_permissions import RolePermission
from app.models.roles import Role
from app.models.staff_roles import StaffRole


async def effective_role_keys(
    session: AsyncSession, staff_member_id: uuid.UUID
) -> tuple[str, ...]:
    """The role keys a staff member holds."""
    result = await session.execute(
        select(Role.role_key)
        .join(StaffRole, StaffRole.role_id == Role.id)
        .where(
            StaffRole.staff_member_id == staff_member_id,
            Role.is_active.is_(True),
        )
        .order_by(Role.role_key)
    )
    return tuple(result.scalars().all())


async def effective_permissions(
    session: AsyncSession, staff_member_id: uuid.UUID
) -> frozenset[str]:
    """The permission keys a staff member effectively holds.

    The union of the permissions granted by every active role the member
    holds. A member with no roles holds nothing.
    """
    result = await session.execute(
        select(Permission.permission_key)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(StaffRole, StaffRole.role_id == RolePermission.role_id)
        .join(Role, Role.id == StaffRole.role_id)
        .where(
            StaffRole.staff_member_id == staff_member_id,
            Role.is_active.is_(True),
        )
        .distinct()
    )
    return frozenset(result.scalars().all())


async def all_permission_keys(session: AsyncSession) -> frozenset[str]:
    """Every permission key in the catalogue table.

    Used to check that a role's permission set names real permissions.
    """
    result = await session.execute(select(Permission.permission_key))
    return frozenset(result.scalars().all())


def with_owner_bypass(permissions: frozenset[str], *, is_owner: bool) -> frozenset[str]:
    """The owner's effective permissions.

    The owner is accountable for every record the system holds, so the
    owner holds every permission (DEC-9). The CLI refuses to create a
    second owner, so this cannot be turned into a shared back door.
    """
    if is_owner:
        return frozenset(PERMISSION_KEYS)
    return permissions
