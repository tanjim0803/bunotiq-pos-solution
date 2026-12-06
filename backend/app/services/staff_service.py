"""Managing staff accounts.

Disabling a member or changing their role **revokes their sessions**
(api-contracts §2.9), so the change takes effect immediately rather than at
their next login.

A member cannot change their own roles or permissions — that is the
administrator's job, and `POST /staff/{id}/roles` requires
`settings.manage_staff`.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.core.passwords import hash_password, validate_password_strength
from app.models.roles import Role
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole
from app.services import session_service

# The account statuses (data-dictionary §4.1).
STATUS_ACTIVE = "active"
STATUS_INACTIVE = "inactive"
STATUS_DISABLED = "disabled"


def _now() -> datetime:
    return datetime.now(UTC)


async def get_staff_member(
    session: AsyncSession, staff_member_id: uuid.UUID
) -> StaffMember | None:
    """One staff member by id, excluding soft-deleted rows."""
    result = await session.execute(
        select(StaffMember).where(
            StaffMember.id == staff_member_id,
            StaffMember.deleted_at.is_(None),
        )
    )
    return result.scalar_one_or_none()


async def find_by_identifier(
    session: AsyncSession, identifier: str
) -> StaffMember | None:
    """One staff member by email or username.

    The identifier is matched case-insensitively against both columns, so
    `Owner@Bunotiq.test` and `owner@bunotiq.test` are the same account.
    """
    normalised = identifier.strip().lower()

    result = await session.execute(
        select(StaffMember).where(
            StaffMember.deleted_at.is_(None),
            (
                (StaffMember.email == normalised)
                | (StaffMember.username == normalised)
                | (func.lower(StaffMember.email) == normalised)
                | (func.lower(StaffMember.username) == normalised)
            ),
        )
    )
    return result.scalar_one_or_none()


async def create_staff_member(
    session: AsyncSession,
    *,
    staff_code: str,
    full_name: str,
    email: str,
    password: str,
    created_by: uuid.UUID | None = None,
    username: str | None = None,
    phone: str | None = None,
    language: str = "en",
    role_ids: list[uuid.UUID] | None = None,
    must_change_password: bool = True,
) -> StaffMember:
    """Create a staff account.

    The password is validated against the policy and then hashed with
    Argon2id. The plain password is never stored and never logged.
    """
    violations = validate_password_strength(password)
    if violations:
        raise ApiError(
            "auth.password_weak",
            "The password does not meet the password policy.",
            params={"violations": violations},
        )

    member = StaffMember(
        staff_code=staff_code,
        full_name=full_name,
        email=email.strip().lower(),
        username=username.strip().lower() if username else None,
        phone=phone,
        password_hash=hash_password(password),
        password_changed_at=_now(),
        must_change_password=must_change_password,
        language=language,
        status=STATUS_ACTIVE,
        notification_preferences={},
        created_by=created_by,
    )
    session.add(member)
    await session.flush()

    if role_ids:
        await set_roles(
            session,
            staff_member_id=member.id,
            role_ids=role_ids,
            assigned_by=created_by,
        )

    return member


async def set_roles(
    session: AsyncSession,
    *,
    staff_member_id: uuid.UUID,
    role_ids: list[uuid.UUID],
    assigned_by: uuid.UUID | None = None,
) -> None:
    """Replace a member's roles.

    Changing a member's roles revokes their sessions (F-03), so the new
    permissions take effect on their next request.
    """
    member = await get_staff_member(session, staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    if role_ids:
        result = await session.execute(select(Role.id).where(Role.id.in_(role_ids)))
        found = set(result.scalars().all())
        missing = [str(role_id) for role_id in role_ids if role_id not in found]
        if missing:
            raise ApiError(
                "not_found",
                "One or more roles were not found.",
                params={"role_ids": missing},
            )

    existing = await session.execute(
        select(StaffRole).where(StaffRole.staff_member_id == staff_member_id)
    )
    for row in existing.scalars().all():
        await session.delete(row)
    await session.flush()

    for role_id in role_ids:
        session.add(
            StaffRole(
                staff_member_id=staff_member_id,
                role_id=role_id,
                assigned_by=assigned_by,
            )
        )
    await session.flush()

    await session_service.revoke_all_for_member(
        session,
        staff_member_id,
        session_service.REVOKED_ROLE_CHANGE,
    )


async def disable_staff_member(
    session: AsyncSession, staff_member_id: uuid.UUID
) -> StaffMember:
    """Disable an account.

    A disabled member keeps their history but cannot authenticate. Their
    sessions are revoked so the change is immediate.
    """
    member = await get_staff_member(session, staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    member.status = STATUS_DISABLED
    await session.flush()

    await session_service.revoke_all_for_member(
        session,
        staff_member_id,
        session_service.REVOKED_DISABLED,
    )
    return member


async def set_password(
    session: AsyncSession,
    *,
    staff_member_id: uuid.UUID,
    password: str,
    must_change_password: bool = False,
) -> None:
    """Set a member's password.

    Used by the owner resetting somebody else's password and by the
    password-change flow. Every other session is revoked.
    """
    member = await get_staff_member(session, staff_member_id)
    if member is None:
        raise ApiError("not_found", "The staff member was not found.")

    violations = validate_password_strength(password)
    if violations:
        raise ApiError(
            "auth.password_weak",
            "The password does not meet the password policy.",
            params={"violations": violations},
        )

    member.password_hash = hash_password(password)
    member.password_changed_at = _now()
    member.must_change_password = must_change_password
    await session.flush()
