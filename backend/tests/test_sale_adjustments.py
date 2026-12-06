"""The adjustments to a posted sale — payments, voids and returns.

A posted sale is **immutable**. The three corrections under test are not
edits but **new documents against the sale** (api-contracts §5.4-§5.6):

- an **additional tender** settles the balance a cash tender left, and
  the sale's `payment_status` is **recomputed** from the sum of the
  tenders on every write — never accepted from a client,
- a **void** marks the sale `voided` and puts the stock back as
  **reversing** `stock_movements` rows. The sale row's money is never
  edited, and a sale with returns against it cannot be voided,
- a **return** refunds **from the original sale lines' snapshots**, never
  from today's price (ACC-7). Restock is approved **per item**, so an
  item that is not restocked changes the money but not the stock, and a
  cash refund needs explicit approval (DEC-18).
"""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from tests.pos_fixtures import (
    open_register_session,
    payment_method_ids,
    seed_batch,
    seed_medicine,
    seed_stock,
    stock_level_for,
    unit_ids,
)

from app.database.session import AsyncSessionLocal
from app.models.audit_logs import AuditLog
from app.models.sale_items import SaleItem
from app.models.sale_payments import SalePayment
from app.models.sale_return_items import SaleReturnItem
from app.models.sale_returns import SaleReturn
from app.models.stock_movements import StockMovement


async def _cart(medicine_id: str, *, quantity: str = "10.000") -> dict:
    """A cart body for one line."""
    units = await unit_ids()
    return {
        "items": [
            {
                "medicine_id": medicine_id,
                "batch_id": None,
                "quantity": quantity,
                "unit_id": units["BOX"],
                "discount_percent": "0.0000",
            }
        ]
    }


async def _cash_body(
    medicine_id: str,
    *,
    quantity: str = "10.000",
    amount: str = "125.00",
    owner_id: str,
) -> dict:
    """A cart body with a cash tender and an open register session."""
    methods = await payment_method_ids()
    body = await _cart(medicine_id, quantity=quantity)
    body["cash_register_session_id"] = await open_register_session(
        staff_member_id=owner_id
    )
    body["payments"] = [{"payment_method_id": methods["cash"], "amount": amount}]
    return body


async def _post_sale(client, headers, body) -> dict:
    """Post a sale and return its summary."""
    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = str(uuid.uuid4())
    response = await client.post("/api/v1/sales", json=body, headers=request_headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def _a_sale(client, headers, owner, *, quantity="10.000", amount="125.00"):
    """A posted sale of ten boxes at 12.50, and the batch it came from."""
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    body = await _cash_body(
        medicine_id,
        quantity=quantity,
        amount=amount,
        owner_id=str(owner["staff_member_id"]),
    )
    posted = await _post_sale(client, headers, body)
    return posted, medicine_id, batch_id


def _key() -> str:
    """A fresh idempotency key."""
    return str(uuid.uuid4())


async def _part_paid_sale(client, headers, owner, *, tendered="25.00") -> dict:
    """A sale of 125.00 that has only partly been paid.

    A balance left on a sale is what an additional tender settles, so the
    tests that record one need a sale that is not already settled.
    """
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    methods = await payment_method_ids()
    body = await _cart(medicine_id, quantity="10.000")
    body["cash_register_session_id"] = await open_register_session(
        staff_member_id=str(owner["staff_member_id"])
    )
    body["payments"] = [{"payment_method_id": methods["cash"], "amount": tendered}]
    return await _post_sale(client, headers, body)


async def _movements_for(batch_id: str) -> list[StockMovement]:
    """The movements of a batch, oldest first."""
    async with AsyncSessionLocal() as session:
        return list(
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


# --- the additional tender ----------------------------------------------------


@pytest.mark.asyncio
async def test_a_card_tender_settles_the_balance(client, owner_client, owner) -> None:
    """A sale part-paid in cash is settled by a later card payment."""
    http_client, headers = owner_client
    methods = await payment_method_ids()

    # Only 25.00 of the 125.00 is tendered, so a balance is left.
    posted = await _part_paid_sale(http_client, headers, owner)

    assert posted["payment_status"] == "partial"
    assert posted["balance_due"] == "100.00"

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/payments",
        json={
            "payment_method_id": methods["card"],
            "amount": "100.00",
            "reference_number": "AUTH-9911",
        },
        headers=request_headers,
    )

    assert response.status_code == 201, response.text
    data = response.json()["data"]

    # The status is **recomputed** from the sum of the tenders.
    assert data["payment_status"] == "paid"
    assert data["paid_amount"] == "125.00"
    assert data["balance_due"] == "0.00"
    assert len(data["payments"]) == 2


@pytest.mark.asyncio
async def test_a_repeated_tender_is_not_recorded_twice(
    client, owner_client, owner
) -> None:
    """The same key returns the original tender, not a second one."""
    http_client, headers = owner_client
    posted = await _part_paid_sale(http_client, headers, owner)
    methods = await payment_method_ids()

    key = _key()
    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = key
    body = {
        "payment_method_id": methods["card"],
        "amount": "100.00",
        "reference_number": "AUTH-4242",
    }

    first = await http_client.post(
        f"/api/v1/sales/{posted['id']}/payments", json=body, headers=request_headers
    )
    assert first.status_code == 201, first.text

    second = await http_client.post(
        f"/api/v1/sales/{posted['id']}/payments", json=body, headers=request_headers
    )

    # A repeat is **not** a new tender, so it is `200`, not `201`.
    assert second.status_code == 200, second.text
    assert len(second.json()["data"]["payments"]) == 2

    async with AsyncSessionLocal() as session:
        count = (
            await session.execute(
                select(func.count(SalePayment.id)).where(
                    SalePayment.sale_id == uuid.UUID(posted["id"])
                )
            )
        ).scalar_one()
    assert count == 2


@pytest.mark.asyncio
async def test_a_tender_without_the_key_is_refused(client, owner_client, owner) -> None:
    """A tender without an idempotency key is a validation failure."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    methods = await payment_method_ids()

    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/payments",
        json={"payment_method_id": methods["cash"], "amount": "10.00"},
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_a_tender_above_the_balance_is_refused(
    client, owner_client, owner
) -> None:
    """A tender may not exceed what is owed — the excess is not absorbed."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    methods = await payment_method_ids()

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/payments",
        json={
            "payment_method_id": methods["card"],
            "amount": "500.00",
            "reference_number": "AUTH-1",
        },
        headers=request_headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "sale.overpayment_not_allowed"


@pytest.mark.asyncio
async def test_a_card_tender_needs_a_reference(client, owner_client, owner) -> None:
    """A method that requires a reference refuses one without it."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    methods = await payment_method_ids()

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/payments",
        json={"payment_method_id": methods["card"], "amount": "125.00"},
        headers=request_headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "payment.reference_required"


@pytest.mark.asyncio
async def test_a_tender_against_an_unknown_sale_is_a_404(client, owner_client) -> None:
    """A tender against a sale that does not exist is not an empty sale."""
    http_client, headers = owner_client
    methods = await payment_method_ids()

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{uuid.uuid4()}/payments",
        json={
            "payment_method_id": methods["cash"],
            "amount": "10.00",
        },
        headers=request_headers,
    )

    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "sale.not_found"


# --- the void -----------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_void_puts_the_stock_back(client, owner_client, owner) -> None:
    """The void writes reversing movements and restores the shelf."""
    http_client, headers = owner_client
    posted, _medicine_id, batch_id = await _a_sale(http_client, headers, owner)

    level = await stock_level_for(batch_id)
    assert level is not None
    assert level.quantity_on_hand == Decimal("90.000")

    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/void",
        json={"reason": "Customer changed their mind"},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "voided"

    # The stock is back.
    level = await stock_level_for(batch_id)
    assert level.quantity_on_hand == Decimal("100.000")
    assert level.quantity_available == Decimal("100.000")

    # The reversal is a **new** movement — the ledger is append-only.
    movements = await _movements_for(batch_id)
    assert len(movements) == 2
    assert movements[0].quantity_delta == Decimal("-10.000")
    assert movements[1].quantity_delta == Decimal("10.000")
    assert movements[1].quantity_after == Decimal("100.000")


@pytest.mark.asyncio
async def test_a_void_never_edits_the_money(client, owner_client, owner) -> None:
    """A void unwinds the sale's consequences; it does not rewrite its money."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)

    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/void",
        json={"reason": "Wrong medicine"},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]

    # The money is exactly what it was.
    assert data["grand_total"] == "125.00"
    assert data["paid_amount"] == "125.00"
    assert data["subtotal"] == "125.00"


@pytest.mark.asyncio
async def test_a_void_is_audited_with_its_reason(client, owner_client, owner) -> None:
    """A void is never silent — the reason is in the audit trail."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)

    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/void",
        json={"reason": "Customer changed their mind"},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(AuditLog).where(
                    AuditLog.action == "sale.voided",
                    AuditLog.entity_id == uuid.UUID(posted["id"]),
                )
            )
        ).scalar_one()

    assert row.reason == "Customer changed their mind"


@pytest.mark.asyncio
async def test_a_void_needs_a_reason(client, owner_client, owner) -> None:
    """A void without a reason is refused."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)

    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/void",
        json={"reason": ""},
        headers=headers,
    )

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_a_sale_with_returns_cannot_be_voided(
    client, owner_client, owner
) -> None:
    """The two operations would disagree about the stock."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)

    # A return against the sale.
    async with AsyncSessionLocal() as session:
        item = (
            await session.execute(
                select(SaleItem).where(SaleItem.sale_id == uuid.UUID(posted["id"]))
            )
        ).scalar_one()

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    returned = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(item.id),
                    "quantity": "1.000",
                    "restock_quantity": "0.000",
                    "disposition": "dispose",
                }
            ],
            "refund_amount": "12.50",
        },
        headers=request_headers,
    )
    assert returned.status_code == 201, returned.text

    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/void",
        json={"reason": "Changed their mind"},
        headers=headers,
    )

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "sale.not_voidable"


@pytest.mark.asyncio
async def test_a_voided_sale_takes_no_more_money(client, owner_client, owner) -> None:
    """A voided sale has been unwound — nothing more may be written to it."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    methods = await payment_method_ids()

    voided = await http_client.post(
        f"/api/v1/sales/{posted['id']}/void",
        json={"reason": "Wrong medicine"},
        headers=headers,
    )
    assert voided.status_code == 200, voided.text

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/payments",
        json={"payment_method_id": methods["cash"], "amount": "10.00"},
        headers=request_headers,
    )

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "sale.already_posted"


# --- the return ---------------------------------------------------------------


async def _the_line(sale_id: str) -> SaleItem:
    """The one line of a sale."""
    async with AsyncSessionLocal() as session:
        return (
            await session.execute(
                select(SaleItem).where(SaleItem.sale_id == uuid.UUID(sale_id))
            )
        ).scalar_one()


@pytest.mark.asyncio
async def test_a_return_refunds_from_the_original_line(
    client, owner_client, owner
) -> None:
    """The refund is a refund of what the customer actually paid (ACC-7)."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    line = await _the_line(posted["id"])

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(line.id),
                    "quantity": "2.000",
                    "restock_quantity": "0.000",
                    "disposition": "dispose",
                }
            ],
            "refund_amount": "25.00",
        },
        headers=request_headers,
    )

    assert response.status_code == 201, response.text
    data = response.json()["data"]

    # Two of ten boxes at 12.50 is 25.00, read from the **snapshot**.
    assert data["total_amount"] == "25.00"
    assert data["refund_amount"] == "25.00"
    assert len(data["items"]) == 1
    assert data["items"][0]["unit_price"] == "12.50"
    assert data["items"][0]["line_total"] == "25.00"
    assert data["items"][0]["quantity"] == "2.000"


@pytest.mark.asyncio
async def test_an_approved_item_goes_back_on_the_shelf(
    client, owner_client, owner
) -> None:
    """A restocked item writes a movement and the stock comes back."""
    http_client, headers = owner_client
    posted, _medicine_id, batch_id = await _a_sale(http_client, headers, owner)
    line = await _the_line(posted["id"])

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "wrong_item",
            "restock_approved": True,
            "items": [
                {
                    "sale_item_id": str(line.id),
                    "quantity": "2.000",
                    "restock_quantity": "2.000",
                    "disposition": "return_to_stock",
                }
            ],
            "refund_amount": "25.00",
        },
        headers=request_headers,
    )

    assert response.status_code == 201, response.text

    level = await stock_level_for(batch_id)
    assert level.quantity_on_hand == Decimal("92.000")
    assert level.quantity_available == Decimal("92.000")

    movements = await _movements_for(batch_id)
    assert len(movements) == 2
    assert movements[1].quantity_delta == Decimal("2.000")


@pytest.mark.asyncio
async def test_an_unapproved_item_changes_the_money_not_the_stock(
    client, owner_client, owner
) -> None:
    """An item that is not restocked writes no movement (ACC-7)."""
    http_client, headers = owner_client
    posted, _medicine_id, batch_id = await _a_sale(http_client, headers, owner)
    line = await _the_line(posted["id"])

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(line.id),
                    "quantity": "2.000",
                    "restock_quantity": "0.000",
                    "disposition": "quarantine",
                }
            ],
            "refund_amount": "25.00",
        },
        headers=request_headers,
    )

    assert response.status_code == 201, response.text

    # The money moved; the shelf did not.
    level = await stock_level_for(batch_id)
    assert level.quantity_on_hand == Decimal("90.000")

    movements = await _movements_for(batch_id)
    assert len(movements) == 1


@pytest.mark.asyncio
async def test_a_partial_return_leaves_the_sale_partially_returned(
    client, owner_client, owner
) -> None:
    """The sale's status follows how much came back."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    line = await _the_line(posted["id"])

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(line.id),
                    "quantity": "2.000",
                    "restock_quantity": "0.000",
                    "disposition": "dispose",
                }
            ],
            "refund_amount": "25.00",
        },
        headers=request_headers,
    )

    assert response.status_code == 201, response.text

    reread = await http_client.get(f"/api/v1/sales/{posted['id']}", headers=headers)
    assert reread.status_code == 200, reread.text
    assert reread.json()["status"] == "partially_returned"


@pytest.mark.asyncio
async def test_a_full_return_marks_the_sale_returned(
    client, owner_client, owner
) -> None:
    """Everything came back, so the sale is returned."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    line = await _the_line(posted["id"])

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(line.id),
                    "quantity": "10.000",
                    "restock_quantity": "0.000",
                    "disposition": "dispose",
                }
            ],
            "refund_amount": "125.00",
        },
        headers=request_headers,
    )

    assert response.status_code == 201, response.text

    reread = await http_client.get(f"/api/v1/sales/{posted['id']}", headers=headers)
    assert reread.json()["status"] == "returned"
    # The whole amount came back, so the sale is refunded.
    assert reread.json()["payment_status"] == "refunded"


@pytest.mark.asyncio
async def test_more_than_was_sold_cannot_be_returned(
    client, owner_client, owner
) -> None:
    """A line cannot be returned more than it was sold."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    line = await _the_line(posted["id"])

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(line.id),
                    "quantity": "11.000",
                    "restock_quantity": "0.000",
                    "disposition": "dispose",
                }
            ],
            "refund_amount": "12.50",
        },
        headers=request_headers,
    )

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_a_refund_above_what_was_paid_is_refused(
    client, owner_client, owner
) -> None:
    """The refund is bounded by the amount actually paid (DEC-18)."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    line = await _the_line(posted["id"])

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(line.id),
                    "quantity": "1.000",
                    "restock_quantity": "0.000",
                    "disposition": "dispose",
                }
            ],
            "refund_amount": "500.00",
        },
        headers=request_headers,
    )

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_a_cash_refund_needs_approval(client, owner_client, owner) -> None:
    """A cash refund is not given without saying so (DEC-18)."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    line = await _the_line(posted["id"])
    methods = await payment_method_ids()

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    refused = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(line.id),
                    "quantity": "1.000",
                    "restock_quantity": "0.000",
                    "disposition": "dispose",
                }
            ],
            "refund_amount": "12.50",
            "refund_method_id": methods["cash"],
            "cash_refund_approved": False,
        },
        headers=request_headers,
    )

    assert refused.status_code == 422, refused.text

    request_headers["Idempotency-Key"] = _key()
    approved = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(line.id),
                    "quantity": "1.000",
                    "restock_quantity": "0.000",
                    "disposition": "dispose",
                }
            ],
            "refund_amount": "12.50",
            "refund_method_id": methods["cash"],
            "cash_refund_approved": True,
        },
        headers=request_headers,
    )

    assert approved.status_code == 201, approved.text


@pytest.mark.asyncio
async def test_a_repeated_return_is_not_processed_twice(
    client, owner_client, owner
) -> None:
    """A repeat of the same key returns the original return."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    line = await _the_line(posted["id"])

    key = _key()
    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = key
    body = {
        "reason_code": "damaged",
        "items": [
            {
                "sale_item_id": str(line.id),
                "quantity": "2.000",
                "restock_quantity": "0.000",
                "disposition": "dispose",
            }
        ],
        "refund_amount": "25.00",
    }

    first = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns", json=body, headers=request_headers
    )
    assert first.status_code == 201, first.text

    second = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns", json=body, headers=request_headers
    )

    assert second.status_code == 200, second.text
    assert second.json()["data"]["id"] == first.json()["data"]["id"]

    async with AsyncSessionLocal() as session:
        count = (
            await session.execute(
                select(func.count(SaleReturn.id)).where(
                    SaleReturn.sale_id == uuid.UUID(posted["id"])
                )
            )
        ).scalar_one()
        items = (
            await session.execute(
                select(func.count(SaleReturnItem.id)).where(
                    SaleReturnItem.sale_return_id
                    == uuid.UUID(first.json()["data"]["id"])
                )
            )
        ).scalar_one()

    assert count == 1
    assert items == 1


@pytest.mark.asyncio
async def test_a_return_against_an_unknown_sale_is_a_404(client, owner_client) -> None:
    """A return against a sale that does not exist is a 404."""
    http_client, headers = owner_client

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{uuid.uuid4()}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(uuid.uuid4()),
                    "quantity": "1.000",
                    "restock_quantity": "0.000",
                    "disposition": "dispose",
                }
            ],
            "refund_amount": "10.00",
        },
        headers=request_headers,
    )

    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "sale.not_found"


@pytest.mark.asyncio
async def test_a_return_against_a_line_of_another_sale_is_refused(
    client, owner_client, owner
) -> None:
    """A return may only name lines of the sale it is against."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    other, _other_medicine, _other_batch = await _a_sale(http_client, headers, owner)
    foreign_line = await _the_line(other["id"])

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = _key()
    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(foreign_line.id),
                    "quantity": "1.000",
                    "restock_quantity": "0.000",
                    "disposition": "dispose",
                }
            ],
            "refund_amount": "12.50",
        },
        headers=request_headers,
    )

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_a_return_without_the_key_is_refused(client, owner_client, owner) -> None:
    """A return without an idempotency key is a validation failure."""
    http_client, headers = owner_client
    posted, _medicine_id, _batch_id = await _a_sale(http_client, headers, owner)
    line = await _the_line(posted["id"])

    response = await http_client.post(
        f"/api/v1/sales/{posted['id']}/returns",
        json={
            "reason_code": "damaged",
            "items": [
                {
                    "sale_item_id": str(line.id),
                    "quantity": "1.000",
                    "restock_quantity": "0.000",
                    "disposition": "dispose",
                }
            ],
            "refund_amount": "12.50",
        },
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_a_caller_without_the_permission_may_not_void(
    client,
) -> None:
    """Voiding a sale is not public."""
    response = await client.post(
        f"/api/v1/sales/{uuid.uuid4()}/void",
        json={"reason": "Changed their mind"},
    )

    assert response.status_code == 401, response.text
