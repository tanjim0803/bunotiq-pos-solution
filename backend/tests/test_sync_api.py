"""The sync layer — the server's half of the offline protocol.

The rules under test, and the ones that matter most:

- **Exactly-once.** Pushing the same operation twice yields **one**
  server-side effect and two identical acknowledgements. The second push
  answers `already_processed` and returns the **previous** result.
- **An altered payload is a conflict**, never a reprocessing. The client's
  `payload_hash` is compared with the hash the server recomputes from the
  received payload.
- **A revoked device is rejected at the door** — before any operation is
  applied.
- **A partial batch failure does not lose the operations that succeeded.**
- **A conflict is never auto-resolved.** It stays visible for a manager.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.pos_fixtures import (
    payment_method_ids,
    seed_batch,
    seed_medicine,
    seed_stock,
    unit_ids,
)

from app.core.crypto import hash_secret
from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.main import create_app
from app.models.devices import Device
from app.models.roles import Role
from app.models.sales import Sale
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole
from app.models.staff_sessions import StaffSession
from app.models.sync_operations import SyncOperation
from app.services.sync_service import canonical_payload_hash

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


async def _staff_with_role(role_key: str) -> str:
    """Create a staff account holding one role, and return its email.

    The account is **committed**, so it needs a unique email.
    """
    email = f"sync-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        role = (
            await session.execute(select(Role).where(Role.role_key == role_key))
        ).scalar_one()

        member = StaffMember(
            staff_code=f"SYNC-{uuid.uuid4().hex[:8]}",
            full_name=f"Test {role_key}",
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

    return email


async def _sign_in(email: str) -> tuple[AsyncClient, dict[str, str]]:
    """Sign in as a staff member and return the client and its headers.

    The client is **not** closed on return — the caller owns it and must
    close it. The helper is used as an async context manager.
    """
    http_client = AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    )
    response = await http_client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text

    csrf_token = response.json()["csrf_token"]
    return http_client, {"X-CSRF-Token": csrf_token}


async def _register_device(
    client: AsyncClient,
    headers: dict[str, str],
    *,
    approve: bool = True,
    offline_enabled: bool = True,
) -> tuple[str, str]:
    """Register a device and return its id and its raw key.

    The raw key is returned **once**, at registration — only its hash is
    stored.
    """
    response = await client.post(
        "/api/v1/devices",
        json={"device_name": f"Till {uuid.uuid4().hex[:6]}", "device_type": "pos"},
        headers=headers,
    )
    assert response.status_code == 201, response.text

    body = response.json()
    device_id = body["id"]
    device_key = body["device_key"]

    if approve:
        approve_response = await client.post(
            f"/api/v1/devices/{device_id}/approve",
            json={"approved_by_note": "Pilot terminal"},
            headers=headers,
        )
        assert approve_response.status_code == 200, approve_response.text

    if offline_enabled:
        async with AsyncSessionLocal() as session:
            device = (
                await session.execute(
                    select(Device).where(Device.id == uuid.UUID(device_id))
                )
            ).scalar_one()
            device.is_offline_enabled = True
            await session.commit()

    return device_id, device_key


async def _owner_session_id(email: str) -> uuid.UUID:
    """The id of the newest session belonging to a staff member.

    The newest is looked for whether or not it is live — a revocation
    test needs to find the session that the revocation killed.
    """
    async with AsyncSessionLocal() as session:
        member = (
            await session.execute(select(StaffMember).where(StaffMember.email == email))
        ).scalar_one()
        row = (
            (
                await session.execute(
                    select(StaffSession)
                    .where(StaffSession.staff_member_id == member.id)
                    .order_by(StaffSession.issued_at.desc())
                )
            )
            .scalars()
            .first()
        )
        assert row is not None
        return row.id


async def _sale_payload(
    *,
    quantity: str = "2.000",
    medicine_id: str | None = None,
    batch_id: str | None = None,
) -> dict:
    """A checkout payload, as an offline client would send it.

    It carries **intent only** — which medicine, which batch, which
    quantity, which unit, which tender. No price, because the server
    recomputes it.
    """
    if medicine_id is None:
        medicine_id = await seed_medicine()
    if batch_id is None:
        batch_id = await seed_batch(medicine_id)
        await seed_stock(batch_id, on_hand="100")

    units = await unit_ids()
    methods = await payment_method_ids()

    return {
        "local_sale_id": str(uuid.uuid4()),
        "customer_id": None,
        "location_id": None,
        "items": [
            {
                "medicine_id": medicine_id,
                "batch_id": batch_id,
                "quantity": quantity,
                "unit_id": units["PCS"],
                "discount_percent": "0.0000",
            }
        ],
        "payments": [
            {
                "payment_method_id": methods["mobile_banking"],
                "amount": "100.00",
                "reference_number": f"MB-{uuid.uuid4().hex[:8].upper()}",
            },
        ],
    }


def _operation(
    payload: dict,
    *,
    operation_id: uuid.UUID | None = None,
    idempotency_key: str | None = None,
    payload_hash: str | None = None,
    operation_type: str = "sale.create",
    schema_version: int = 1,
) -> dict:
    """One outbox operation, in the shape the contract fixes."""
    return {
        "operation_id": str(operation_id or uuid.uuid4()),
        "operation_type": operation_type,
        "schema_version": schema_version,
        "client_created_at": datetime.now(UTC).isoformat(),
        "idempotency_key": idempotency_key or str(uuid.uuid4()),
        "payload_hash": payload_hash or canonical_payload_hash(payload),
        "payload": payload,
    }


async def _push(
    client: AsyncClient,
    device_key: str,
    operations: list[dict],
    *,
    headers: dict[str, str] | None = None,
) -> dict:
    """Push a batch of operations.

    The push is a write on a cookie-authenticated route, so it needs the
    double-submit CSRF token. The token is read from the cookie the
    server set at login, which is what the browser does.
    """
    csrf = read_cookie(client, CSRF_COOKIE_NAME)
    response = await client.post(
        "/api/v1/sync/push",
        json={"operations": operations},
        headers={
            "X-Device-Key": device_key,
            "Idempotency-Key": str(uuid.uuid4()),
            "X-CSRF-Token": csrf,
            **(headers or {}),
        },
    )
    assert response.status_code == 202, response.text
    return response.json()["data"]


#: The name of the CSRF cookie the server sets.
CSRF_COOKIE_NAME = "bunotiq_csrf"


def read_cookie(client: AsyncClient, name: str) -> str:
    """The value of a cookie the client is holding.

    The CSRF cookie is deliberately readable by the browser — it is not a
    credential, it is the proof that the page could read the cookie.
    """
    for cookie in client.cookies.jar:
        if cookie.name == name:
            return cookie.value or ""
    return ""


# --- the payload hash --------------------------------------------------------


def test_the_payload_hash_is_canonical() -> None:
    """Two payloads with the same content hash the same, whatever the key order."""
    left = {"b": 2, "a": 1}
    right = {"a": 1, "b": 2}
    assert canonical_payload_hash(left) == canonical_payload_hash(right)
    assert canonical_payload_hash(left).startswith("sha256:")


def test_an_altered_payload_hashes_differently() -> None:
    """One changed value changes the hash."""
    assert canonical_payload_hash({"a": 1}) != canonical_payload_hash({"a": 2})


# --- the push ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_push_applies_the_sale(owner_client) -> None:
    """An offline sale becomes a real sale, with a server-minted invoice number."""
    client, headers = owner_client
    device_id, device_key = await _register_device(client, headers)
    payload = await _sale_payload()

    result = await _push(client, device_key, [_operation(payload)])

    assert result["accepted"] == 1
    assert result["results"][0]["result_status"] == "accepted"

    reference = result["results"][0]["server_reference"]
    assert reference["sale_number"].startswith("PH")
    assert reference["sale_id"] == reference["entity_id"]

    async with AsyncSessionLocal() as session:
        sale = (
            await session.execute(
                select(Sale).where(Sale.id == uuid.UUID(reference["sale_id"]))
            )
        ).scalar_one()
        # The sale is **offline-sourced** and carries the client's UUID.
        assert sale.source == "offline"
        assert str(sale.local_sale_id) == payload["local_sale_id"]
        assert str(sale.device_id) == device_id


@pytest.mark.asyncio
async def test_the_server_recomputes_the_price(owner_client) -> None:
    """A client-sent price changes nothing — the server recomputes it."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)
    payload = await _sale_payload()
    # A tampered price, in a field the server does not read.
    payload["items"][0]["unit_price"] = "0.01"
    payload["total"] = "0.02"

    result = await _push(client, device_key, [_operation(payload)])

    assert result["results"][0]["result_status"] == "accepted"

    async with AsyncSessionLocal() as session:
        sale = (
            await session.execute(
                select(Sale).where(
                    Sale.id
                    == uuid.UUID(result["results"][0]["server_reference"]["sale_id"])
                )
            )
        ).scalar_one()
        # The medicine sells at 12.50, so two of them are 25.00 — not the
        # 0.02 the client claimed.
        assert sale.grand_total == Decimal("25.00")


@pytest.mark.asyncio
async def test_a_duplicate_push_is_already_processed(owner_client) -> None:
    """The same operation twice yields **one** sale and two acknowledgements."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)
    payload = await _sale_payload()
    operation = _operation(payload)

    first = await _push(client, device_key, [operation])
    second = await _push(client, device_key, [operation])

    assert first["results"][0]["result_status"] == "accepted"
    assert second["results"][0]["result_status"] == "already_processed"
    assert second["already_processed"] == 1

    # The **same** sale — the previous result, returned unchanged.
    assert (
        second["results"][0]["server_reference"]["sale_id"]
        == first["results"][0]["server_reference"]["sale_id"]
    )
    assert (
        second["results"][0]["server_reference"]["sale_number"]
        == first["results"][0]["server_reference"]["sale_number"]
    )

    async with AsyncSessionLocal() as session:
        count = len(
            (
                await session.execute(
                    select(Sale).where(
                        Sale.local_sale_id == uuid.UUID(payload["local_sale_id"])
                    )
                )
            )
            .scalars()
            .all()
        )
        assert count == 1


@pytest.mark.asyncio
async def test_a_new_idempotency_key_with_the_same_operation_id_is_still_a_duplicate(
    owner_client,
) -> None:
    """The operation id is the second guard, so a new key cannot duplicate a sale."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)
    payload = await _sale_payload()
    operation_id = uuid.uuid4()

    first = await _push(
        client, device_key, [_operation(payload, operation_id=operation_id)]
    )
    # The client changed the idempotency key on the retry — a bug that
    # would otherwise create a second sale.
    second = await _push(
        client,
        device_key,
        [
            _operation(
                payload,
                operation_id=operation_id,
                idempotency_key=str(uuid.uuid4()),
            )
        ],
    )

    assert first["results"][0]["result_status"] == "accepted"
    assert second["results"][0]["result_status"] == "already_processed"

    async with AsyncSessionLocal() as session:
        count = len(
            (
                await session.execute(
                    select(Sale).where(
                        Sale.local_sale_id == uuid.UUID(payload["local_sale_id"])
                    )
                )
            )
            .scalars()
            .all()
        )
        assert count == 1


@pytest.mark.asyncio
async def test_an_altered_payload_is_a_conflict(owner_client) -> None:
    """A retried operation whose payload was altered is a **conflict**.

    It is never auto-resolved: it stays visible for a manager.
    """
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)
    payload = await _sale_payload()
    operation_id = uuid.uuid4()

    await _push(
        client,
        device_key,
        [_operation(payload, operation_id=operation_id)],
    )

    # The same operation id, an altered payload, and the **old** hash —
    # exactly the bug the hash exists to catch.
    altered = await _sale_payload(quantity="9.000")
    conflict = await _push(
        client,
        device_key,
        [
            _operation(
                altered,
                operation_id=operation_id,
                payload_hash=canonical_payload_hash(payload),
            )
        ],
    )

    assert conflict["conflict"] == 1
    result = conflict["results"][0]
    assert result["result_status"] == "conflict"
    assert result["error_code"] == "sync.payload_hash_mismatch"
    assert "expected" in result["error_params"]
    assert "received" in result["error_params"]


@pytest.mark.asyncio
async def test_a_hash_that_does_not_match_the_payload_is_a_conflict(
    owner_client,
) -> None:
    """A payload whose hash does not match the server's recomputation conflicts."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)
    payload = await _sale_payload()

    result = await _push(
        client,
        device_key,
        [_operation(payload, payload_hash="sha256:" + "0" * 64)],
    )

    assert result["results"][0]["result_status"] == "conflict"
    assert result["results"][0]["error_code"] == "sync.payload_hash_mismatch"


@pytest.mark.asyncio
async def test_an_unknown_operation_type_is_rejected(owner_client) -> None:
    """An unrecognised operation type is rejected, not silently dropped."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)
    payload = {"local_sale_id": str(uuid.uuid4())}

    result = await _push(
        client,
        device_key,
        [_operation(payload, operation_type="nonsense.operation")],
    )

    assert result["rejected"] == 1
    assert result["results"][0]["error_code"] == "sync.operation_unknown"


@pytest.mark.asyncio
async def test_a_newer_schema_version_is_rejected(owner_client) -> None:
    """A client whose payload schema is newer than the server's is refused."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)
    payload = await _sale_payload()

    result = await _push(
        client,
        device_key,
        [_operation(payload, schema_version=99)],
    )

    assert result["rejected"] == 1
    assert result["results"][0]["error_code"] == "sync.schema_version_unsupported"


@pytest.mark.asyncio
async def test_a_partial_batch_failure_keeps_the_successes(owner_client) -> None:
    """One operation failing does not undo the ones that succeeded."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)

    good_payload = await _sale_payload()
    bad_payload = await _sale_payload(quantity="999999.000")

    result = await _push(
        client,
        device_key,
        [
            _operation(good_payload),
            _operation(bad_payload),
        ],
    )

    statuses = {r["result_status"] for r in result["results"]}
    assert "accepted" in statuses
    assert "rejected" in statuses

    async with AsyncSessionLocal() as session:
        sale = (
            await session.execute(
                select(Sale).where(
                    Sale.local_sale_id == uuid.UUID(good_payload["local_sale_id"])
                )
            )
        ).scalar_one_or_none()
        assert sale is not None

        # The refused operation is **recorded**, not dropped.
        recorded = (
            (
                await session.execute(
                    select(SyncOperation).where(
                        SyncOperation.result_status == "rejected"
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(recorded) >= 1


@pytest.mark.asyncio
async def test_a_sale_that_cannot_be_posted_is_rejected_not_lost(owner_client) -> None:
    """A sale against no stock is rejected with a machine-readable code."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)

    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="1")

    payload = await _sale_payload(
        medicine_id=medicine_id, batch_id=batch_id, quantity="50.000"
    )

    result = await _push(client, device_key, [_operation(payload)])

    assert result["rejected"] == 1
    assert result["results"][0]["error_code"] == "stock.insufficient"


@pytest.mark.asyncio
async def test_a_revoked_device_is_rejected_at_the_door(owner_client) -> None:
    """A revoked device may not push — and it is told to purge its cache."""
    client, headers = owner_client
    device_id, device_key = await _register_device(client, headers)

    revoke = await client.post(
        f"/api/v1/devices/{device_id}/revoke",
        json={"reason": "Terminal returned to the supplier."},
        headers=headers,
    )
    assert revoke.status_code == 200, revoke.text

    payload = await _sale_payload()
    response = await client.post(
        "/api/v1/sync/push",
        json={"operations": [_operation(payload)]},
        headers={
            "X-Device-Key": device_key,
            "Idempotency-Key": str(uuid.uuid4()),
            "X-CSRF-Token": read_cookie(client, CSRF_COOKIE_NAME),
        },
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "device.revoked"


@pytest.mark.asyncio
async def test_an_unregistered_device_is_rejected(owner_client) -> None:
    """A device the server has never seen may not push."""
    client, _headers = owner_client
    payload = await _sale_payload()

    response = await client.post(
        "/api/v1/sync/push",
        json={"operations": [_operation(payload)]},
        headers={
            "X-Device-Key": hash_secret("never-registered"),
            "Idempotency-Key": str(uuid.uuid4()),
            "X-CSRF-Token": read_cookie(client, CSRF_COOKIE_NAME),
        },
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.asyncio
async def test_a_device_without_offline_enabled_may_not_push(owner_client) -> None:
    """An approved device that is not offline-enabled may not push."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(
        client, headers, offline_enabled=False
    )
    payload = await _sale_payload()

    response = await client.post(
        "/api/v1/sync/push",
        json={"operations": [_operation(payload)]},
        headers={
            "X-Device-Key": device_key,
            "Idempotency-Key": str(uuid.uuid4()),
            "X-CSRF-Token": read_cookie(client, CSRF_COOKIE_NAME),
        },
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "device.offline_not_enabled"


@pytest.mark.asyncio
async def test_a_push_without_an_idempotency_key_is_refused(owner_client) -> None:
    """The batch key is required — a retried push must be identifiable."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)
    payload = await _sale_payload()

    response = await client.post(
        "/api/v1/sync/push",
        json={"operations": [_operation(payload)]},
        headers={
            "X-Device-Key": device_key,
            "X-CSRF-Token": read_cookie(client, CSRF_COOKIE_NAME),
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_a_staff_member_without_sync_push_may_not_push(owner_client) -> None:
    """The push needs `sync.push`. An inventory clerk does not hold it.

    The clerk may **pull** the catalogue but may not push an operation,
    so a terminal they are signed into cannot alter the ledger.
    """
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)

    clerk_email = await _staff_with_role("inventory-clerk")
    clerk_client, clerk_headers = await _sign_in(clerk_email)

    try:
        payload = await _sale_payload()
        response = await clerk_client.post(
            "/api/v1/sync/push",
            json={"operations": [_operation(payload)]},
            headers={
                "X-Device-Key": device_key,
                "Idempotency-Key": str(uuid.uuid4()),
                **clerk_headers,
            },
        )
    finally:
        await clerk_client.aclose()

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission.denied"


@pytest.mark.asyncio
async def test_an_inventory_clerk_may_still_pull(owner_client) -> None:
    """The clerk may pull — the refusal above is about the push alone."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)

    clerk_email = await _staff_with_role("inventory-clerk")
    clerk_client, clerk_headers = await _sign_in(clerk_email)

    try:
        response = await clerk_client.get(
            "/api/v1/sync/pull",
            params={"resource_type": "medicines", "cursor": 0},
            headers={"X-Device-Key": device_key, **clerk_headers},
        )
    finally:
        await clerk_client.aclose()

    assert response.status_code == 200, response.text


# --- the pull ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_pull_returns_the_catalogue_and_a_cursor(owner_client) -> None:
    """A pull returns the changed records and a cursor to resume from."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)

    response = await client.get(
        "/api/v1/sync/pull",
        params={"resource_type": "medicines", "cursor": 0},
        headers={"X-Device-Key": device_key},
    )
    assert response.status_code == 200, response.text

    body = response.json()["data"]
    assert body["resource_type"] == "medicines"
    assert body["next_cursor"] >= 0
    assert isinstance(body["records"], list)

    # The cursor is recorded server-side.
    status_response = await client.get(
        "/api/v1/sync/status", headers={"X-Device-Key": device_key}
    )
    assert status_response.status_code == 200, status_response.text
    cursors = status_response.json()["data"]["cursors"]
    assert any(c["resource_type"] == "medicines" for c in cursors)


@pytest.mark.asyncio
async def test_a_pull_of_an_unknown_resource_type_is_refused(owner_client) -> None:
    """An unknown resource type is a validation failure, not an empty list."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)

    response = await client.get(
        "/api/v1/sync/pull",
        params={"resource_type": "prescriptions", "cursor": 0},
        headers={"X-Device-Key": device_key},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_a_pull_never_returns_clinical_data(owner_client) -> None:
    """Prescriptions are not a pullable resource type at all (F-110)."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)

    response = await client.get(
        "/api/v1/sync/pull",
        params={"resource_type": "prescriptions", "cursor": 0},
        headers={"X-Device-Key": device_key},
    )

    assert response.status_code == 422


# --- the status --------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_status_reports_the_device_and_its_cursors(owner_client) -> None:
    """The status endpoint answers the header indicator's question."""
    client, headers = owner_client
    device_id, device_key = await _register_device(client, headers)

    response = await client.get(
        "/api/v1/sync/status", headers={"X-Device-Key": device_key}
    )
    assert response.status_code == 200, response.text

    body = response.json()["data"]
    assert body["device_id"] == device_id
    assert body["status"] == "active"
    assert body["is_offline_enabled"] is True
    assert body["pending_operations"] == 0
    assert body["failed_operations"] == 0
    assert body["conflicted_operations"] == 0


@pytest.mark.asyncio
async def test_the_status_counts_the_refusals(owner_client) -> None:
    """A refused operation is visible in the counts — it never disappears."""
    client, headers = owner_client
    _device_id, device_key = await _register_device(client, headers)
    payload = await _sale_payload(quantity="999999.000")

    await _push(client, device_key, [_operation(payload)])

    response = await client.get(
        "/api/v1/sync/status", headers={"X-Device-Key": device_key}
    )
    body = response.json()["data"]
    assert body["failed_operations"] == 1
    assert body["pending_operations"] == 1


# --- the conflict list -------------------------------------------------------


@pytest.mark.asyncio
async def test_the_conflicts_are_listed_for_a_manager(owner_client) -> None:
    """A conflict stays visible, with enough context to decide."""
    client, headers = owner_client
    device_id, device_key = await _register_device(client, headers)
    payload = await _sale_payload()

    await _push(
        client,
        device_key,
        [_operation(payload, payload_hash="sha256:" + "0" * 64)],
    )

    # The list is filtered by device, because the database is shared
    # state that outlives a single test.
    response = await client.get(
        "/api/v1/sync/conflicts", params={"device_id": device_id}
    )
    assert response.status_code == 200, response.text

    conflicts = response.json()["data"]
    assert len(conflicts) == 1
    assert conflicts[0]["result_status"] == "conflict"
    assert conflicts[0]["error_code"] == "sync.payload_hash_mismatch"
    assert conflicts[0]["operation_type"] == "sale.create"
    assert conflicts[0]["device_id"] == device_id
    assert "client_created_at" in conflicts[0]
    assert "processed_at" in conflicts[0]


# --- the session-to-device binding ------------------------------------------


@pytest.mark.asyncio
async def test_syncing_binds_the_session_to_the_device(owner_client, owner) -> None:
    """The first sync through a terminal makes the session that terminal's.

    Without the binding, a revocation had nothing to sweep: the stolen
    terminal's sessions were never the device's sessions.
    """
    client, headers = owner_client
    device_id, device_key = await _register_device(client, headers)

    response = await client.get(
        "/api/v1/sync/status", headers={"X-Device-Key": device_key}
    )
    assert response.status_code == 200, response.text

    session_id = await _owner_session_id(owner["email"])
    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(StaffSession).where(StaffSession.id == session_id)
            )
        ).scalar_one()
        assert row.device_id == uuid.UUID(device_id)

    await client.aclose()


@pytest.mark.asyncio
async def test_a_revoked_device_takes_its_syncing_session_with_it(
    owner_client, owner
) -> None:
    """Revoking the terminal ends the session that was signed in on it."""
    client, headers = owner_client
    device_id, device_key = await _register_device(client, headers)

    await client.get("/api/v1/sync/status", headers={"X-Device-Key": device_key})

    revoke = await client.post(
        f"/api/v1/devices/{device_id}/revoke",
        json={"reason": "Terminal stolen from the counter."},
        headers=headers,
    )
    assert revoke.status_code == 200, revoke.text

    session_id = await _owner_session_id(owner["email"])
    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(StaffSession).where(StaffSession.id == session_id)
            )
        ).scalar_one()
        assert row.revoked_at is not None
        assert row.revoked_reason == "device_revoked"

    await client.aclose()


@pytest.mark.asyncio
async def test_a_session_may_not_sync_through_a_second_device(owner_client) -> None:
    """A session is bound to one terminal and stays bound.

    If it could wander, a stolen terminal's revocation could be dodged
    by moving the session to another terminal.
    """
    client, headers = owner_client
    _first_id, first_key = await _register_device(client, headers)
    _second_id, second_key = await _register_device(client, headers)

    await client.get("/api/v1/sync/status", headers={"X-Device-Key": first_key})

    response = await client.get(
        "/api/v1/sync/status", headers={"X-Device-Key": second_key}
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "sync.device_mismatch"

    await client.aclose()
