"""Server-enforced role-based access control.

The rules under test:

- a route behind a permission refuses a member who does not hold it,
  with `403 permission.denied`,
- the refusal is a `403`, never a `404` used as a cover,
- **a permission change takes effect on the next request** (F-83) — not
  after a re-login, and without anything being invalidated,
- the owner holds every permission,
- a member cannot change their own roles.

The last two matter most for the "toggle" behaviour: the effective
permission set is resolved per request, so a role's permissions being
edited is visible immediately.
"""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.models.permissions import Permission
from app.models.role_permissions import RolePermission
from app.models.roles import Role
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


async def _make_staff_with_role(
    role_key: str,
    *,
    is_owner: bool = False,
) -> str:
    """Create a staff account holding one role, and return its email.

    The account is **committed**, so it needs a unique email.
    """
    email = f"rbac-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        role = (
            await session.execute(select(Role).where(Role.role_key == role_key))
        ).scalar_one()

        member = StaffMember(
            staff_code=f"R-{uuid.uuid4().hex[:8]}",
            full_name=f"Test {role_key}",
            email=email,
            password_hash=hash_password(PASSWORD),
            language="en",
            status="active",
            is_owner=is_owner,
            notification_preferences={},
        )
        session.add(member)
        await session.flush()

        session.add(
            StaffRole(
                staff_member_id=member.id,
                role_id=role.id,
                assigned_by=member.id,
            )
        )
        await session.commit()

    return email


async def _sign_in(client: AsyncClient, email: str) -> str:
    """Sign in and return the CSRF token."""
    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


async def _role_id(role_key: str) -> uuid.UUID:
    """The id of a role."""
    async with AsyncSessionLocal() as session:
        role = (
            await session.execute(select(Role).where(Role.role_key == role_key))
        ).scalar_one()
        return role.id


async def _create_role(role_key: str, *, permission_keys: list[str]) -> uuid.UUID:
    """Create a custom role with the given permissions, and return its id.

    A **custom** role, created for one test. The seeded roles are shared
    state that outlives a test, so a permission changed in one test would
    leak into the next.
    """
    async with AsyncSessionLocal() as session:
        role = Role(
            role_key=role_key,
            name=f"Toggle {role_key}",
            description="A role created by the test suite.",
            is_system=False,
            is_active=True,
        )
        session.add(role)
        await session.flush()

        if permission_keys:
            result = await session.execute(
                select(Permission).where(Permission.permission_key.in_(permission_keys))
            )
            for permission in result.scalars().all():
                session.add(
                    RolePermission(
                        role_id=role.id,
                        permission_id=permission.id,
                        granted_by=None,
                    )
                )

        await session.commit()
        return role.id


# --- The basics ---------------------------------------------------------------


async def test_a_signed_in_member_may_not_read_the_permission_catalogue(
    client: AsyncClient,
) -> None:
    """The catalogue is a management view, not a till view.

    The catalogue is the shop's own vocabulary — which roles exist and
    what each of them may do. It names no patient data, but it is the
    map of who can do what in this pharmacy, so reading it needs
    `settings.view_roles`.

    The frontend **does** read this route at runtime: the permissions
    screen fetches `GET /permissions` and the roles screen fetches each
    role's own keys. There is no compiled-in copy any more — a static
    mirror would have been a second source of truth that could drift
    from the server's, and a cashier's browser would have carried the
    whole management vocabulary whether or not it was allowed to read
    it.
    """
    email = await _make_staff_with_role("cashier")
    await _sign_in(client, email)

    response = await client.get("/api/v1/permissions")

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


async def test_a_manager_may_read_the_permission_catalogue(
    client: AsyncClient,
) -> None:
    """A Manager supervises what the staff may do, so a Manager may read it."""
    email = await _make_staff_with_role("manager")
    await _sign_in(client, email)

    response = await client.get("/api/v1/permissions")

    assert response.status_code == 200, response.text
    assert len(response.json()) == 70


async def test_an_anonymous_caller_may_not_read_the_catalogue(
    client: AsyncClient,
) -> None:
    """No session, no catalogue."""
    response = await client.get("/api/v1/permissions")
    assert response.status_code == 401


async def test_a_cashier_may_not_list_staff(client: AsyncClient) -> None:
    """The staff list is behind `settings.manage_staff`."""
    email = await _make_staff_with_role("cashier")
    await _sign_in(client, email)

    response = await client.get("/api/v1/staff")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission.denied"


async def test_a_cashier_may_not_change_their_own_roles(
    client: AsyncClient,
) -> None:
    """Nobody administers their own roles.

    `POST /staff/{id}/roles` needs `settings.manage_staff`, and a
    cashier does not hold it.
    """
    email = await _make_staff_with_role("cashier")
    csrf = await _sign_in(client, email)

    response = await client.post(
        f"/api/v1/staff/{uuid.uuid4()}/roles",
        json={"role_ids": []},
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission.denied"


async def test_a_manager_may_not_manage_roles(client: AsyncClient) -> None:
    """A manager is read-mostly; it does not hold `settings.manage_roles`."""
    email = await _make_staff_with_role("manager")
    await _sign_in(client, email)

    response = await client.post(
        "/api/v1/roles",
        json={"role_key": "some-role", "name": "Some Role"},
        headers={"X-CSRF-Token": await _sign_in(client, email)},
    )

    assert response.status_code == 403


async def test_a_pharmacist_may_read_the_audit_trail(client: AsyncClient) -> None:
    """The pharmacist does not hold `audit_logs.view`."""
    email = await _make_staff_with_role("pharmacist")
    await _sign_in(client, email)

    response = await client.get("/api/v1/audit-logs")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission.denied"


# --- The owner ----------------------------------------------------------------


async def test_the_owner_holds_every_permission(client: AsyncClient) -> None:
    """The owner can do anything.

    The owner bypasses the catalogue entirely, so the permission set is
    all 70 keys.
    """
    email = await _make_staff_with_role("administrator", is_owner=True)
    await _sign_in(client, email)

    response = await client.get("/api/v1/auth/session")

    assert response.status_code == 200, response.text
    assert len(response.json()["permissions"]) == 70


async def test_the_owner_may_list_staff(client: AsyncClient) -> None:
    """The owner reaches a route a cashier cannot."""
    email = await _make_staff_with_role("administrator", is_owner=True)
    await _sign_in(client, email)

    response = await client.get("/api/v1/staff")

    assert response.status_code == 200, response.text


# --- The toggle (F-83) --------------------------------------------------------


async def test_a_permission_change_takes_effect_on_the_next_request(
    client: AsyncClient,
) -> None:
    """Adding a permission to a role shows up on the very next request.

    The effective permission set is resolved per request, so nothing has
    to be invalidated and no re-login is needed (F-83).

    The toggle uses a **dedicated** role, created for this test, rather
    than the shared `cashier` role — the seeded roles are shared state
    that outlives a test, and a permission changed in one test would
    otherwise leak into the next.
    """
    role_key = f"toggle-{uuid.uuid4().hex[:8]}"
    role_id = await _create_role(role_key, permission_keys=[])
    member_email = await _make_staff_with_role(role_key)
    owner_email = await _make_staff_with_role("administrator", is_owner=True)

    # The member cannot list staff.
    await _sign_in(client, member_email)
    assert (await client.get("/api/v1/staff")).status_code == 403

    # The owner grants the role `settings.manage_staff`.
    await _sign_in(client, owner_email)
    owner_csrf = client.cookies.get("bunotiq_csrf")
    assert owner_csrf

    update = await client.put(
        f"/api/v1/roles/{role_id}/permissions",
        json={"permission_keys": ["settings.manage_staff"]},
        headers={"X-CSRF-Token": owner_csrf},
    )
    assert update.status_code == 200, update.text

    # The member's **next** request works — no re-login.
    await _sign_in(client, member_email)
    assert (await client.get("/api/v1/staff")).status_code == 200


async def test_a_revoked_permission_takes_effect_on_the_next_request(
    client: AsyncClient,
) -> None:
    """Taking a permission away also lands on the next request."""
    role_key = f"toggle-{uuid.uuid4().hex[:8]}"
    role_id = await _create_role(role_key, permission_keys=["settings.manage_staff"])
    member_email = await _make_staff_with_role(role_key)
    owner_email = await _make_staff_with_role("administrator", is_owner=True)

    await _sign_in(client, member_email)
    assert (await client.get("/api/v1/staff")).status_code == 200

    await _sign_in(client, owner_email)
    owner_csrf = client.cookies.get("bunotiq_csrf")
    assert owner_csrf

    update = await client.put(
        f"/api/v1/roles/{role_id}/permissions",
        json={"permission_keys": []},
        headers={"X-CSRF-Token": owner_csrf},
    )
    assert update.status_code == 200, update.text

    await _sign_in(client, member_email)
    assert (await client.get("/api/v1/staff")).status_code == 403


async def test_changing_a_members_roles_revokes_their_sessions(
    client: AsyncClient,
) -> None:
    """A role change revokes the member's sessions (F-03).

    The change takes effect immediately rather than at their next login.
    """
    cashier_email = await _make_staff_with_role("cashier")
    owner_email = await _make_staff_with_role("administrator", is_owner=True)

    await _sign_in(client, cashier_email)
    assert (await client.get("/api/v1/auth/session")).status_code == 200

    await _sign_in(client, owner_email)
    owner_csrf = client.cookies.get("bunotiq_csrf")
    assert owner_csrf

    async with AsyncSessionLocal() as session:
        member = (
            await session.execute(
                select(StaffMember).where(StaffMember.email == cashier_email)
            )
        ).scalar_one()
        member_id = member.id

    change = await client.post(
        f"/api/v1/staff/{member_id}/roles",
        json={"role_ids": [str(await _role_id("manager"))]},
        headers={"X-CSRF-Token": owner_csrf},
    )
    assert change.status_code == 200, change.text

    # The cashier's old session is dead.
    await _sign_in(client, cashier_email)
    response = await client.get("/api/v1/staff")
    assert response.status_code == 403


# --- The catalogue is the single source of truth ------------------------------


def test_an_unknown_permission_key_is_refused_at_import_time() -> None:
    """A typo in a permission key is a startup failure, not a hole.

    `RequirePermission` validates the key when the dependency is
    constructed, which happens while the module is imported.
    """
    from app.dependencies.auth import RequirePermission

    with pytest.raises(ValueError, match="Unknown permission key"):
        RequirePermission("settings.manage_staffs")


def test_a_known_permission_key_is_accepted() -> None:
    """A real key builds the dependency without complaint."""
    from app.dependencies.auth import RequirePermission

    assert RequirePermission("settings.manage_staff").permission_key == (
        "settings.manage_staff"
    )


def test_the_clinical_notes_permission_is_its_own_key() -> None:
    """DEC-9: clinical notes are separate from the prescription permission."""
    from app.core.permissions import CLINICAL_NOTES_PERMISSION, PERMISSION_KEYS

    assert CLINICAL_NOTES_PERMISSION == "prescriptions.clinical_notes.view"
    assert CLINICAL_NOTES_PERMISSION in PERMISSION_KEYS
    assert "prescriptions.view" in PERMISSION_KEYS
    assert CLINICAL_NOTES_PERMISSION != "prescriptions.view"
