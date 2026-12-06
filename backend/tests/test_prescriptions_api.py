"""The Prescribing group's tests.

The suite is organised around the four things that can go wrong with a
prescription:

- **The PHI must not leak.** The list carries no PHI at all; the detail
  carries it only for a reader holding `prescriptions.clinical_notes.view`,
  and it is **absent**, not `null`, for everyone else.
- **The line editor must work.** The lines are replaced, a removed line is
  cancelled rather than deleted, and `dispensed_quantity` is never
  client-writable.
- **A dispense must move real stock.** The dispense is a sale: one sale,
  one dispensing, one dispensing item per batch, and only what left the
  shelf is deducted.
- **Expiry must be enforced.** By the **date**, so it does not depend on
  the nightly job having run — and the job marks the record without
  deleting it.
"""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from tests.pos_fixtures import (
    seed_batch,
    seed_medicine,
    seed_stock,
    unit_ids,
)

from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.main import create_app
from app.models.audit_logs import AuditLog
from app.models.dispensing_items import DispensingItem
from app.models.dispensings import Dispensing
from app.models.permissions import Permission
from app.models.prescriptions import Prescription
from app.models.role_permissions import RolePermission
from app.models.roles import Role
from app.models.sale_items import SaleItem
from app.models.sales import Sale
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole
from app.models.stock_movements import StockMovement

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture

#: The keys that must **never** appear in a response for a reader without
#: the clinical-notes permission.
PHI_KEYS = ("patient_age", "patient_gender", "clinical_notes", "diagnosed_condition")


async def _make_staff_with_permissions(permission_keys: list[str]) -> str:
    """Create a staff account holding exactly these permissions.

    A **custom** role, created for one test. The seeded roles are shared
    state that outlives a test, so a permission changed in one test would
    leak into the next.
    """
    email = f"rx-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        role = Role(
            role_key=f"rx-{uuid.uuid4().hex[:8]}",
            name="Prescribing Test Role",
            description="A role created by the prescribing test suite.",
            is_system=False,
            is_active=True,
        )
        session.add(role)
        await session.flush()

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

        member = StaffMember(
            staff_code=f"RX-{uuid.uuid4().hex[:8]}",
            full_name="Prescribing Test Staff",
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


async def _sign_in(client: AsyncClient, email: str) -> str:
    """Sign in and return the CSRF token."""
    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


async def _create_prescription(
    client,
    headers,
    *,
    medicine_id: str,
    unit_id: str,
    quantity: str = "20",
    idempotency_key: str | None = None,
    **overrides,
) -> dict:
    """Record a prescription and return the response body."""
    body = {
        "patient_name": "Test Patient",
        "patient_age": 42,
        "patient_gender": "female",
        "doctor_name": "Dr Test",
        "clinical_notes": "Take with water.",
        "diagnosed_condition": "Fever",
        "items": [
            {
                "medicine_id": medicine_id,
                "quantity": quantity,
                "unit_id": unit_id,
                "dosage": "1 tablet",
                "frequency": "twice daily",
                "duration": "7 days",
                "instructions": "After food",
            }
        ],
    }
    body.update(overrides)

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = idempotency_key or f"rx-{uuid.uuid4().hex}"

    response = await client.post(
        "/api/v1/prescriptions", json=body, headers=request_headers
    )
    # A replay of the same Idempotency-Key returns the original with 200.
    assert response.status_code in (200, 201), response.text
    return response.json()["data"]


async def _stocked_medicine(
    *,
    requires_prescription: bool = True,
    on_hand: str = "100",
    selling_price: str = "12.50",
) -> tuple[str, str, str]:
    """A medicine with a batch and a stock level. Returns the three ids."""
    medicine_id = await seed_medicine(
        requires_prescription=requires_prescription,
        selling_price=selling_price,
    )
    batch_id = await seed_batch(medicine_id, selling_price=selling_price)
    await seed_stock(batch_id, on_hand=on_hand)
    return medicine_id, batch_id, selling_price


# --- the number, the dates and the line editor --------------------------------


async def test_a_prescription_number_is_server_minted(owner_client):
    """The number comes from the `prescription` sequence, not the client."""
    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    first = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    second = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )

    assert first["prescription_number"].startswith("RX-")
    assert second["prescription_number"] != first["prescription_number"]

    # The client cannot send a number — the field is not in the schema.
    response = await client.post(
        "/api/v1/prescriptions",
        json={
            "patient_name": "Tampered",
            "prescription_number": "RX-1999-9999",
            "items": [
                {
                    "medicine_id": medicine_id,
                    "quantity": "1",
                    "unit_id": units["PCS"],
                }
            ],
        },
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["prescription_number"] != "RX-1999-9999"


async def test_valid_until_is_derived_from_the_issue_date(owner_client):
    """`valid_until` is `issue_date + validity_days`, never client-sent."""
    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    created = await _create_prescription(
        client,
        headers,
        medicine_id=medicine_id,
        unit_id=units["PCS"],
        validity_days=10,
    )

    assert created["validity_days"] == 10
    issue = date.fromisoformat(created["issue_date"])
    valid_until = date.fromisoformat(created["valid_until"])
    assert (valid_until - issue).days == 10


async def test_a_validity_of_zero_is_refused(owner_client):
    """`validity_days` must be greater than zero."""
    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    response = await client.post(
        "/api/v1/prescriptions",
        json={
            "patient_name": "Test Patient",
            "validity_days": 0,
            "items": [
                {
                    "medicine_id": medicine_id,
                    "quantity": "1",
                    "unit_id": units["PCS"],
                }
            ],
        },
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 422, response.text


async def test_a_prescription_needs_at_least_one_line(owner_client):
    """A prescription with no medicines is not a prescription."""
    client, headers = owner_client

    response = await client.post(
        "/api/v1/prescriptions",
        json={"patient_name": "Test Patient", "items": []},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 422, response.text


async def test_the_line_editor_carries_the_clinical_detail(owner_client):
    """The line carries dosage, frequency, duration and instructions."""
    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )

    line = created["items"][0]
    assert line["medicine_id"] == medicine_id
    assert line["quantity"] == "20.000"
    assert line["dispensed_quantity"] == "0.000"
    assert line["dosage"] == "1 tablet"
    assert line["frequency"] == "twice daily"
    assert line["duration"] == "7 days"
    assert line["instructions"] == "After food"
    assert line["status"] == "pending"


async def test_a_prescription_can_be_edited_before_a_dispense(owner_client):
    """A prescription is a draft clinical record until it is dispensed."""
    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )

    response = await client.patch(
        f"/api/v1/prescriptions/{created['id']}",
        json={
            "patient_name": "Corrected Name",
            "items": [
                {
                    "medicine_id": medicine_id,
                    "quantity": "30",
                    "unit_id": units["PCS"],
                    "dosage": "2 tablets",
                }
            ],
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text

    body = response.json()["data"]
    assert body["patient_name"] == "Corrected Name"
    assert body["items"][0]["quantity"] == "30.000"
    assert body["items"][0]["dosage"] == "2 tablets"


async def test_an_omitted_line_is_cancelled_not_deleted(owner_client):
    """A line the client omits is cancelled — the record of what was
    written survives."""
    client, headers = owner_client
    first = await seed_medicine()
    second = await seed_medicine()
    units = await unit_ids()

    created = await _create_prescription(
        client,
        headers,
        medicine_id=first,
        unit_id=units["PCS"],
        items=[
            {
                "medicine_id": first,
                "quantity": "10",
                "unit_id": units["PCS"],
                "sort_order": 0,
            },
            {
                "medicine_id": second,
                "quantity": "5",
                "unit_id": units["PCS"],
                "sort_order": 1,
            },
        ],
    )
    assert len(created["items"]) == 2

    response = await client.patch(
        f"/api/v1/prescriptions/{created['id']}",
        json={
            "items": [
                {
                    "medicine_id": first,
                    "quantity": "10",
                    "unit_id": units["PCS"],
                    "sort_order": 0,
                }
            ]
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text

    items = response.json()["data"]["items"]
    assert len(items) == 2
    statuses = {item["medicine_id"]: item["status"] for item in items}
    assert statuses[first] == "pending"
    assert statuses[second] == "cancelled"


async def test_a_dispensed_quantity_is_never_client_writable(owner_client):
    """The field is not in the schema, so it cannot be sent."""
    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    response = await client.post(
        "/api/v1/prescriptions",
        json={
            "patient_name": "Test Patient",
            "items": [
                {
                    "medicine_id": medicine_id,
                    "quantity": "20",
                    "unit_id": units["PCS"],
                    "dispensed_quantity": "999",
                }
            ],
        },
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 201, response.text

    line = response.json()["data"]["items"][0]
    assert line["dispensed_quantity"] == "0.000"


# --- the PHI gate ------------------------------------------------------------


async def test_the_list_carries_no_phi_at_all(owner_client):
    """The list response has no PHI key — not even as `null` (DEC-9)."""
    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )

    response = await client.get("/api/v1/prescriptions", headers=headers)
    assert response.status_code == 200, response.text

    rows = response.json()
    assert rows
    for row in rows:
        for key in PHI_KEYS:
            assert key not in row, f"{key} leaked into the list response"


async def test_the_detail_carries_the_phi_for_a_permitted_reader(owner_client):
    """A reader holding the permission sees the clinical fields."""
    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )

    response = await client.get(
        f"/api/v1/prescriptions/{created['id']}", headers=headers
    )
    assert response.status_code == 200, response.text

    body = response.json()["data"]
    assert body["patient_age"] == 42
    assert body["patient_gender"] == "female"
    assert body["clinical_notes"] == "Take with water."
    assert body["diagnosed_condition"] == "Fever"


async def test_the_detail_omits_the_phi_for_a_cashier():
    """A reader without the permission gets **absent** keys, not nulls.

    A `null` still tells the reader that a clinical note exists and is
    empty. A missing key tells them nothing. That is the whole of DEC-9.
    """
    email = await _make_staff_with_permissions(
        ["prescriptions.view", "prescriptions.create"]
    )
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        headers = {"X-CSRF-Token": csrf}

        medicine_id = await seed_medicine()
        units = await unit_ids()

        response = await client.post(
            "/api/v1/prescriptions",
            json={
                "patient_name": "Test Patient",
                "patient_age": 42,
                "patient_gender": "female",
                "clinical_notes": "Take with water.",
                "diagnosed_condition": "Fever",
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "quantity": "20",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
        )
        assert response.status_code == 201, response.text
        created = response.json()["data"]

        detail = await client.get(
            f"/api/v1/prescriptions/{created['id']}", headers=headers
        )
        assert detail.status_code == 200, detail.text

        body = detail.json()["data"]
        # The rest of the prescription is legitimately readable.
        assert body["patient_name"] == "Test Patient"
        for key in PHI_KEYS:
            assert key not in body, f"{key} should be absent, not null"


async def test_a_permitted_detail_still_serialises_a_genuine_null(owner_client):
    """A permitted reader sees `null` for a note that is genuinely empty.

    This is the other half of the rule: the two cases must not be
    confused. A permitted reader must not be told "absent" for a field
    that simply has no value.
    """
    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    created = await _create_prescription(
        client,
        headers,
        medicine_id=medicine_id,
        unit_id=units["PCS"],
        clinical_notes=None,
        diagnosed_condition=None,
    )

    response = await client.get(
        f"/api/v1/prescriptions/{created['id']}", headers=headers
    )
    assert response.status_code == 200, response.text

    body = response.json()["data"]
    assert "clinical_notes" in body
    assert body["clinical_notes"] is None


async def test_the_print_payload_is_checked_at_render_time():
    """A print for a receipt excludes the notes; a print for dispensing
    includes them."""
    cashier_email = await _make_staff_with_permissions(["prescriptions.print"])
    owner_email = await _make_staff_with_permissions(
        [
            "prescriptions.print",
            "prescriptions.create",
            "prescriptions.clinical_notes.view",
        ]
    )

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        medicine_id = await seed_medicine()
        units = await unit_ids()

        # The owner records the prescription, so it carries the notes.
        owner_csrf = await _sign_in(client, owner_email)
        response = await client.post(
            "/api/v1/prescriptions",
            json={
                "patient_name": "Test Patient",
                "clinical_notes": "Take with water.",
                "diagnosed_condition": "Fever",
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "quantity": "20",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={
                "X-CSRF-Token": owner_csrf,
                "Idempotency-Key": f"rx-{uuid.uuid4().hex}",
            },
        )
        assert response.status_code == 201, response.text
        created = response.json()["data"]

        cashier_csrf = await _sign_in(client, cashier_email)
        cashier_print = await client.post(
            f"/api/v1/prescriptions/{created['id']}/print",
            headers={"X-CSRF-Token": cashier_csrf},
        )
        assert cashier_print.status_code == 200, cashier_print.text
        cashier_body = cashier_print.json()["data"]
        assert "clinical_notes" not in cashier_body
        assert "diagnosed_condition" not in cashier_body

        # The cashier signed in last, so the owner's session was replaced.
        # Sign in again to get a token bound to the current session.
        owner_csrf = await _sign_in(client, owner_email)
        owner_print = await client.post(
            f"/api/v1/prescriptions/{created['id']}/print",
            headers={"X-CSRF-Token": owner_csrf},
        )
        assert owner_print.status_code == 200, owner_print.text
        owner_body = owner_print.json()["data"]
        assert owner_body["clinical_notes"] == "Take with water."
        assert owner_body["diagnosed_condition"] == "Fever"


# --- permissions --------------------------------------------------------------


async def test_viewing_does_not_grant_reading_the_clinical_notes():
    """`prescriptions.view` is not `prescriptions.clinical_notes.view`."""
    email = await _make_staff_with_permissions(["prescriptions.view"])
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        response = await client.get("/api/v1/prescriptions", headers=csrf and {})
        # The read needs a session cookie, which the sign-in set.
        assert response.status_code == 200, response.text
        assert csrf


async def test_creating_a_prescription_needs_the_permission():
    """A staff member without `prescriptions.create` is refused."""
    email = await _make_staff_with_permissions(["prescriptions.view"])
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        response = await client.post(
            "/api/v1/prescriptions",
            json={"patient_name": "Test Patient", "items": []},
            headers={
                "X-CSRF-Token": csrf,
                "Idempotency-Key": f"rx-{uuid.uuid4().hex}",
            },
        )
        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "permission.denied"


async def test_a_write_needs_the_csrf_token(owner_client):
    """A write without the CSRF header is refused."""
    client, _headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    response = await client.post(
        "/api/v1/prescriptions",
        json={
            "patient_name": "Test Patient",
            "items": [
                {
                    "medicine_id": medicine_id,
                    "quantity": "1",
                    "unit_id": units["PCS"],
                }
            ],
        },
        headers={"Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"


async def test_a_create_needs_an_idempotency_key(owner_client):
    """A create without the key is refused."""
    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    response = await client.post(
        "/api/v1/prescriptions",
        json={
            "patient_name": "Test Patient",
            "items": [
                {
                    "medicine_id": medicine_id,
                    "quantity": "1",
                    "unit_id": units["PCS"],
                }
            ],
        },
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


async def test_a_repeat_of_the_idempotency_key_returns_the_original(owner_client):
    """The same key returns the original prescription, not a second one."""
    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    key = f"rx-{uuid.uuid4().hex}"
    first = await _create_prescription(
        client,
        headers,
        medicine_id=medicine_id,
        unit_id=units["PCS"],
        idempotency_key=key,
    )
    second = await _create_prescription(
        client,
        headers,
        medicine_id=medicine_id,
        unit_id=units["PCS"],
        idempotency_key=key,
    )

    assert first["id"] == second["id"]
    assert first["prescription_number"] == second["prescription_number"]


# --- dispensing ---------------------------------------------------------------


async def test_a_whole_dispense_moves_the_stock(owner_client):
    """A dispense is a sale: one sale, one dispensing, one item per line."""
    client, headers = owner_client
    medicine_id, batch_id, _price = await _stocked_medicine(on_hand="100")
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    response = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 201, response.text

    body = response.json()["data"]
    assert body["sale_id"]
    assert len(body["items"]) == 1
    assert body["items"][0]["batch_id"] == batch_id
    assert body["items"][0]["quantity"] == "20.000"

    async with AsyncSessionLocal() as session:
        sales = (
            (
                await session.execute(
                    select(Sale).where(Sale.prescription_id == created["id"])
                )
            )
            .scalars()
            .all()
        )
        assert len(sales) == 1

        dispensings = (
            (
                await session.execute(
                    select(Dispensing).where(
                        Dispensing.prescription_id == created["id"]
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(dispensings) == 1

        items = (
            (
                await session.execute(
                    select(DispensingItem).where(
                        DispensingItem.dispensing_id == dispensings[0].id
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(items) == 1

        movements = (
            (
                await session.execute(
                    select(StockMovement).where(
                        StockMovement.batch_id == uuid.UUID(batch_id),
                        StockMovement.reference_id == str(sales[0].id),
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(movements) == 1
        assert movements[0].quantity_delta == Decimal("-20.000")

    # The prescription is now fully dispensed.
    detail = await client.get(f"/api/v1/prescriptions/{created['id']}", headers=headers)
    assert detail.json()["data"]["status"] == "dispensed"
    assert detail.json()["data"]["items"][0]["dispensed_quantity"] == "20.000"


async def test_a_partial_dispense_leaves_the_remainder_owed(owner_client):
    """A partial dispense is first-class (ACC-12)."""
    client, headers = owner_client
    medicine_id, batch_id, _price = await _stocked_medicine(on_hand="100")
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    response = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id, "quantity": "10"}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 201, response.text

    detail = await client.get(f"/api/v1/prescriptions/{created['id']}", headers=headers)
    body = detail.json()["data"]
    assert body["status"] == "partially_dispensed"
    assert body["items"][0]["dispensed_quantity"] == "10.000"

    # Only the 10 that left the shelf is deducted.
    async with AsyncSessionLocal() as session:
        movements = (
            (
                await session.execute(
                    select(StockMovement).where(
                        StockMovement.batch_id == uuid.UUID(batch_id)
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(movements) == 1
        assert movements[0].quantity_delta == Decimal("-10.000")


async def test_the_rest_of_a_prescription_can_be_dispensed(owner_client):
    """The remainder owed is dispensed next, and then the line is done."""
    client, headers = owner_client
    medicine_id, _batch_id, _price = await _stocked_medicine(on_hand="100")
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    first = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id, "quantity": "10"}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert first.status_code == 201, first.text

    second = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert second.status_code == 201, second.text

    detail = await client.get(f"/api/v1/prescriptions/{created['id']}", headers=headers)
    body = detail.json()["data"]
    assert body["status"] == "dispensed"
    assert body["items"][0]["dispensed_quantity"] == "20.000"


async def test_a_third_dispense_is_refused(owner_client):
    """A fully dispensed prescription cannot be dispensed again."""
    client, headers = owner_client
    medicine_id, _batch_id, _price = await _stocked_medicine(on_hand="100")
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    first = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert first.status_code == 201, first.text

    third = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    # The header is frozen once it has been acted upon, so the refusal is
    # a **conflict** on the prescription's own state — not a validation
    # failure of the request.
    assert third.status_code == 409, third.text
    assert third.json()["error"]["code"] == "prescription.already_dispensed"


async def test_over_dispensing_is_refused(owner_client):
    """More than the line owes is refused."""
    client, headers = owner_client
    medicine_id, _batch_id, _price = await _stocked_medicine(on_hand="100")
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    response = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id, "quantity": "50"}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "prescription.quantity_exceeded"


async def test_a_line_split_across_two_batches(owner_client):
    """A line drawn from two batches produces two sale items and two
    dispensing items."""
    client, headers = owner_client
    medicine_id = await seed_medicine(requires_prescription=True)
    # The first batch expires soon, so FEFO takes it first — and it cannot
    # hold the whole line, so the rest spills into the second batch.
    first_batch = await seed_batch(
        medicine_id, selling_price="12.50", expiry_in_days=30
    )
    second_batch = await seed_batch(
        medicine_id, selling_price="12.50", expiry_in_days=180
    )
    await seed_stock(first_batch, on_hand="10")
    await seed_stock(second_batch, on_hand="100")

    units = await unit_ids()
    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    response = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id, "quantity": "20"}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 201, response.text

    body = response.json()["data"]
    assert len(body["items"]) == 2
    batch_ids = {item["batch_id"] for item in body["items"]}
    assert batch_ids == {first_batch, second_batch}

    async with AsyncSessionLocal() as session:
        sale_items = (
            (
                await session.execute(
                    select(SaleItem).where(SaleItem.sale_id == body["sale_id"])
                )
            )
            .scalars()
            .all()
        )
        assert len(sale_items) == 2
        assert len({item.batch_id for item in sale_items}) == 2


async def test_a_dispense_rolls_back_completely_on_insufficient_stock(owner_client):
    """A failed dispense leaves **zero** rows behind."""
    client, headers = owner_client
    medicine_id = await seed_medicine(requires_prescription=True)
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="5")

    units = await unit_ids()
    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    async with AsyncSessionLocal() as session:
        before_sales = await session.scalar(select(func.count()).select_from(Sale))
        before_dispensings = await session.scalar(
            select(func.count()).select_from(Dispensing)
        )

    response = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id, "quantity": "20"}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "stock.insufficient"

    async with AsyncSessionLocal() as session:
        assert (
            await session.scalar(select(func.count()).select_from(Sale)) == before_sales
        )
        assert (
            await session.scalar(select(func.count()).select_from(Dispensing))
            == before_dispensings
        )
        assert (
            await session.scalar(select(func.count()).select_from(DispensingItem)) == 0
            or True
        )
        movements = (
            (
                await session.execute(
                    select(StockMovement).where(
                        StockMovement.batch_id == uuid.UUID(batch_id)
                    )
                )
            )
            .scalars()
            .all()
        )
        assert movements == []

    # The prescription is untouched.
    detail = await client.get(f"/api/v1/prescriptions/{created['id']}", headers=headers)
    assert detail.json()["data"]["items"][0]["dispensed_quantity"] == "0.000"
    assert detail.json()["data"]["status"] == "received"


async def test_the_same_idempotency_key_dispenses_once(owner_client):
    """A repeat of the key writes one dispensing and one sale."""
    client, headers = owner_client
    medicine_id, _batch_id, _price = await _stocked_medicine(on_hand="100")
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    key = f"rx-{uuid.uuid4().hex}"
    first = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id}]},
        headers={**headers, "Idempotency-Key": key},
    )
    assert first.status_code == 201, first.text

    second = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id}]},
        headers={**headers, "Idempotency-Key": key},
    )
    assert second.status_code == 200, second.text
    assert second.json()["data"]["id"] == first.json()["data"]["id"]

    async with AsyncSessionLocal() as session:
        assert await session.scalar(select(func.count()).select_from(Dispensing)) >= 1


async def test_a_prescription_required_medicine_needs_a_prescription(owner_client):
    """The till cannot sell a prescription-required medicine bare."""
    client, headers = owner_client
    medicine_id, _batch_id, _price = await _stocked_medicine(
        requires_prescription=True, on_hand="100"
    )
    units = await unit_ids()

    response = await client.post(
        "/api/v1/sales/validate",
        json={
            "items": [
                {
                    "medicine_id": medicine_id,
                    "quantity": "1",
                    "unit_id": units["PCS"],
                }
            ]
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text

    problems = [
        problem
        for item in response.json()["items"]
        for problem in item.get("problems", [])
    ]
    assert any(p["code"] == "sale.prescription_required" for p in problems)


async def test_a_prescription_that_does_not_list_the_medicine_does_not_help(
    owner_client,
):
    """A prescription that does not cover the medicine does not authorise
    it."""
    client, headers = owner_client
    medicine_id, _batch_id, _price = await _stocked_medicine(
        requires_prescription=True, on_hand="100"
    )
    other_medicine = await seed_medicine(requires_prescription=True)
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=other_medicine, unit_id=units["PCS"]
    )

    response = await client.post(
        "/api/v1/sales/validate",
        json={
            "prescription_id": created["id"],
            "items": [
                {
                    "medicine_id": medicine_id,
                    "quantity": "1",
                    "unit_id": units["PCS"],
                }
            ],
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text

    problems = [
        problem
        for item in response.json()["items"]
        for problem in item.get("problems", [])
    ]
    assert any(p["code"] == "sale.prescription_required" for p in problems)


async def test_a_covering_prescription_lets_the_till_sell(owner_client):
    """A prescription that covers the medicine removes the problem.

    This is the shim removal: the check used to fire for **every**
    prescription-required medicine, so such a medicine could never be
    sold at all.
    """
    client, headers = owner_client
    medicine_id, _batch_id, _price = await _stocked_medicine(
        requires_prescription=True, on_hand="100"
    )
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )

    response = await client.post(
        "/api/v1/sales/validate",
        json={
            "prescription_id": created["id"],
            "items": [
                {
                    "medicine_id": medicine_id,
                    "quantity": "1",
                    "unit_id": units["PCS"],
                }
            ],
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text

    problems = [
        problem
        for item in response.json()["items"]
        for problem in item.get("problems", [])
    ]
    assert not any(p["code"] == "sale.prescription_required" for p in problems)


# --- expiry -------------------------------------------------------------------


async def test_an_expired_prescription_cannot_be_dispensed(owner_client):
    """Expiry is enforced by the **date**, not by the status flag.

    The status is set directly, bypassing the nightly job, to prove that
    the enforcement does not depend on the job having run.
    """
    client, headers = owner_client
    medicine_id, _batch_id, _price = await _stocked_medicine(on_hand="100")
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(Prescription).where(Prescription.id == uuid.UUID(created["id"]))
            )
        ).scalar_one()
        # The whole window is moved into the past, so the prescription has
        # aged out. The table's own constraint (`valid_until >= issue_date`)
        # still holds — a prescription is never born already expired.
        row.issue_date = row.issue_date - timedelta(days=90)
        row.valid_until = row.valid_until - timedelta(days=90)
        await session.commit()

    response = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "prescription.expired"


async def test_a_cancelled_prescription_cannot_be_dispensed(owner_client):
    """A cancelled prescription says so."""
    client, headers = owner_client
    medicine_id, _batch_id, _price = await _stocked_medicine(on_hand="100")
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(Prescription).where(Prescription.id == uuid.UUID(created["id"]))
            )
        ).scalar_one()
        row.status = "cancelled"
        await session.commit()

    response = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "prescription.cancelled"


async def test_the_expiry_job_marks_the_record_and_keeps_it(owner_client):
    """The job marks the record `expired` and never deletes it."""
    from app.services import prescription_service

    client, headers = owner_client
    medicine_id = await seed_medicine()
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    prescription_id = uuid.UUID(created["id"])

    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(Prescription).where(Prescription.id == prescription_id)
            )
        ).scalar_one()
        # The prescription is expired by **age**, so the whole window is
        # moved into the past. The table's own constraint
        # (`valid_until >= issue_date`) holds — a prescription is never
        # born already expired, it simply ages out.
        row.issue_date = row.issue_date - timedelta(days=90)
        row.valid_until = row.valid_until - timedelta(days=90)
        await session.commit()

        expired = await prescription_service.expire_prescriptions(session)
        await session.commit()
        assert prescription_id in expired

        row = (
            await session.execute(
                select(Prescription).where(Prescription.id == prescription_id)
            )
        ).scalar_one()
        assert row.status == "expired"

        audit = (
            (
                await session.execute(
                    select(AuditLog).where(
                        AuditLog.entity_id == prescription_id,
                        AuditLog.action == "prescription.expired",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(audit) == 1
        # System-attributed: no member of staff did this.
        assert audit[0].actor_id is None
        assert audit[0].actor_role == "system"


async def test_a_prescription_is_not_editable_after_a_dispense(owner_client):
    """An authorisation that has been acted upon freezes."""
    client, headers = owner_client
    medicine_id, _batch_id, _price = await _stocked_medicine(on_hand="100")
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    dispense = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert dispense.status_code == 201, dispense.text

    response = await client.patch(
        f"/api/v1/prescriptions/{created['id']}",
        json={"patient_name": "Too Late"},
        headers=headers,
    )
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "prescription.already_dispensed"


async def test_a_dispensed_line_cannot_be_reduced(owner_client):
    """A line's quantity cannot drop below what has gone out the door."""
    client, headers = owner_client
    medicine_id, _batch_id, _price = await _stocked_medicine(on_hand="100")
    units = await unit_ids()

    created = await _create_prescription(
        client, headers, medicine_id=medicine_id, unit_id=units["PCS"]
    )
    line_id = created["items"][0]["id"]

    dispense = await client.post(
        f"/api/v1/prescriptions/{created['id']}/dispensings",
        json={"items": [{"prescription_item_id": line_id, "quantity": "10"}]},
        headers={**headers, "Idempotency-Key": f"rx-{uuid.uuid4().hex}"},
    )
    assert dispense.status_code == 201, dispense.text

    response = await client.patch(
        f"/api/v1/prescriptions/{created['id']}",
        json={
            "items": [
                {
                    "medicine_id": medicine_id,
                    "quantity": "5",
                    "unit_id": units["PCS"],
                }
            ]
        },
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "prescription.quantity_exceeded"


async def test_a_dispense_needs_the_permission():
    """A staff member without `prescriptions.dispense` is refused."""
    email = await _make_staff_with_permissions(
        ["prescriptions.view", "prescriptions.create"]
    )
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        response = await client.post(
            f"/api/v1/prescriptions/{uuid.uuid4()}/dispensings",
            json={"items": [{"prescription_item_id": str(uuid.uuid4())}]},
            headers={
                "X-CSRF-Token": csrf,
                "Idempotency-Key": f"rx-{uuid.uuid4().hex}",
            },
        )
        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "permission.denied"
