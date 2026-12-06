"""The catalogue reference data.

The rules under test:

- every reference list returns **every** row — the frontend shows 6 of the
  10 categories, 5 of the 6 brands and 5 of the 8 units, and the API must
  serve the full set (api-contracts §3.7),
- a duplicate code is `409 reference.duplicate`,
- a delete is a **soft** delete: the row stays, because a historical sale
  line points at it,
- creating a reference row needs `inventory.manage_categories`.
"""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.main import create_app
from app.models.roles import Role
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


async def _client_with_permissions(permission_keys: list[str]):
    """A client whose role holds exactly the given permissions.

    A role is created per call, so one test's permissions never leak into
    another's. The account is committed, so it needs a unique email.
    """
    from app.models.permissions import Permission
    from app.models.role_permissions import RolePermission

    email = f"cat-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        permissions = (
            (
                await session.execute(
                    select(Permission).where(
                        Permission.permission_key.in_(permission_keys)
                    )
                )
            )
            .scalars()
            .all()
        )

        role = Role(
            role_key=f"test-{uuid.uuid4().hex[:8]}",
            name="Test Role",
            is_system=False,
            is_active=True,
        )
        session.add(role)
        await session.flush()

        for permission in permissions:
            session.add(
                RolePermission(
                    role_id=role.id,
                    permission_id=permission.id,
                    granted_by=None,
                )
            )

        member = StaffMember(
            staff_code=f"CAT-{uuid.uuid4().hex[:8]}",
            full_name="Catalogue Tester",
            email=email,
            password_hash=hash_password(PASSWORD),
            language="en",
            status="active",
            is_owner=False,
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

    client = AsyncClient(
        transport=ASGITransport(app=create_app()),
        base_url="http://testserver",
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    csrf = login.json()["csrf_token"]
    return client, {"X-CSRF-Token": csrf}


# --- the seeded reference data ------------------------------------------------


@pytest.mark.asyncio
async def test_categories_returns_all_ten_seeded(owner_client) -> None:
    """Every category, not the truncated six."""
    client, _headers = owner_client
    response = await client.get("/api/v1/categories")

    assert response.status_code == 200, response.text
    rows = response.json()
    assert len(rows) == 10

    codes = {row["code"] for row in rows}
    assert "ANALGESIC" in codes
    assert "ANTIBIOTIC" in codes
    assert len(codes) == 10


@pytest.mark.asyncio
async def test_brands_returns_all_seeded(owner_client) -> None:
    """Every brand, not the truncated five."""
    client, _headers = owner_client
    response = await client.get("/api/v1/brands")

    assert response.status_code == 200, response.text
    assert len(response.json()) == 6


@pytest.mark.asyncio
async def test_units_returns_all_seeded(owner_client) -> None:
    """Every unit, not the truncated five."""
    client, _headers = owner_client
    response = await client.get("/api/v1/units")

    assert response.status_code == 200, response.text
    rows = response.json()
    assert len(rows) == 8

    by_code = {row["code"]: row for row in rows}
    assert by_code["PCS"]["base_unit"] is True
    assert by_code["BOX"]["is_packaging"] is True
    assert by_code["PCS"]["is_packaging"] is False


@pytest.mark.asyncio
async def test_medicine_forms_returns_all_seeded(owner_client) -> None:
    """Every dosage form."""
    client, _headers = owner_client
    response = await client.get("/api/v1/medicine-forms")

    assert response.status_code == 200, response.text
    rows = response.json()
    assert len(rows) == 8

    names = {row["name"] for row in rows}
    assert "Capsule" in names
    assert "Tablet" in names
    assert "Syrup" in names


@pytest.mark.asyncio
async def test_manufacturers_returns_the_seeded_list(owner_client) -> None:
    """Every manufacturer."""
    client, _headers = owner_client
    response = await client.get("/api/v1/manufacturers")

    assert response.status_code == 200, response.text
    assert len(response.json()) >= 1


@pytest.mark.asyncio
async def test_reference_lists_are_paginated_free_and_complete(owner_client) -> None:
    """A reference list is never truncated by a page size."""
    client, _headers = owner_client
    response = await client.get("/api/v1/categories")

    assert response.status_code == 200
    assert len(response.json()) == 10


# --- writing reference data ---------------------------------------------------


@pytest.mark.asyncio
async def test_creating_a_category(owner_client) -> None:
    """A category can be created."""
    client, headers = owner_client
    code = f"CAT{uuid.uuid4().hex[:8].upper()}"

    response = await client.post(
        "/api/v1/categories",
        json={"code": code, "name": "Test Category"},
        headers=headers,
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["code"] == code
    assert body["name"] == "Test Category"
    assert body["is_active"] is True


@pytest.mark.asyncio
async def test_a_duplicate_category_code_is_a_conflict(owner_client) -> None:
    """A duplicate code is `409 reference.duplicate`."""
    client, headers = owner_client
    code = f"CAT{uuid.uuid4().hex[:8].upper()}"
    payload = {"code": code, "name": "First"}

    first = await client.post("/api/v1/categories", json=payload, headers=headers)
    assert first.status_code == 201, first.text

    second = await client.post(
        "/api/v1/categories",
        json={"code": code, "name": "Second"},
        headers=headers,
    )

    assert second.status_code == 409, second.text
    assert second.json()["error"]["code"] == "reference.duplicate"


@pytest.mark.asyncio
async def test_editing_a_category(owner_client) -> None:
    """A category can be edited."""
    client, headers = owner_client
    code = f"CAT{uuid.uuid4().hex[:8].upper()}"

    created = await client.post(
        "/api/v1/categories",
        json={"code": code, "name": "Before"},
        headers=headers,
    )
    category_id = created.json()["id"]

    response = await client.patch(
        f"/api/v1/categories/{category_id}",
        json={"name": "After"},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["name"] == "After"
    # The code is untouched by a partial update.
    assert response.json()["code"] == code


@pytest.mark.asyncio
async def test_deleting_a_category_is_a_soft_delete(owner_client) -> None:
    """A deleted category disappears from the list but the row stays."""
    client, headers = owner_client
    code = f"CAT{uuid.uuid4().hex[:8].upper()}"

    created = await client.post(
        "/api/v1/categories",
        json={"code": code, "name": "Doomed"},
        headers=headers,
    )
    category_id = created.json()["id"]

    response = await client.delete(f"/api/v1/categories/{category_id}", headers=headers)
    assert response.status_code == 204, response.text

    listed = await client.get("/api/v1/categories")
    assert all(row["id"] != category_id for row in listed.json())

    # The row itself is still there — a historical sale line points at it.
    async with AsyncSessionLocal() as session:
        from app.models.categories import Category

        row = (
            await session.execute(
                select(Category).where(Category.id == uuid.UUID(category_id))
            )
        ).scalar_one()
        assert row.deleted_at is not None
        assert row.is_active is False


@pytest.mark.asyncio
async def test_a_deleted_category_releases_its_code(owner_client) -> None:
    """A soft-deleted code can be re-used."""
    client, headers = owner_client
    code = f"CAT{uuid.uuid4().hex[:8].upper()}"

    created = await client.post(
        "/api/v1/categories",
        json={"code": code, "name": "Doomed"},
        headers=headers,
    )
    await client.delete(f"/api/v1/categories/{created.json()['id']}", headers=headers)

    recreated = await client.post(
        "/api/v1/categories",
        json={"code": code, "name": "Reborn"},
        headers=headers,
    )

    assert recreated.status_code == 201, recreated.text


@pytest.mark.asyncio
async def test_creating_a_category_without_the_permission_is_denied() -> None:
    """Creating reference data needs `inventory.manage_categories`."""
    client, headers = await _client_with_permissions(["inventory.view_medicines"])

    response = await client.post(
        "/api/v1/categories",
        json={"code": "NOPE", "name": "Nope"},
        headers=headers,
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


@pytest.mark.asyncio
async def test_a_write_without_the_csrf_token_is_refused(owner_client) -> None:
    """A cookie-authenticated write needs the CSRF token."""
    client, _headers = owner_client

    response = await client.post(
        "/api/v1/categories",
        json={"code": "NOCSRF", "name": "No CSRF"},
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"


@pytest.mark.asyncio
async def test_units_and_forms_can_be_created(owner_client) -> None:
    """The other reference tables behave the same way."""
    client, headers = owner_client

    unit = await client.post(
        "/api/v1/units",
        json={
            "code": f"U{uuid.uuid4().hex[:6].upper()}",
            "name": "Test Unit",
            "base_unit": True,
        },
        headers=headers,
    )
    assert unit.status_code == 201, unit.text
    assert unit.json()["base_unit"] is True

    form = await client.post(
        "/api/v1/medicine-forms",
        json={
            "code": f"F{uuid.uuid4().hex[:6].upper()}",
            "name": "Test Form",
        },
        headers=headers,
    )
    assert form.status_code == 201, form.text
    assert form.json()["is_unit_dispensed"] is True


@pytest.mark.asyncio
async def test_a_unit_can_be_edited_and_soft_deleted(owner_client) -> None:
    """A unit goes through the same edit and delete path."""
    client, headers = owner_client
    code = f"U{uuid.uuid4().hex[:6].upper()}"

    created = await client.post(
        "/api/v1/units",
        json={"code": code, "name": "Before"},
        headers=headers,
    )
    unit_id = created.json()["id"]

    edited = await client.patch(
        f"/api/v1/units/{unit_id}", json={"name": "After"}, headers=headers
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["name"] == "After"

    deleted = await client.delete(f"/api/v1/units/{unit_id}", headers=headers)
    assert deleted.status_code == 204, deleted.text

    listed = await client.get("/api/v1/units")
    assert all(row["id"] != unit_id for row in listed.json())
