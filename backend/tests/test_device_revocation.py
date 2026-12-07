"""Revoking a device, rotating its key, and turning offline trading off.

The rules under test:

- revoking a device revokes the **live sessions bound to it** — a lost
  terminal must not keep a signed-in staff member working,
- a bulk revocation kills several terminals and their sessions in one
  operation, and says why,
- rotating a key replaces the credential and keeps the device, so a
  terminal whose *key* leaked is not thrown away needlessly,
- a revoked device cannot be re-keyed — it has to be registered again,
- offline trading may only be turned on for an **approved** device,
- every one of these is a write, so it needs a CSRF token, and each of
  them needs the right permission.
"""

import uuid
from datetime import UTC, datetime, timedelta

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
from app.models.staff_sessions import StaffSession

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


async def _register(
    client: AsyncClient,
    headers: dict[str, str],
    *,
    name: str = "Terminal",
) -> tuple[uuid.UUID, str]:
    """Register a device and return its id and its raw key."""
    response = await client.post(
        "/api/v1/devices",
        json={"device_name": name, "device_type": "pos"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return uuid.UUID(body["id"]), body["device_key"]


async def _approve(
    client: AsyncClient, headers: dict[str, str], device_id: uuid.UUID
) -> None:
    """Approve a device."""
    response = await client.post(
        f"/api/v1/devices/{device_id}/approve", json={}, headers=headers
    )
    assert response.status_code == 200, response.text


async def _bind_session(
    device_id: uuid.UUID, *, staff_member_id: uuid.UUID
) -> uuid.UUID:
    """Create a live staff session bound to a device.

    The row is written straight to the database rather than through the
    API: the login endpoint does not take a device, so the binding is
    exactly the thing the tests need to set up.
    """
    now = datetime.now(UTC)
    async with AsyncSessionLocal() as session:
        row = StaffSession(
            staff_member_id=staff_member_id,
            token_hash=hash_secret(uuid.uuid4().hex),
            issued_at=now,
            last_seen_at=now,
            expires_at=now + timedelta(hours=8),
            device_id=device_id,
        )
        session.add(row)
        await session.flush()
        await session.commit()
        return row.id


async def _session_row(session_id: uuid.UUID) -> StaffSession | None:
    """Read a session row back."""
    async with AsyncSessionLocal() as session:
        return (
            await session.execute(
                select(StaffSession).where(StaffSession.id == session_id)
            )
        ).scalar_one_or_none()


async def _owner_member_id() -> uuid.UUID:
    """The id of some staff member who can hold a session."""
    async with AsyncSessionLocal() as session:
        member = (await session.execute(select(StaffMember).limit(1))).scalar_one()
        return member.id


# --- Revoking a device kills the sessions bound to it ------------------------


async def test_revoking_a_device_revokes_its_live_sessions() -> None:
    """A lost terminal must not keep a signed-in staff member working.

    Refusing the terminal's sync calls is not enough: the person
    holding it can still open the POS on a session that is still valid.
    """
    client, headers = await _owner_client()
    device_id, _key = await _register(client, headers, name="Lost Terminal")
    session_id = await _bind_session(
        device_id, staff_member_id=await _owner_member_id()
    )

    revoked = await client.post(
        f"/api/v1/devices/{device_id}/revoke",
        json={"reason": "Terminal stolen from the counter"},
        headers=headers,
    )

    assert revoked.status_code == 200, revoked.text

    row = await _session_row(session_id)
    assert row is not None
    assert row.revoked_at is not None
    assert row.revoked_reason == "device_revoked"

    await client.aclose()


async def test_revoking_a_device_leaves_already_revoked_sessions_alone() -> None:
    """A session revoked for another reason keeps its own reason.

    The trail says why a session died. A device revocation must not
    overwrite a password-change revocation with a vague one.
    """
    client, headers = await _owner_client()
    device_id, _key = await _register(client, headers, name="Old Terminal")

    now = datetime.now(UTC)
    async with AsyncSessionLocal() as session:
        member = (await session.execute(select(StaffMember).limit(1))).scalar_one()
        row = StaffSession(
            staff_member_id=member.id,
            token_hash=hash_secret(uuid.uuid4().hex),
            issued_at=now,
            last_seen_at=now,
            expires_at=now + timedelta(hours=8),
            device_id=device_id,
            revoked_at=now,
            revoked_reason="password_changed",
        )
        session.add(row)
        await session.flush()
        await session.commit()
        session_id = row.id

    await client.post(
        f"/api/v1/devices/{device_id}/revoke",
        json={"reason": "Terminal retired"},
        headers=headers,
    )

    row = await _session_row(session_id)
    assert row is not None
    assert row.revoked_reason == "password_changed"

    await client.aclose()


async def test_revoking_a_device_leaves_other_devices_sessions_alone() -> None:
    """Only the sessions bound to the revoked device are killed."""
    client, headers = await _owner_client()
    revoked_id, _ = await _register(client, headers, name="Pulled Terminal")
    kept_id, _ = await _register(client, headers, name="Working Terminal")

    member_id = await _owner_member_id()
    revoked_session = await _bind_session(revoked_id, staff_member_id=member_id)
    kept_session = await _bind_session(kept_id, staff_member_id=member_id)

    await client.post(
        f"/api/v1/devices/{revoked_id}/revoke",
        json={"reason": "Gone"},
        headers=headers,
    )

    killed = await _session_row(revoked_session)
    survived = await _session_row(kept_session)
    assert killed is not None and killed.revoked_at is not None
    assert survived is not None and survived.revoked_at is None

    await client.aclose()


async def test_a_revoked_device_cannot_trade_offline() -> None:
    """Revoking a device also turns its offline permission off."""
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Offline Terminal")
    await _approve(client, headers, device_id)

    await client.post(
        f"/api/v1/devices/{device_id}/offline",
        json={"is_offline_enabled": True},
        headers=headers,
    )
    await client.post(
        f"/api/v1/devices/{device_id}/revoke",
        json={"reason": "Gone"},
        headers=headers,
    )

    response = await client.get(f"/api/v1/devices/{device_id}")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "revoked"
    assert response.json()["is_offline_enabled"] is False

    await client.aclose()


# --- Bulk revocation ---------------------------------------------------------


async def test_a_bulk_revocation_revokes_every_named_device() -> None:
    """Several terminals go at once."""
    client, headers = await _owner_client()
    first, _ = await _register(client, headers, name="Till One")
    second, _ = await _register(client, headers, name="Till Two")
    third, _ = await _register(client, headers, name="Untouched Till")

    response = await client.post(
        "/api/v1/devices/revoke-bulk",
        json={
            "device_ids": [str(first), str(second)],
            "reason": "The whole till area was stolen",
        },
        headers=headers,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["revoked_count"] == 2
    assert {device["id"] for device in body["devices"]} == {str(first), str(second)}

    remaining = await client.get(f"/api/v1/devices/{third}")
    assert remaining.json()["status"] == "pending"

    await client.aclose()


async def test_a_bulk_revocation_kills_the_sessions_on_every_device() -> None:
    """The sessions of every revoked device die with them."""
    client, headers = await _owner_client()
    first, _ = await _register(client, headers, name="Bulk One")
    second, _ = await _register(client, headers, name="Bulk Two")

    member_id = await _owner_member_id()
    first_session = await _bind_session(first, staff_member_id=member_id)
    second_session = await _bind_session(second, staff_member_id=member_id)

    response = await client.post(
        "/api/v1/devices/revoke-bulk",
        json={
            "device_ids": [str(first), str(second)],
            "reason": "The whole till area was stolen",
        },
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["sessions_revoked"] == 2

    for session_id in (first_session, second_session):
        row = await _session_row(session_id)
        assert row is not None and row.revoked_at is not None
        assert row.revoked_reason == "device_revoked"

    await client.aclose()


async def test_a_bulk_revocation_does_not_count_a_device_twice() -> None:
    """A device revoked in a hurry is not counted as newly revoked.

    Its sessions are still swept — a device revoked before the bulk
    operation existed may still have live sessions on it.
    """
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Already Gone")
    member_id = await _owner_member_id()
    session_id = await _bind_session(device_id, staff_member_id=member_id)

    await client.post(
        f"/api/v1/devices/{device_id}/revoke",
        json={"reason": "Gone first"},
        headers=headers,
    )
    await _bind_session(device_id, staff_member_id=member_id)

    response = await client.post(
        "/api/v1/devices/revoke-bulk",
        json={
            "device_ids": [str(device_id)],
            "reason": "Sweeping the till area again",
        },
        headers=headers,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["revoked_count"] == 0
    assert body["sessions_revoked"] == 1

    killed = await _session_row(session_id)
    assert killed is not None and killed.revoked_at is not None

    await client.aclose()


async def test_a_bulk_revocation_needs_a_reason() -> None:
    """The reason is required, and it has to be a real one.

    A bulk revocation kills several terminals at the same moment. The
    reason is the only record of why.
    """
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Till")

    response = await client.post(
        "/api/v1/devices/revoke-bulk",
        json={"device_ids": [str(device_id)], "reason": "no"},
        headers=headers,
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation.failed"

    await client.aclose()


async def test_a_bulk_revocation_needs_at_least_one_device() -> None:
    """An empty list is refused."""
    client, headers = await _owner_client()

    response = await client.post(
        "/api/v1/devices/revoke-bulk",
        json={"device_ids": [], "reason": "Nobody in particular"},
        headers=headers,
    )

    assert response.status_code == 422

    await client.aclose()


async def test_a_bulk_revocation_refuses_an_unknown_device() -> None:
    """One unknown id refuses the whole operation.

    Revoking half a list and failing on the rest is worse than
    refusing: the caller would not know what actually happened.
    """
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Real Terminal")
    missing = uuid.uuid4()

    response = await client.post(
        "/api/v1/devices/revoke-bulk",
        json={
            "device_ids": [str(device_id), str(missing)],
            "reason": "The whole till area was stolen",
        },
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert str(missing) in response.json()["error"]["params"]["device_ids"]

    remaining = await client.get(f"/api/v1/devices/{device_id}")
    assert remaining.json()["status"] == "pending"

    await client.aclose()


async def test_a_bulk_revocation_needs_a_csrf_token() -> None:
    """It is a write."""
    client, _headers = await _owner_client()
    device_id, _ = await _register(client, _headers, name="Till")

    response = await client.post(
        "/api/v1/devices/revoke-bulk",
        json={"device_ids": [str(device_id)], "reason": "The till was stolen"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "auth.csrf_failed"

    await client.aclose()


# --- Rotating a key ----------------------------------------------------------


async def test_rotating_a_key_returns_a_new_key() -> None:
    """The credential changes; the device does not."""
    client, headers = await _owner_client()
    device_id, old_key = await _register(client, headers, name="Keyed Terminal")
    await _approve(client, headers, device_id)

    response = await client.post(
        f"/api/v1/devices/{device_id}/rotate-key", headers=headers
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["device_key"]
    assert body["device_key"] != old_key
    assert body["status"] == "active"
    assert body["approved_at"]

    async with AsyncSessionLocal() as session:
        device = (
            await session.execute(select(Device).where(Device.id == device_id))
        ).scalar_one()
        assert device.device_key_hash == hash_secret(body["device_key"])
        assert device.device_key_hash != hash_secret(old_key)

    await client.aclose()


async def test_rotating_a_key_keeps_the_offline_permission() -> None:
    """The device keeps everything except its credential."""
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Offline Terminal")
    await _approve(client, headers, device_id)
    await client.post(
        f"/api/v1/devices/{device_id}/offline",
        json={"is_offline_enabled": True},
        headers=headers,
    )

    response = await client.post(
        f"/api/v1/devices/{device_id}/rotate-key", headers=headers
    )

    assert response.status_code == 200, response.text
    assert response.json()["is_offline_enabled"] is True

    await client.aclose()


async def test_rotating_a_key_does_not_kill_the_sessions() -> None:
    """The terminal is still legitimate — the sessions stay up.

    Rotating the key is the wrong operation for a lost terminal; it
    would leave the person holding it signed in.
    """
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Legitimate Terminal")
    member_id = await _owner_member_id()
    session_id = await _bind_session(device_id, staff_member_id=member_id)

    await client.post(f"/api/v1/devices/{device_id}/rotate-key", headers=headers)

    row = await _session_row(session_id)
    assert row is not None and row.revoked_at is None

    await client.aclose()


async def test_a_revoked_device_cannot_be_re_keyed() -> None:
    """A revoked device has to be registered again."""
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Gone Terminal")
    await client.post(
        f"/api/v1/devices/{device_id}/revoke",
        json={"reason": "Gone"},
        headers=headers,
    )

    response = await client.post(
        f"/api/v1/devices/{device_id}/rotate-key", headers=headers
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "device.revoked"

    await client.aclose()


async def test_rotating_a_key_needs_a_csrf_token() -> None:
    """It is a write."""
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Terminal")

    response = await client.post(f"/api/v1/devices/{device_id}/rotate-key")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "auth.csrf_failed"

    await client.aclose()


# --- The offline switch ------------------------------------------------------


async def test_offline_trading_can_be_turned_on_and_off() -> None:
    """The switch works both ways."""
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Offline Terminal")
    await _approve(client, headers, device_id)

    on = await client.post(
        f"/api/v1/devices/{device_id}/offline",
        json={"is_offline_enabled": True},
        headers=headers,
    )
    assert on.status_code == 200, on.text
    assert on.json()["is_offline_enabled"] is True

    off = await client.post(
        f"/api/v1/devices/{device_id}/offline",
        json={"is_offline_enabled": False},
        headers=headers,
    )
    assert off.status_code == 200, off.text
    assert off.json()["is_offline_enabled"] is False

    await client.aclose()


async def test_offline_trading_cannot_be_turned_on_before_approval() -> None:
    """Only an approved device may trade offline."""
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Pending Terminal")

    response = await client.post(
        f"/api/v1/devices/{device_id}/offline",
        json={"is_offline_enabled": True},
        headers=headers,
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "device.not_approved"

    await client.aclose()


async def test_offline_trading_can_be_turned_off_on_any_device() -> None:
    """Turning it off is always allowed.

    Stopping a terminal trading offline is never the wrong direction.
    """
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Pending Terminal")

    response = await client.post(
        f"/api/v1/devices/{device_id}/offline",
        json={"is_offline_enabled": False},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["is_offline_enabled"] is False

    await client.aclose()


async def test_the_offline_switch_needs_a_csrf_token() -> None:
    """It is a write."""
    client, headers = await _owner_client()
    device_id, _ = await _register(client, headers, name="Terminal")

    response = await client.post(
        f"/api/v1/devices/{device_id}/offline",
        json={"is_offline_enabled": True},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "auth.csrf_failed"

    await client.aclose()


# --- Permissions -------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/v1/devices/revoke-bulk", {"device_ids": [], "reason": "Anything"}),
    ],
)
async def test_the_bulk_route_needs_a_session(path: str, body: dict) -> None:
    """No session, no revocation."""
    client = AsyncClient(
        transport=ASGITransport(app=create_app()),
        base_url="http://testserver",
    )

    response = await client.post(path, json=body)

    assert response.status_code == 401
    await client.aclose()


async def test_the_offline_switch_needs_a_session() -> None:
    """No session, no switch."""
    client = AsyncClient(
        transport=ASGITransport(app=create_app()),
        base_url="http://testserver",
    )

    response = await client.post(
        f"/api/v1/devices/{uuid.uuid4()}/offline",
        json={"is_offline_enabled": True},
    )

    assert response.status_code == 401
    await client.aclose()
