"""The purchase and the purchase return — the money and the goods going back.

The rules under test here are the ones that cost money when they are
wrong:

- **The two status axes are independent.** `payment_status` is
  recomputed from `paid_amount` against `total_amount`; `goods_receipt_status`
  is driven by the goods receipts. A fully-paid, half-received purchase
  must be expressible (F-45), and a GRN against a paid purchase must not
  move its payment status.
- **The totals are computed, never accepted.** A client-sent
  `total_amount` or `paid_amount` is ignored.
- **Credit is not issued until approval.** `credit_issued_at` stays null
  while a return is pending, and a rejected return issues no credit and
  writes no movement.
- **The four dispositions behave differently.** `restock` writes a
  movement with a **positive** delta; `supplier` and `dispose` write
  none; `quarantine` marks the batch unsellable.
- **`Idempotency-Key` is required** on a create, and a repeat of the
  same key returns the original document.
"""

import uuid
from decimal import Decimal

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.pos_fixtures import payment_method_ids, seed_medicine, unit_ids
from tests.test_purchases_api import (
    _create_receipt,
    _create_supplier,
    _make_staff_with_permissions,
    _sign_in,
)

from app.database.session import AsyncSessionLocal
from app.main import create_app
from app.models.audit_logs import AuditLog
from app.models.medicine_batches import MedicineBatch
from app.models.purchase_items import PurchaseItem
from app.models.purchase_return_items import PurchaseReturnItem
from app.models.purchase_returns import PurchaseReturn
from app.models.purchases import Purchase
from app.models.stock_levels import StockLevel
from app.models.stock_movements import StockMovement

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


async def _create_purchase(
    client,
    headers,
    *,
    supplier_id: str,
    medicine_id: str,
    quantity: str = "10",
    unit_price: str = "8.20",
    unit_id: str | None = None,
    idempotency_key: str | None = None,
    **overrides,
) -> dict:
    """Create a draft purchase and return the response body."""
    line = {
        "medicine_id": medicine_id,
        "quantity": quantity,
        "unit_price": unit_price,
    }
    if unit_id is not None:
        line["unit_id"] = unit_id

    body = {"supplier_id": supplier_id, "items": [line]}
    body.update(overrides)

    request_headers = dict(headers)
    if idempotency_key is not None:
        request_headers["Idempotency-Key"] = idempotency_key
    else:
        request_headers["Idempotency-Key"] = f"purchase-{uuid.uuid4().hex}"

    response = await client.post(
        "/api/v1/purchases", json=body, headers=request_headers
    )
    # A replay of the same Idempotency-Key returns the original with 200.
    assert response.status_code in (200, 201), response.text
    return response.json()["data"]


async def _post_purchase(client, headers, purchase_id: str, payments=None) -> dict:
    """Post a purchase, optionally with payments."""
    response = await client.post(
        f"/api/v1/purchases/{purchase_id}/post",
        json={"payments": payments or []},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def _create_return(
    client,
    headers,
    *,
    purchase_id: str,
    supplier_id: str,
    medicine_id: str,
    batch_id: str,
    quantity: str = "5",
    unit_price: str = "8.20",
    disposition: str = "supplier",
    restock_quantity: str | None = None,
    reason_code: str = "damaged",
    idempotency_key: str | None = None,
) -> dict:
    """Raise a pending purchase return and return the response body."""
    line = {
        "medicine_id": medicine_id,
        "batch_id": batch_id,
        "quantity": quantity,
        "unit_price": unit_price,
        "disposition": disposition,
    }
    if restock_quantity is not None:
        line["restock_quantity"] = restock_quantity

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = idempotency_key or f"return-{uuid.uuid4().hex}"

    response = await client.post(
        "/api/v1/purchase-returns",
        json={
            "purchase_id": purchase_id,
            "supplier_id": supplier_id,
            "reason_code": reason_code,
            "items": [line],
        },
        headers=request_headers,
    )
    # A replay of the same Idempotency-Key returns the original with 200.
    assert response.status_code in (200, 201), response.text
    return response.json()["data"]


async def _received_batch(
    client,
    headers,
    *,
    supplier_id: str,
    medicine_id: str,
    quantity: str = "10",
    unit_id: str | None = None,
) -> str:
    """Post a goods receipt and return the id of the batch it created."""
    receipt = await _create_receipt(
        client,
        headers,
        supplier_id=supplier_id,
        medicine_id=medicine_id,
        quantity=quantity,
        unit_id=unit_id,
    )
    response = await client.post(
        f"/api/v1/goods-receipts/{receipt['id']}/post", headers=headers
    )
    assert response.status_code == 200, response.text

    body = response.json()["data"]
    assert body["items"][0]["manufactured_batch_id"] is not None
    return body["items"][0]["manufactured_batch_id"]


# --- the purchase ------------------------------------------------------------


async def test_a_purchase_is_created_with_a_minted_number(owner_client):
    """A purchase with two lines, a minted number and a draft status."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    assert purchase["purchase_number"].startswith("PUR-")
    assert purchase["status"] == "draft"
    assert purchase["payment_status"] == "unpaid"
    assert purchase["goods_receipt_status"] == "pending"
    assert purchase["total_amount"] == "82.00"
    assert purchase["balance_due"] == "82.00"


async def test_a_client_sent_total_is_ignored(owner_client):
    """A client cannot set the total — the field is not in the DTO."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = f"purchase-{uuid.uuid4().hex}"

    response = await client.post(
        "/api/v1/purchases",
        json={
            "supplier_id": supplier["id"],
            "total_amount": "1.00",
            "paid_amount": "999999.00",
            "items": [
                {
                    "medicine_id": medicine,
                    "quantity": "10",
                    "unit_price": "8.20",
                }
            ],
        },
        headers=request_headers,
    )
    assert response.status_code == 201, response.text

    body = response.json()["data"]
    assert body["total_amount"] == "82.00"
    assert body["paid_amount"] == "0.00"


async def test_a_purchase_needs_an_idempotency_key(owner_client):
    """A create without the `Idempotency-Key` header is refused."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    response = await client.post(
        "/api/v1/purchases",
        json={
            "supplier_id": supplier["id"],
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
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


async def test_a_repeat_of_the_idempotency_key_returns_the_original(owner_client):
    """The same key twice is one purchase, not two."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()
    key = f"purchase-{uuid.uuid4().hex}"

    first = await _create_purchase(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        idempotency_key=key,
    )
    second = await _create_purchase(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        idempotency_key=key,
    )

    assert first["id"] == second["id"]
    assert first["purchase_number"] == second["purchase_number"]

    async with AsyncSessionLocal() as session:
        count = len(
            list(
                (
                    await session.execute(
                        select(Purchase).where(
                            Purchase.supplier_id == uuid.UUID(supplier["id"])
                        )
                    )
                )
                .scalars()
                .all()
            )
        )
        assert count == 1


async def test_posting_a_purchase_with_a_partial_payment(owner_client):
    """A partial payment leaves a balance due."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()
    tenders = await payment_method_ids()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    posted = await _post_purchase(
        client,
        headers,
        purchase["id"],
        payments=[
            {
                "payment_method_id": tenders["cash"],
                "amount": "50.00",
            }
        ],
    )

    assert posted["payment_status"] == "partial"
    assert posted["paid_amount"] == "50.00"
    assert posted["balance_due"] == "32.00"
    assert posted["status"] == "partially_paid"


async def test_posting_a_purchase_without_a_payment_leaves_it_unpaid(owner_client):
    """A purchase may be posted unpaid and settled later."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    posted = await _post_purchase(client, headers, purchase["id"])

    assert posted["payment_status"] == "unpaid"
    assert posted["paid_amount"] == "0.00"
    assert posted["balance_due"] == "82.00"


async def test_posting_a_purchase_twice_is_refused(owner_client):
    """A posted purchase cannot be posted again."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    response = await client.post(
        f"/api/v1/purchases/{purchase['id']}/post",
        json={"payments": []},
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "purchase.not_posted"


async def test_editing_a_posted_purchase_is_refused(owner_client):
    """Only a draft purchase can be changed."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    response = await client.patch(
        f"/api/v1/purchases/{purchase['id']}",
        json={"notes": "Too late"},
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


async def test_the_two_status_axes_are_independent(owner_client):
    """A GRN against a paid purchase does not move its payment status.

    This is F-45's exact case: *"partial payment with goods received"*.
    A purchase that is fully paid and half received must be
    expressible, and the two axes must not bleed into each other.
    """
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()
    tenders = await payment_method_ids()

    purchase = await _create_purchase(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="20",
    )

    posted = await _post_purchase(
        client,
        headers,
        purchase["id"],
        payments=[
            {
                "payment_method_id": tenders["cash"],
                "amount": "164.00",
            }
        ],
    )
    assert posted["payment_status"] == "paid"
    assert posted["goods_receipt_status"] == "pending"

    # Ten of twenty arrives.
    receipt = await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="10",
        purchase_id=purchase["id"],
    )
    response = await client.post(
        f"/api/v1/goods-receipts/{receipt['id']}/post", headers=headers
    )
    assert response.status_code == 200, response.text

    async with AsyncSessionLocal() as session:
        refreshed = (
            await session.execute(
                select(Purchase).where(Purchase.id == uuid.UUID(purchase["id"]))
            )
        ).scalar_one()
        assert refreshed.goods_receipt_status == "partial"
        # The payment axis is **unchanged** by the receipt.
        assert refreshed.payment_status == "paid"
        assert refreshed.paid_amount == Decimal("164.00")
        assert refreshed.balance_due == Decimal("0.00")


async def test_a_purchase_list_can_be_filtered_on_either_axis(owner_client):
    """The two axes are filterable independently."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()
    tenders = await payment_method_ids()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(
        client,
        headers,
        purchase["id"],
        payments=[
            {
                "payment_method_id": tenders["cash"],
                "amount": "50.00",
            }
        ],
    )

    response = await client.get(
        "/api/v1/purchases",
        params={"payment_status": "partial", "supplier_id": supplier["id"]},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    rows = response.json()
    assert len(rows) == 1
    assert rows[0]["payment_status"] == "partial"
    assert rows[0]["goods_receipt_status"] == "pending"

    # The receipt axis filters independently of the payment axis.
    received = await client.get(
        "/api/v1/purchases",
        params={"goods_receipt_status": "received", "supplier_id": supplier["id"]},
        headers=headers,
    )
    assert received.status_code == 200, received.text
    assert received.json() == []


async def test_a_purchase_post_is_audited(owner_client):
    """The posting writes an audit row."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(AuditLog).where(
                    AuditLog.action == "purchase.posted",
                    AuditLog.entity_id == uuid.UUID(purchase["id"]),
                )
            )
        ).scalar_one_or_none()
        assert row is not None


# --- purchase returns --------------------------------------------------------


async def test_a_purchase_return_is_pending_and_credits_nothing(owner_client):
    """A raised return is a request, not a credit."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    batch_id = await _received_batch(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="10",
    )

    row = await _create_return(
        client,
        headers,
        purchase_id=purchase["id"],
        supplier_id=supplier["id"],
        medicine_id=medicine,
        batch_id=batch_id,
    )

    assert row["return_number"].startswith("PR-")
    assert row["status"] == "pending"
    # The credit is **not** issued yet.
    assert row["credit_issued_at"] is None

    async with AsyncSessionLocal() as session:
        movements = list(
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
        # Only the original receipt movement exists.
        assert len(movements) == 1


async def test_an_invalid_reason_code_is_refused(owner_client):
    """The reason is one of five controlled values."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    batch_id = await _received_batch(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    response = await client.post(
        "/api/v1/purchase-returns",
        json={
            "purchase_id": purchase["id"],
            "supplier_id": supplier["id"],
            "reason_code": "because",
            "items": [
                {
                    "medicine_id": medicine,
                    "batch_id": batch_id,
                    "quantity": "5",
                    "unit_price": "8.20",
                }
            ],
        },
        headers={**headers, "Idempotency-Key": f"return-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


async def test_all_five_reason_codes_are_accepted(owner_client):
    """Each of the five reasons is a valid return."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    batch_id = await _received_batch(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    for reason in (
        "expired",
        "damaged",
        "wrong_item",
        "quality_issue",
        "over_stock",
    ):
        row = await _create_return(
            client,
            headers,
            purchase_id=purchase["id"],
            supplier_id=supplier["id"],
            medicine_id=medicine,
            batch_id=batch_id,
            reason_code=reason,
        )
        assert row["reason_code"] == reason
        assert row["status"] == "pending"


async def test_approving_a_restock_return_writes_a_positive_movement(owner_client):
    """`restock` puts the goods back, with a **positive** delta."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    batch_id = await _received_batch(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    row = await _create_return(
        client,
        headers,
        purchase_id=purchase["id"],
        supplier_id=supplier["id"],
        medicine_id=medicine,
        batch_id=batch_id,
        quantity="4",
        disposition="restock",
        restock_quantity="4",
    )

    response = await client.post(
        f"/api/v1/purchase-returns/{row['id']}/approve", headers=headers
    )
    assert response.status_code == 200, response.text

    body = response.json()["data"]
    assert body["status"] == "completed"
    assert body["credit_issued_at"] is not None
    assert body["approved_by"] is not None

    async with AsyncSessionLocal() as session:
        movements = list(
            (
                await session.execute(
                    select(StockMovement)
                    .where(StockMovement.batch_id == uuid.UUID(batch_id))
                    .order_by(StockMovement.occurred_at, StockMovement.id)
                )
            )
            .scalars()
            .all()
        )
        assert len(movements) == 2
        movement = movements[-1]
        assert movement.movement_type == "purchase_return"
        assert movement.quantity_delta == Decimal("4.000")
        assert movement.quantity_delta > 0
        assert (
            movement.quantity_after
            == movement.quantity_before + movement.quantity_delta
        )

        level = (
            await session.execute(
                select(StockLevel).where(StockLevel.batch_id == uuid.UUID(batch_id))
            )
        ).scalar_one()
        # The receipt put 10 on the shelf; the return put 4 back.
        assert level.quantity_on_hand == Decimal("14.000")
        assert level.quantity_available == Decimal("14.000")


async def test_approving_a_supplier_return_writes_no_movement(owner_client):
    """`supplier` means the goods leave the building — no movement."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    batch_id = await _received_batch(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    row = await _create_return(
        client,
        headers,
        purchase_id=purchase["id"],
        supplier_id=supplier["id"],
        medicine_id=medicine,
        batch_id=batch_id,
        disposition="supplier",
    )

    response = await client.post(
        f"/api/v1/purchase-returns/{row['id']}/approve", headers=headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "completed"

    async with AsyncSessionLocal() as session:
        movements = list(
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


async def test_approving_a_quarantine_return_marks_the_batch(owner_client):
    """`quarantine` holds the goods: the batch is no longer sellable."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    batch_id = await _received_batch(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    row = await _create_return(
        client,
        headers,
        purchase_id=purchase["id"],
        supplier_id=supplier["id"],
        medicine_id=medicine,
        batch_id=batch_id,
        disposition="quarantine",
    )

    response = await client.post(
        f"/api/v1/purchase-returns/{row['id']}/approve", headers=headers
    )
    assert response.status_code == 200, response.text

    async with AsyncSessionLocal() as session:
        batch = (
            await session.execute(
                select(MedicineBatch).where(MedicineBatch.id == uuid.UUID(batch_id))
            )
        ).scalar_one()
        assert batch.status == "quarantined"

        movements = list(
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


async def test_approving_a_dispose_return_writes_no_movement(owner_client):
    """`dispose` destroys the goods — no movement."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    batch_id = await _received_batch(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    row = await _create_return(
        client,
        headers,
        purchase_id=purchase["id"],
        supplier_id=supplier["id"],
        medicine_id=medicine,
        batch_id=batch_id,
        disposition="dispose",
    )

    response = await client.post(
        f"/api/v1/purchase-returns/{row['id']}/approve", headers=headers
    )
    assert response.status_code == 200, response.text

    async with AsyncSessionLocal() as session:
        movements = list(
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


async def test_rejecting_a_return_credits_nothing_and_moves_nothing(owner_client):
    """A rejected return issues no credit and writes no movement."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    batch_id = await _received_batch(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    row = await _create_return(
        client,
        headers,
        purchase_id=purchase["id"],
        supplier_id=supplier["id"],
        medicine_id=medicine,
        batch_id=batch_id,
        disposition="restock",
        restock_quantity="4",
    )

    response = await client.post(
        f"/api/v1/purchase-returns/{row['id']}/reject",
        json={"reason": "The supplier will not accept it."},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    body = response.json()["data"]
    assert body["status"] == "rejected"
    # **No** credit was issued.
    assert body["credit_issued_at"] is None

    async with AsyncSessionLocal() as session:
        movements = list(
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

        refreshed = (
            await session.execute(
                select(PurchaseReturn).where(PurchaseReturn.id == uuid.UUID(row["id"]))
            )
        ).scalar_one()
        assert refreshed.credit_issued_at is None


async def test_a_rejected_return_cannot_be_approved_afterwards(owner_client):
    """A rejected return is terminal."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    batch_id = await _received_batch(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    row = await _create_return(
        client,
        headers,
        purchase_id=purchase["id"],
        supplier_id=supplier["id"],
        medicine_id=medicine,
        batch_id=batch_id,
    )

    rejected = await client.post(
        f"/api/v1/purchase-returns/{row['id']}/reject",
        json={"reason": "Rejected."},
        headers=headers,
    )
    assert rejected.status_code == 200, rejected.text

    approved = await client.post(
        f"/api/v1/purchase-returns/{row['id']}/approve", headers=headers
    )
    assert approved.status_code == 422, approved.text


async def test_a_return_needs_an_idempotency_key(owner_client):
    """A create without the `Idempotency-Key` header is refused."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    batch_id = await _received_batch(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    response = await client.post(
        "/api/v1/purchase-returns",
        json={
            "purchase_id": purchase["id"],
            "supplier_id": supplier["id"],
            "reason_code": "damaged",
            "items": [
                {
                    "medicine_id": medicine,
                    "batch_id": batch_id,
                    "quantity": "5",
                    "unit_price": "8.20",
                }
            ],
        },
        headers=headers,
    )
    assert response.status_code == 422, response.text


async def test_a_repeat_of_the_idempotency_key_returns_the_original_return(
    owner_client,
):
    """The same key twice is one return, not two."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )
    await _post_purchase(client, headers, purchase["id"])

    batch_id = await _received_batch(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    key = f"return-{uuid.uuid4().hex}"

    first = await _create_return(
        client,
        headers,
        purchase_id=purchase["id"],
        supplier_id=supplier["id"],
        medicine_id=medicine,
        batch_id=batch_id,
        idempotency_key=key,
    )
    second = await _create_return(
        client,
        headers,
        purchase_id=purchase["id"],
        supplier_id=supplier["id"],
        medicine_id=medicine,
        batch_id=batch_id,
        idempotency_key=key,
    )

    assert first["id"] == second["id"]
    assert first["return_number"] == second["return_number"]

    async with AsyncSessionLocal() as session:
        count = len(
            list(
                (
                    await session.execute(
                        select(PurchaseReturnItem).where(
                            PurchaseReturnItem.purchase_return_id
                            == uuid.UUID(first["id"])
                        )
                    )
                )
                .scalars()
                .all()
            )
        )
        assert count == 1


async def test_rejecting_a_return_needs_the_approval_permission():
    """Rejecting is an approval act, so it takes the approval permission.

    The person who raised the return is not the person who decides it
    does not go ahead.
    """
    raiser_email = await _make_staff_with_permissions(
        [
            "purchases.process_returns",
            "purchases.view_purchases",
            "purchases.manage_suppliers",
            "purchases.create_purchase_orders",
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

        raiser_headers = {"X-CSRF-Token": raiser_csrf}
        approver_headers = {"X-CSRF-Token": approver_csrf}

        supplier = await _create_supplier(raiser, raiser_headers)
        medicine = await seed_medicine()
        units = await unit_ids()

        purchase = await _create_purchase(
            raiser,
            raiser_headers,
            supplier_id=supplier["id"],
            medicine_id=medicine,
            unit_id=units["PCS"],
        )
        await _post_purchase(raiser, raiser_headers, purchase["id"])

        batch_id = await _received_batch(
            raiser,
            raiser_headers,
            supplier_id=supplier["id"],
            medicine_id=medicine,
            unit_id=units["PCS"],
        )

        row = await _create_return(
            raiser,
            raiser_headers,
            purchase_id=purchase["id"],
            supplier_id=supplier["id"],
            medicine_id=medicine,
            batch_id=batch_id,
        )

        # The raiser cannot reject their own return.
        refused = await raiser.post(
            f"/api/v1/purchase-returns/{row['id']}/reject",
            json={"reason": "Not allowed."},
            headers=raiser_headers,
        )
        assert refused.status_code == 403, refused.text
        assert refused.json()["error"]["code"] == "permission.denied"

        # The approver can.
        accepted = await approver.post(
            f"/api/v1/purchase-returns/{row['id']}/reject",
            json={"reason": "The supplier will not accept it."},
            headers=approver_headers,
        )
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["data"]["status"] == "rejected"


async def test_a_return_against_an_unposted_purchase_is_refused(owner_client):
    """Goods cannot be returned against a purchase that was never posted."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    batch_id = await _received_batch(
        client, headers, supplier_id=supplier["id"], medicine_id=medicine
    )

    response = await client.post(
        "/api/v1/purchase-returns",
        json={
            "purchase_id": purchase["id"],
            "supplier_id": supplier["id"],
            "reason_code": "damaged",
            "items": [
                {
                    "medicine_id": medicine,
                    "batch_id": batch_id,
                    "quantity": "5",
                    "unit_price": "8.20",
                }
            ],
        },
        headers={**headers, "Idempotency-Key": f"return-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "purchase.not_posted"


async def test_the_purchase_lines_carry_their_received_quantity(owner_client):
    """The purchase's lines record what has actually arrived."""
    client, headers = owner_client

    supplier = await _create_supplier(client, headers)
    medicine = await seed_medicine()

    purchase = await _create_purchase(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="20",
    )
    await _post_purchase(client, headers, purchase["id"])

    receipt = await _create_receipt(
        client,
        headers,
        supplier_id=supplier["id"],
        medicine_id=medicine,
        quantity="10",
        purchase_id=purchase["id"],
    )
    response = await client.post(
        f"/api/v1/goods-receipts/{receipt['id']}/post", headers=headers
    )
    assert response.status_code == 200, response.text

    async with AsyncSessionLocal() as session:
        items = list(
            (
                await session.execute(
                    select(PurchaseItem).where(
                        PurchaseItem.purchase_id == uuid.UUID(purchase["id"])
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(items) == 1
        assert items[0].received_quantity == Decimal("10.000")
