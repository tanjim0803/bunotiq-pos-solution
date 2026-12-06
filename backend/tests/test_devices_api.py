"""Device registration and approval.

The rules under test:

- the raw device key is returned **once**, at registration, and only its
  hash is stored,
- a device starts **pending** and must be approved before it may operate,
- approval needs `devices.approve` and revocation needs `devices.revoke`,
- a revoked device cannot be re-approved — it has to be registered again,
  so the revocation stays on the record.
"""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.crypto import hash_secret
from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.main import create_app
from app.models.devices import Device
from app.models.roles import Role
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


async def _owner_client() -> tuple[AsyncClient, dict[str, str]]:
    """A client signed in as the owner, plus the CSRF headers."""
    email = f"dev-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        role = (
            await session.execute(select(Role).where(Role.role_key == "administrator"))
        ).scalar_one()

        member = StaffMember(
            staff_code=f"DEV-{uuid.uuid4().hex[:8]}",
            full_name="Device Owner",
            email=email,
            password_hash=hash_password(PASSWORD),
            language="en",
            status="active",
            is_owner=True,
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

    return client, {"X-CSRF-Token": login.json()["csrf_token"]}


async def test_registering_a_device_returns_the_raw_key_once() -> None:
    """The key is in the registration response."""
    client, headers = await _owner_client()

    response = await client.post(
        "/api/v1/devices",
        json={"device_name": "Front Counter", "device_type": "pos"},
        headers=headers,
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["device_key"]
    assert body["status"] == "pending"

    await client.aclose()


async def test_only_the_hash_of_the_key_is_stored() -> None:
    """The raw key is not in the database."""
    client, headers = await _owner_client()

    response = await client.post(
        "/api/v1/devices",
        json={"device_name": "Front Counter", "device_type": "pos"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    raw_key = response.json()["device_key"]
    device_id = response.json()["id"]

    async with AsyncSessionLocal() as session:
        device = (
            await session.execute(select(Device).where(Device.id == device_id))
        ).scalar_one()
        assert device.device_key_hash == hash_secret(raw_key)
        assert raw_key not in device.device_key_hash

    await client.aclose()


async def test_a_registered_device_is_pending() -> None:
    """A device starts pending and cannot operate until it is approved."""
    client, headers = await _owner_client()

    response = await client.post(
        "/api/v1/devices",
        json={"device_name": "Back Counter", "device_type": "tablet"},
        headers=headers,
    )

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "pending"

    await client.aclose()


async def test_approving_a_device_makes_it_active() -> None:
    """The owner approves a device."""
    client, headers = await _owner_client()

    registered = await client.post(
        "/api/v1/devices",
        json={"device_name": "Stock Room", "device_type": "pos"},
        headers=headers,
    )
    assert registered.status_code == 201, registered.text
    device_id = registered.json()["id"]

    approved = await client.post(
        f"/api/v1/devices/{device_id}/approve",
        json={},
        headers=headers,
    )

    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "active"
    assert approved.json()["approved_at"]

    await client.aclose()


async def test_revoking_a_device_marks_it_revoked() -> None:
    """The owner revokes a device."""
    client, headers = await _owner_client()

    registered = await client.post(
        "/api/v1/devices",
        json={"device_name": "Spare Terminal", "device_type": "pos"},
        headers=headers,
    )
    device_id = registered.json()["id"]

    await client.post(f"/api/v1/devices/{device_id}/approve", json={}, headers=headers)

    revoked = await client.post(
        f"/api/v1/devices/{device_id}/revoke",
        json={"reason": "Sold the terminal"},
        headers=headers,
    )

    assert revoked.status_code == 200, revoked.text
    assert revoked.json()["status"] == "revoked"
    assert revoked.json()["revocation_reason"] == "Sold the terminal"

    await client.aclose()


async def test_a_revoked_device_cannot_be_re_approved() -> None:
    """The revocation stays on the record.

    A revoked device has to be registered again, so there is no way to
    wipe the revocation by approving it once more.
    """
    client, headers = await _owner_client()

    registered = await client.post(
        "/api/v1/devices",
        json={"device_name": "Broken Terminal", "device_type": "pos"},
        headers=headers,
    )
    device_id = registered.json()["id"]

    await client.post(f"/api/v1/devices/{device_id}/approve", json={}, headers=headers)
    await client.post(
        f"/api/v1/devices/{device_id}/revoke",
        json={"reason": "Stolen"},
        headers=headers,
    )

    re_approved = await client.post(
        f"/api/v1/devices/{device_id}/approve", json={}, headers=headers
    )

    assert re_approved.status_code == 403
    assert re_approved.json()["error"]["code"] == "device.revoked"

    await client.aclose()


async def test_the_device_list_shows_every_device() -> None:
    """The owner sees the devices."""
    client, headers = await _owner_client()

    await client.post(
        "/api/v1/devices",
        json={"device_name": "Listed Terminal", "device_type": "pos"},
        headers=headers,
    )

    response = await client.get("/api/v1/devices")

    assert response.status_code == 200, response.text
    assert any(device["device_name"] == "Listed Terminal" for device in response.json())

    await client.aclose()


async def test_reading_one_device_returns_it() -> None:
    """One device."""
    client, headers = await _owner_client()

    registered = await client.post(
        "/api/v1/devices",
        json={"device_name": "Single Terminal", "device_type": "pos"},
        headers=headers,
    )
    device_id = registered.json()["id"]

    response = await client.get(f"/api/v1/devices/{device_id}")

    assert response.status_code == 200, response.text
    assert response.json()["id"] == device_id

    await client.aclose()


async def test_an_unknown_device_is_not_found() -> None:
    """A device that does not exist is a 404."""
    client, _headers = await _owner_client()

    response = await client.get(f"/api/v1/devices/{uuid.uuid4()}")

    assert response.status_code == 404

    await client.aclose()


async def test_an_unsupported_device_type_is_refused() -> None:
    """The device type is checked against the documented set."""
    client, headers = await _owner_client()

    response = await client.post(
        "/api/v1/devices",
        json={"device_name": "Odd Terminal", "device_type": "toaster"},
        headers=headers,
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation.failed"

    await client.aclose()


async def test_registering_a_device_needs_a_session() -> None:
    """No session, no registration."""
    client = AsyncClient(
        transport=ASGITransport(app=create_app()),
        base_url="http://testserver",
    )

    response = await client.post(
        "/api/v1/devices",
        json={"device_name": "Anonymous Terminal", "device_type": "pos"},
    )

    assert response.status_code == 401
    await client.aclose()


async def test_registering_a_device_needs_a_csrf_token() -> None:
    """Registration is a write."""
    client, _headers = await _owner_client()

    response = await client.post(
        "/api/v1/devices",
        json={"device_name": "No Token Terminal", "device_type": "pos"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "auth.csrf_failed"

    await client.aclose()


@pytest.mark.parametrize("status_filter", ["pending", "active", "revoked"])
async def test_the_device_list_can_be_filtered(status_filter: str) -> None:
    """The list takes a status filter."""
    client, _headers = await _owner_client()

    response = await client.get(f"/api/v1/devices?status={status_filter}")

    assert response.status_code == 200, response.text
    assert all(device["status"] == status_filter for device in response.json())

    await client.aclose()
