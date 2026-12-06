"""The supplier master, and the purchasing lifecycle that sits on it.

This file grows with the Purchasing group — suppliers first, then purchase
orders, goods receipts, purchases and returns. Each block adds its own
invariants on top of the ones already proven.

The rules under test here:

- **The supplier code is server-minted**, and it increments. The client
  never sends one, so two clients creating a supplier at the same moment
  cannot collide on a code they both picked.
- **There is no DELETE endpoint.** A supplier that has been used is
  retired with `is_active = false`, which keeps its history readable.
  `DELETE /suppliers/{id}` is `405 method_not_allowed`.
- **The permission matrix** is enforced on every route.
- **The CSRF token is required** on every write.
"""

import uuid
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.pos_fixtures import seed_medicine, unit_ids

from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.main import create_app
from app.models.audit_logs import AuditLog
from app.models.goods_receipt_items import GoodsReceiptItem
from app.models.medicine_batches import MedicineBatch
from app.models.permissions import Permission
from app.models.purchase_order_items import PurchaseOrderItem
from app.models.purchase_orders import PurchaseOrder
from app.models.role_permissions import RolePermission
from app.models.roles import Role
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole
from app.models.stock_levels import StockLevel
from app.models.stock_movements import StockMovement

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


# --- helpers -----------------------------------------------------------------


async def _sign_in(client: AsyncClient, email: str) -> str:
    """Sign in and return the CSRF token."""
    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


async def _make_staff_with_permissions(permission_keys: list[str]) -> str:
    """Create a staff account holding exactly these permissions.

    A **custom** role, created for one test. The seeded roles are shared
    state that outlives a test, so a permission changed in one test would
    leak into the next.
    """
    email = f"buy-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        role = Role(
            role_key=f"buy-{uuid.uuid4().hex[:8]}",
            name="Purchasing Test Role",
            description="A role created by the purchasing test suite.",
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
            staff_code=f"B-{uuid.uuid4().hex[:8]}",
            full_name="Purchasing Test Staff",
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


async def _create_supplier(client, headers, **overrides) -> dict:
    """Create a supplier and return the response body."""
    body = {"name": "Test Supplier"}
    body.update(overrides)
    response = await client.post("/api/v1/suppliers", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


# --- the server-minted code --------------------------------------------------


async def test_supplier_code_is_server_minted(owner_client):
    """The client cannot choose a code, and the code increments."""
    client, headers = owner_client

    first = await _create_supplier(client, headers, name="First Supplier")
    second = await _create_supplier(client, headers, name="Second Supplier")

    assert first["supplier_code"].startswith("SUP-")
    assert second["supplier_code"].startswith("SUP-")
    assert first["supplier_code"] != second["supplier_code"]

    first_value = int(first["supplier_code"].split("-")[-1])
    second_value = int(second["supplier_code"].split("-")[-1])
    assert second_value == first_value + 1


async def test_client_sent_supplier_code_is_ignored(owner_client):
    """A client-sent code is not accepted — the field is not in the DTO."""
    client, headers = owner_client

    response = await client.post(
        "/api/v1/suppliers",
        json={"name": "Forged", "supplier_code": "SUP-9999"},
        headers=headers,
    )

    assert response.status_code == 201, response.text
    assert response.json()["data"]["supplier_code"] != "SUP-9999"


# --- the master --------------------------------------------------------------


async def test_a_supplier_can_be_read_back(owner_client):
    """The supplier reads back with the fields it was created with."""
    client, headers = owner_client

    created = await _create_supplier(
        client,
        headers,
        name="Bengal Pharmaceuticals",
        contact_person="Mr. Rahman",
        phone="01711000000",
        payment_terms_days=30,
        credit_limit="50000",
    )

    response = await client.get(f"/api/v1/suppliers/{created['id']}", headers=headers)
    assert response.status_code == 200, response.text

    body = response.json()["data"]
    assert body["name"] == "Bengal Pharmaceuticals"
    assert body["contact_person"] == "Mr. Rahman"
    assert body["phone"] == "01711000000"
    assert body["payment_terms_days"] == 30
    assert body["credit_limit"] == "50000.00"
    assert body["is_active"] is True


async def test_a_supplier_can_be_edited(owner_client):
    """PATCH changes the supplier."""
    client, headers = owner_client

    created = await _create_supplier(client, headers)

    response = await client.patch(
        f"/api/v1/suppliers/{created['id']}",
        json={"name": "Renamed Supplier", "is_active": False},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    body = response.json()["data"]
    assert body["name"] == "Renamed Supplier"
    assert body["is_active"] is False
    # The code never moves.
    assert body["supplier_code"] == created["supplier_code"]


async def test_a_supplier_edit_is_audited(owner_client):
    """The change is written to the audit trail."""
    client, headers = owner_client

    created = await _create_supplier(client, headers)

    response = await client.patch(
        f"/api/v1/suppliers/{created['id']}",
        json={"name": "Audited Change"},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(AuditLog).where(
                AuditLog.action == "supplier.updated",
                AuditLog.entity_id == created["id"],
            )
        )
        assert result.scalar_one_or_none() is not None


async def test_the_supplier_list_can_be_searched(owner_client):
    """The list takes a search term."""
    client, headers = owner_client

    marker = f"Unique{uuid.uuid4().hex[:8]}"
    await _create_supplier(client, headers, name=f"{marker} Supplies")

    response = await client.get(
        "/api/v1/suppliers", params={"search": marker}, headers=headers
    )
    assert response.status_code == 200, response.text

    rows = response.json()
    assert len(rows) == 1
    assert marker in rows[0]["name"]


async def test_an_unknown_supplier_is_404(owner_client):
    """An unknown supplier id is `404 supplier.not_found`."""
    client, headers = owner_client

    response = await client.get(f"/api/v1/suppliers/{uuid.uuid4()}", headers=headers)
    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "supplier.not_found"


# --- there is no delete ------------------------------------------------------


async def test_a_supplier_cannot_be_deleted(owner_client):
    """`DELETE /suppliers/{id}` is `405 method_not_allowed`.

    A supplier that has been used is retired with `is_active = false`,
    which keeps its history readable — the purchase orders, goods receipts
    and returns that name it must still resolve to something meaningful.
    """
    client, headers = owner_client

    created = await _create_supplier(client, headers)

    response = await client.delete(
        f"/api/v1/suppliers/{created['id']}", headers=headers
    )
    assert response.status_code == 405, response.text


# --- the permission matrix ---------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/v1/suppliers"),
        ("post", "/api/v1/suppliers"),
    ],
)
async def test_the_permission_is_enforced(
    client: AsyncClient, method: str, path: str
) -> None:
    """Each route demands `purchases.manage_suppliers`.

    A member holding **no** permissions is refused on every route.
    """
    email = await _make_staff_with_permissions([])
    csrf = await _sign_in(client, email)

    response = await getattr(client, method)(path, headers={"X-CSRF-Token": csrf})

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


async def test_viewing_purchases_does_not_grant_supplier_management(
    client: AsyncClient,
) -> None:
    """`purchases.view_purchases` is not `purchases.manage_suppliers`.

    Reading a purchase order is not editing a supplier — the two are
    separate permissions on purpose.
    """
    email = await _make_staff_with_permissions(["purchases.view_purchases"])
    csrf = await _sign_in(client, email)

    response = await client.get("/api/v1/suppliers", headers={"X-CSRF-Token": csrf})

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


# --- the CSRF token ----------------------------------------------------------


async def test_a_write_without_the_csrf_token_is_refused(owner_client):
    """Every mutation needs the CSRF token."""
    client, _headers = owner_client

    response = await client.post(
        "/api/v1/suppliers",
        json={"name": "No CSRF"},
        headers={"X-CSRF-Token": ""},
    )
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"


async def test_an_edit_without_the_csrf_token_is_refused(owner_client):
    """Every mutation needs the CSRF token."""
    client, headers = owner_client

    created = await _create_supplier(client, headers)

    response = await client.patch(
        f"/api/v1/suppliers/{created['id']}",
        json={"name": "No CSRF"},
        headers={"X-CSRF-Token": ""},
    )
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"


# --- purchase orders ---------------------------------------------------------


async def _create_order(
    client,
    headers,
    *,
    supplier_id: str,
    medicine_id: str,
    unit_id: str | None = None,
    quantity: str = "10",
    unit_price: str = "8.20",
    **overrides,
) -> dict:
    """Create a purchase order and return the response body."""
    line = {
        "medicine_id": medicine_id,
        "quantity": quantity,
        "unit_price": unit_price,
    }
    if unit_id is not None:
        line["unit_id"] = unit_id

    body = {
        "supplier_id": supplier_id,
        "items": [line],
    }
    body.update(overrides)
    response = await client.post("/api/v1/purchase-orders", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def test_a_purchase_order_is_created(owner_client):
    """A PO with two lines, a minted number and a draft status."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()
    units = await unit_ids()

    body = {
        "supplier_id": supplier["id"],
        "items": [
            {
                "medicine_id": medicine,
                "quantity": "10",
                "unit_price": "8.20",
                "unit_id": units["PCS"],
            },
            {
                "medicine_id": medicine,
                "quantity": "5",
                "unit_price": "8.20",
                "unit_id": units["PCS"],
            },
        ],
    }

    response = await client.post("/api/v1/purchase-orders", json=body, headers=headers)
    assert response.status_code == 201, response.text

    data = response.json()["data"]
    assert data["po_number"].startswith("PO-")
    assert data["status"] == "draft"
    assert len(data["items"]) == 2
    assert data["item_count"] == 2
    assert data["supplier_name"] == supplier["name"]


async def test_the_total_is_computed_and_a_client_total_is_ignored(owner_client):
    """The server prices the lines; a client-sent total is ignored.

    A field the client cannot send cannot be tampered with — and the
    schema drops it outright, so the request cannot even carry one.
    """
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    created = await _create_order(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="10",
        unit_price="8.20",
    )

    # 10 x 8.20 = 82.00, with no tax rule configured (DEC-7).
    assert created["subtotal"] == "82.00"
    assert created["tax_total"] == "0.00"
    assert created["total_amount"] == "82.00"

    # A bogus total in the request body changes nothing.
    response = await client.post(
        "/api/v1/purchase-orders",
        json={
            "supplier_id": supplier["id"],
            "total_amount": "1.00",
            "items": [
                {
                    "medicine_id": medicine,
                    "quantity": "10",
                    "unit_price": "8.20",
                }
            ],
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["total_amount"] == "82.00"


async def test_a_purchase_order_can_be_edited_while_it_is_a_draft(owner_client):
    """A draft is editable."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    created = await _create_order(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="10",
    )

    response = await client.patch(
        f"/api/v1/purchase-orders/{created['id']}",
        json={"notes": "Call before delivering"},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    data = response.json()["data"]
    assert data["notes"] == "Call before delivering"


async def test_a_submitted_purchase_order_cannot_be_edited(owner_client):
    """A submitted order is a promise to the supplier."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    created = await _create_order(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
    )

    submitted = await client.post(
        f"/api/v1/purchase-orders/{created['id']}/submit", headers=headers
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["data"]["status"] == "pending_approval"

    response = await client.patch(
        f"/api/v1/purchase-orders/{created['id']}",
        json={"notes": "Too late"},
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


async def test_submitting_twice_is_refused(owner_client):
    """The order is already out of the owner's hands."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    created = await _create_order(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
    )

    first = await client.post(
        f"/api/v1/purchase-orders/{created['id']}/submit", headers=headers
    )
    assert first.status_code == 200, first.text

    second = await client.post(
        f"/api/v1/purchase-orders/{created['id']}/submit", headers=headers
    )
    assert second.status_code == 422, second.text
    assert second.json()["error"]["code"] == "validation.failed"


async def test_approving_records_the_approver_and_writes_an_audit_row(
    owner_client,
):
    """Approval is the moment the order becomes a commitment."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    created = await _create_order(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
    )

    await client.post(
        f"/api/v1/purchase-orders/{created['id']}/submit", headers=headers
    )

    response = await client.post(
        f"/api/v1/purchase-orders/{created['id']}/approve", headers=headers
    )
    assert response.status_code == 200, response.text

    data = response.json()["data"]
    assert data["status"] == "approved"
    assert data["approved_by"] is not None
    assert data["approved_at"] is not None

    async with AsyncSessionLocal() as session:
        audit = (
            await session.execute(
                select(AuditLog).where(
                    AuditLog.action == "purchase_order.approved",
                    AuditLog.entity_id == created["id"],
                )
            )
        ).scalar_one_or_none()
        assert audit is not None


async def test_approving_without_the_permission_is_refused(owner_client):
    """Approval is a **separate permission** from raising the order.

    The person who raised it is not the person who signs it. Each role
    gets its **own client**, because the session cookie on a client
    belongs to whoever signed in last.
    """
    owner, _owner_headers = owner_client

    raiser_email = await _make_staff_with_permissions(
        [
            "purchases.create_purchase_orders",
            "purchases.view_purchases",
            "purchases.manage_suppliers",
        ]
    )
    approver_email = await _make_staff_with_permissions(
        ["purchases.approve_orders", "purchases.view_purchases"]
    )

    async with (
        AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://testserver"
        ) as raiser,
        AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://testserver"
        ) as approver,
    ):
        raiser_csrf = await _sign_in(raiser, raiser_email)
        approver_csrf = await _sign_in(approver, approver_email)

        supplier = await _create_supplier(raiser, {"X-CSRF-Token": raiser_csrf})
        medicine = await seed_medicine()

        created = await _create_order(
            raiser,
            {"X-CSRF-Token": raiser_csrf},
            supplier_id=supplier["id"],
            medicine_id=medicine,
        )

        await raiser.post(
            f"/api/v1/purchase-orders/{created['id']}/submit",
            headers={"X-CSRF-Token": raiser_csrf},
        )

        # The raiser cannot approve their own order.
        refused = await raiser.post(
            f"/api/v1/purchase-orders/{created['id']}/approve",
            headers={"X-CSRF-Token": raiser_csrf},
        )
        assert refused.status_code == 403, refused.text
        assert refused.json()["error"]["code"] == "permission.denied"

        # The approver can.
        approved = await approver.post(
            f"/api/v1/purchase-orders/{created['id']}/approve",
            headers={"X-CSRF-Token": approver_csrf},
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["data"]["status"] == "approved"

    assert owner is not None


async def test_a_purchase_order_can_be_cancelled(owner_client):
    """Cancelling is an approval act, so it takes that permission."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    created = await _create_order(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
    )

    response = await client.post(
        f"/api/v1/purchase-orders/{created['id']}/cancel", headers=headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "cancelled"


async def test_a_cancelled_purchase_order_cannot_be_approved(owner_client):
    """A cancelled order is terminal."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    created = await _create_order(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
    )

    await client.post(
        f"/api/v1/purchase-orders/{created['id']}/cancel", headers=headers
    )

    response = await client.post(
        f"/api/v1/purchase-orders/{created['id']}/approve", headers=headers
    )
    assert response.status_code == 422, response.text


async def test_an_inactive_supplier_cannot_be_ordered_from(owner_client):
    """An inactive supplier cannot be selected on a new PO."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers, is_active=False)
    medicine = await seed_medicine()

    response = await client.post(
        "/api/v1/purchase-orders",
        json={
            "supplier_id": supplier["id"],
            "items": [
                {"medicine_id": medicine, "quantity": "10", "unit_price": "8.20"}
            ],
        },
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


async def test_an_unknown_purchase_order_is_404(owner_client):
    """An unknown order id is `404 purchase.not_found`."""
    client, headers = owner_client

    response = await client.get(
        f"/api/v1/purchase-orders/{uuid.uuid4()}", headers=headers
    )
    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "purchase.not_found"


# --- goods receipts ----------------------------------------------------------


def _future_date(days: int = 180) -> str:
    """An ISO date `days` from today, in the pharmacy's timezone."""
    from datetime import timedelta

    from tests.pos_fixtures import today

    return (today() + timedelta(days=days)).isoformat()


async def _create_receipt(
    client,
    headers,
    *,
    supplier_id: str,
    medicine_id: str,
    unit_id: str | None = None,
    quantity: str = "10",
    unit_price: str = "8.20",
    batch_number: str | None = None,
    expiry_date: str | None = None,
    rejection_quantity: str | None = None,
    **overrides,
) -> dict:
    """Create a draft goods receipt and return the response body."""
    line = {
        "medicine_id": medicine_id,
        "quantity": quantity,
        "unit_price": unit_price,
        "batch_number": batch_number or f"B-{uuid.uuid4().hex[:8].upper()}",
        "expiry_date": expiry_date or _future_date(),
    }
    if unit_id is not None:
        line["unit_id"] = unit_id
    if rejection_quantity is not None:
        line["rejection_quantity"] = rejection_quantity

    body = {"supplier_id": supplier_id, "items": [line]}
    body.update(overrides)
    response = await client.post("/api/v1/goods-receipts", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def _approved_order(client, headers, *, supplier_id: str, medicine_id: str):
    """A purchase order that has been submitted and approved."""
    order = await _create_order(
        client, headers, supplier_id=supplier_id, medicine_id=medicine_id
    )

    submitted = await client.post(
        f"/api/v1/purchase-orders/{order['id']}/submit", headers=headers
    )
    assert submitted.status_code == 200, submitted.text

    approved = await client.post(
        f"/api/v1/purchase-orders/{order['id']}/approve", headers=headers
    )
    assert approved.status_code == 200, approved.text
    return approved.json()["data"]


async def test_a_goods_receipt_is_a_draft_that_moves_nothing(owner_client):
    """Creating a receipt creates **no** batch and **no** stock.

    Nothing enters stock until the receipt is posted — a draft is a note
    that goods are expected.
    """
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    receipt = await _create_receipt(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    assert receipt["grn_number"].startswith("GRN-")
    assert receipt["status"] == "draft"

    async with AsyncSessionLocal() as session:
        batches = list(
            (
                await session.execute(
                    select(MedicineBatch).where(MedicineBatch.medicine_id == medicine)
                )
            )
            .scalars()
            .all()
        )
        assert batches == []

        items = list(
            (
                await session.execute(
                    select(GoodsReceiptItem).where(
                        GoodsReceiptItem.goods_receipt_id == receipt["id"]
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(items) == 1
        assert items[0].manufactured_batch_id is None


async def test_posting_a_goods_receipt_creates_the_batch_and_the_stock(owner_client):
    """One posted line produces one batch, one level and one movement.

    The movement's delta is **positive** — goods arrived — and the two
    links that prove the posting created the batch are both set.
    """
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    receipt = await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="10",
    )

    response = await client.post(
        f"/api/v1/goods-receipts/{receipt['id']}/post", headers=headers
    )
    assert response.status_code == 200, response.text

    body = response.json()["data"]
    assert body["status"] == "posted"
    assert body["posted_at"] is not None

    async with AsyncSessionLocal() as session:
        batches = list(
            (
                await session.execute(
                    select(MedicineBatch).where(MedicineBatch.medicine_id == medicine)
                )
            )
            .scalars()
            .all()
        )
        assert len(batches) == 1
        batch = batches[0]
        assert batch.goods_receipt_item_id is not None
        assert batch.supplier_id == uuid.UUID(supplier["id"])

        levels = list(
            (
                await session.execute(
                    select(StockLevel).where(StockLevel.batch_id == batch.id)
                )
            )
            .scalars()
            .all()
        )
        assert len(levels) == 1
        assert levels[0].quantity_on_hand == Decimal("10.000")
        assert levels[0].quantity_available == Decimal("10.000")

        movements = list(
            (
                await session.execute(
                    select(StockMovement).where(StockMovement.batch_id == batch.id)
                )
            )
            .scalars()
            .all()
        )
        assert len(movements) == 1
        assert movements[0].movement_type == "purchase_receipt"
        assert movements[0].quantity_delta == Decimal("10.000")
        assert movements[0].quantity_delta > 0
        assert movements[0].reference_type == "goods_receipt"
        assert movements[0].reference_id == uuid.UUID(receipt["id"])

        items = list(
            (
                await session.execute(
                    select(GoodsReceiptItem).where(
                        GoodsReceiptItem.goods_receipt_id == receipt["id"]
                    )
                )
            )
            .scalars()
            .all()
        )
        assert items[0].manufactured_batch_id == batch.id


async def test_a_receipt_against_an_unapproved_order_is_refused(owner_client):
    """Goods cannot be received against an order that was never approved."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    order = await _create_order(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    receipt = await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        purchase_order_id=order["id"],
    )

    response = await client.post(
        f"/api/v1/goods-receipts/{receipt['id']}/post", headers=headers
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "purchase.approval_required"


async def test_posting_a_goods_receipt_twice_is_refused(owner_client):
    """A posted receipt cannot be posted again, and no second batch appears."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    receipt = await _create_receipt(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    first = await client.post(
        f"/api/v1/goods-receipts/{receipt['id']}/post", headers=headers
    )
    assert first.status_code == 200, first.text

    second = await client.post(
        f"/api/v1/goods-receipts/{receipt['id']}/post", headers=headers
    )
    assert second.status_code == 422, second.text
    assert second.json()["error"]["code"] == "purchase.not_posted"

    async with AsyncSessionLocal() as session:
        batches = list(
            (
                await session.execute(
                    select(MedicineBatch).where(MedicineBatch.medicine_id == medicine)
                )
            )
            .scalars()
            .all()
        )
        assert len(batches) == 1


async def test_a_duplicate_batch_number_is_refused_and_nothing_remains(owner_client):
    """A duplicate `(medicine, supplier, batch_number)` aborts the posting.

    The rollback case: the error leaves **zero** rows behind — no second
    batch, no second stock level and no second movement.
    """
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()
    batch_number = f"B-{uuid.uuid4().hex[:8].upper()}"

    first = await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        batch_number=batch_number,
    )
    posted = await client.post(
        f"/api/v1/goods-receipts/{first['id']}/post", headers=headers
    )
    assert posted.status_code == 200, posted.text

    second = await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        batch_number=batch_number,
    )
    response = await client.post(
        f"/api/v1/goods-receipts/{second['id']}/post", headers=headers
    )
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "batch.duplicate"

    async with AsyncSessionLocal() as session:
        batches = list(
            (
                await session.execute(
                    select(MedicineBatch).where(MedicineBatch.medicine_id == medicine)
                )
            )
            .scalars()
            .all()
        )
        assert len(batches) == 1

        movements = list(
            (
                await session.execute(
                    select(StockMovement).where(StockMovement.batch_id == batches[0].id)
                )
            )
            .scalars()
            .all()
        )
        assert len(movements) == 1


async def test_a_past_expiry_is_refused(owner_client):
    """Receiving an already-expired pack is a data-entry error."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    response = await client.post(
        "/api/v1/goods-receipts",
        json={
            "supplier_id": supplier["id"],
            "items": [
                {
                    "medicine_id": medicine,
                    "quantity": "10",
                    "unit_price": "8.20",
                    "batch_number": f"B-{uuid.uuid4().hex[:8].upper()}",
                    "expiry_date": _future_date(-30),
                }
            ],
        },
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


async def test_over_receipt_is_refused_and_the_order_is_unchanged(owner_client):
    """Receiving more than was ordered is refused.

    The order's `received_quantity` is left as it was — the failed
    posting changes nothing.
    """
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    order = await _approved_order(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    receipt = await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="15",
        purchase_order_id=order["id"],
    )

    response = await client.post(
        f"/api/v1/goods-receipts/{receipt['id']}/post", headers=headers
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "purchase.receipt_exceeds_ordered"

    async with AsyncSessionLocal() as session:
        items = list(
            (
                await session.execute(
                    select(PurchaseOrderItem).where(
                        PurchaseOrderItem.purchase_order_id == uuid.UUID(order["id"])
                    )
                )
            )
            .scalars()
            .all()
        )
        assert items[0].received_quantity == Decimal("0.000")

        batches = list(
            (
                await session.execute(
                    select(MedicineBatch).where(MedicineBatch.medicine_id == medicine)
                )
            )
            .scalars()
            .all()
        )
        assert batches == []


async def test_a_partial_receipt_leaves_the_order_in_transit(owner_client):
    """Ten of twenty received leaves the order `in_transit`.

    The order becomes `received` only when every line has reached its
    ordered quantity — the state is derived, never hand-set.
    """
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    order = await _create_order(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="20",
    )
    submitted = await client.post(
        f"/api/v1/purchase-orders/{order['id']}/submit", headers=headers
    )
    assert submitted.status_code == 200, submitted.text
    approved = await client.post(
        f"/api/v1/purchase-orders/{order['id']}/approve", headers=headers
    )
    assert approved.status_code == 200, approved.text

    first = await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="10",
        purchase_order_id=order["id"],
    )
    posted = await client.post(
        f"/api/v1/goods-receipts/{first['id']}/post", headers=headers
    )
    assert posted.status_code == 200, posted.text

    async with AsyncSessionLocal() as session:
        items = list(
            (
                await session.execute(
                    select(PurchaseOrderItem).where(
                        PurchaseOrderItem.purchase_order_id == uuid.UUID(order["id"])
                    )
                )
            )
            .scalars()
            .all()
        )
        assert items[0].received_quantity == Decimal("10.000")

        refreshed = (
            await session.execute(
                select(PurchaseOrder).where(PurchaseOrder.id == uuid.UUID(order["id"]))
            )
        ).scalar_one()
        assert refreshed.status == "in_transit"

    # The second receipt completes the order.
    second = await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="10",
        purchase_order_id=order["id"],
    )
    posted = await client.post(
        f"/api/v1/goods-receipts/{second['id']}/post", headers=headers
    )
    assert posted.status_code == 200, posted.text

    async with AsyncSessionLocal() as session:
        items = list(
            (
                await session.execute(
                    select(PurchaseOrderItem).where(
                        PurchaseOrderItem.purchase_order_id == uuid.UUID(order["id"])
                    )
                )
            )
            .scalars()
            .all()
        )
        assert items[0].received_quantity == Decimal("20.000")

        refreshed = (
            await session.execute(
                select(PurchaseOrder).where(PurchaseOrder.id == uuid.UUID(order["id"]))
            )
        ).scalar_one()
        assert refreshed.status == "received"


async def test_the_rejected_quantity_enters_no_stock(owner_client):
    """Rejected packs never reach the shelf, so they write no movement."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    receipt = await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="12",
        rejection_quantity="2",
    )

    response = await client.post(
        f"/api/v1/goods-receipts/{receipt['id']}/post", headers=headers
    )
    assert response.status_code == 200, response.text

    async with AsyncSessionLocal() as session:
        batches = list(
            (
                await session.execute(
                    select(MedicineBatch).where(MedicineBatch.medicine_id == medicine)
                )
            )
            .scalars()
            .all()
        )
        assert len(batches) == 1

        movements = list(
            (
                await session.execute(
                    select(StockMovement).where(StockMovement.batch_id == batches[0].id)
                )
            )
            .scalars()
            .all()
        )
        assert len(movements) == 1
        assert movements[0].quantity_delta == Decimal("10.000")

        levels = list(
            (
                await session.execute(
                    select(StockLevel).where(StockLevel.batch_id == batches[0].id)
                )
            )
            .scalars()
            .all()
        )
        assert levels[0].quantity_on_hand == Decimal("10.000")


async def test_the_three_numbers_are_never_conflated(owner_client):
    """`grn_number`, `po_number` and `purchase_number` are three numbers.

    Defect #13: the goods-receipt page once showed a `PUR-` value under
    a "PO #" header.
    """
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    order = await _approved_order(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    receipt = await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        purchase_order_id=order["id"],
    )

    assert receipt["grn_number"].startswith("GRN-")
    assert receipt["po_number"] == order["po_number"]
    assert receipt["po_number"].startswith("PO-")
    assert receipt["purchase_number"] is None
    assert receipt["grn_number"] != receipt["po_number"]


async def test_a_goods_receipt_is_audited_when_posted(owner_client):
    """The posting writes an audit row."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    receipt = await _create_receipt(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    response = await client.post(
        f"/api/v1/goods-receipts/{receipt['id']}/post", headers=headers
    )
    assert response.status_code == 200, response.text

    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(AuditLog).where(
                    AuditLog.action == "goods_receipt.posted",
                    AuditLog.entity_id == uuid.UUID(receipt["id"]),
                )
            )
        ).scalar_one_or_none()
        assert row is not None


async def test_a_goods_receipt_needs_the_csrf_token(owner_client):
    """A write without the CSRF header is refused."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    response = await client.post(
        "/api/v1/goods-receipts",
        json={
            "supplier_id": supplier["id"],
            "items": [
                {
                    "medicine_id": medicine,
                    "quantity": "10",
                    "unit_price": "8.20",
                    "batch_number": f"B-{uuid.uuid4().hex[:8].upper()}",
                    "expiry_date": _future_date(),
                }
            ],
        },
    )
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"


async def test_the_goods_receipt_list_carries_its_three_numbers(owner_client):
    """The list resolves the order's number without conflating it."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    order = await _approved_order(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        purchase_order_id=order["id"],
    )

    response = await client.get("/api/v1/goods-receipts", headers=headers)
    assert response.status_code == 200, response.text

    rows = response.json()
    assert rows
    row = rows[0]
    assert row["grn_number"].startswith("GRN-")
    assert row["po_number"] == order["po_number"]
    assert row["purchase_number"] is None
