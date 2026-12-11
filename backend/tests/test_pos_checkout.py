"""The checkout — the transactional sale.

The rules under test, all from spec §5.3-§5.7 and api-contracts §5.2:

- the server is the **sole authority** on price, discount, tax and totals,
  and a tampered client price cannot change the recorded sale,
- FEFO is the default, and a line that exceeds the first batch's stock is
  **split across batches**,
- expired, quarantined and recalled batches are **never sold**,
- a batch override needs the permission and a reason, and it is audited,
- the whole checkout is **one transaction** — on any failure it rolls back
  and **zero rows remain**,
- `Idempotency-Key` makes a retry return the original sale,
- the change is computed **server-side**,
- the stock rows are locked `FOR UPDATE`, so two terminals cannot both sell
  the last unit.
"""

import uuid

import pytest
from sqlalchemy import func, select
from tests.pos_fixtures import (
    open_register_session,
    payment_method_ids,
    seed_batch,
    seed_customer,
    seed_customer_group,
    seed_medicine,
    seed_stock,
    stock_level_for,
    unit_ids,
)

from app.database.session import AsyncSessionLocal
from app.models.audit_logs import AuditLog
from app.models.sale_items import SaleItem
from app.models.sale_payments import SalePayment
from app.models.sales import Sale
from app.models.stock_movements import StockMovement


async def _cart(medicine_id: str, *, quantity: str = "10", **extra) -> dict:
    """A cart body for one line."""
    units = await unit_ids()
    item = {
        "medicine_id": medicine_id,
        "batch_id": None,
        "quantity": quantity,
        "unit_id": units["BOX"],
        "discount_percent": "0.0000",
    }
    item.update(extra)
    return {"items": [item]}


async def _cash_body(
    medicine_id: str,
    *,
    quantity: str = "10",
    amount: str = "125.00",
    **extra,
) -> dict:
    """A cart body with a cash tender and an open register session.

    DEC-15: a cash sale is posted against a drawer session, so every cash
    checkout in the tests opens one.
    """
    methods = await payment_method_ids()
    body = await _cart(medicine_id, quantity=quantity, **extra)
    body["cash_register_session_id"] = await open_register_session(
        staff_member_id=str(await _owner_id())
    )
    body["payments"] = [{"payment_method_id": methods["cash"], "amount": amount}]
    return body


async def _checkout(
    client,
    headers: dict,
    body: dict,
    *,
    key: str | None = None,
):
    """A checkout request with an `Idempotency-Key`."""
    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = key or str(uuid.uuid4())
    return await client.post("/api/v1/sales", json=body, headers=request_headers)


async def _count_sales() -> int:
    """How many sales exist."""
    async with AsyncSessionLocal() as session:
        return (await session.execute(select(func.count(Sale.id)))).scalar_one()


# --- the happy path ------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_sale_is_posted_with_the_server_s_prices(owner_client) -> None:
    """The recorded sale carries the server's figures, not the client's."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    methods = await payment_method_ids()
    body = await _cart(medicine_id, quantity="10")
    body["cash_register_session_id"] = await open_register_session(
        staff_member_id=str(await _owner_id())
    )
    body["payments"] = [{"payment_method_id": methods["cash"], "amount": "125.00"}]

    response = await _checkout(client, headers, body)

    assert response.status_code == 201, response.text
    data = response.json()["data"]

    assert data["status"] == "posted"
    assert data["payment_status"] == "paid"
    # 10 x 12.50 = 125.00, with no tax rule seeded.
    assert data["subtotal"] == "125.00"
    assert data["grand_total"] == "125.00"
    assert data["tax_total"] == "0.00"
    assert data["change_amount"] == "0.00"
    assert data["balance_due"] == "0.00"
    assert len(data["items"]) == 1
    assert data["items"][0]["quantity"] == "10"
    assert data["items"][0]["unit_price"] == "12.50"


@pytest.mark.asyncio
async def test_the_dry_run_answers_in_the_data_envelope(owner_client) -> None:
    """The validate answer is wrapped, and it carries the server's totals.

    The till reads `data.totals` and `data.items`. A bare body here left
    the current-order panel showing zero for every figure, even though
    the cart held lines.
    """
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    response = await client.post(
        "/api/v1/sales/validate",
        json=await _cart(medicine_id, quantity="10"),
        headers=headers,
    )

    assert response.status_code == 200, response.text

    body = response.json()
    assert "data" in body
    data = body["data"]
    assert data["totals"]["subtotal"] == "125.00"
    assert data["totals"]["grand_total"] == "125.00"
    assert len(data["items"]) == 1
    assert data["items"][0]["line_total"] == "125.00"


async def _owner_id() -> uuid.UUID:
    """The id of the first owner — the fixture's staff member."""
    from app.models.staff_members import StaffMember

    async with AsyncSessionLocal() as session:
        member = (
            (
                await session.execute(
                    select(StaffMember).where(StaffMember.is_owner.is_(True))
                )
            )
            .scalars()
            .first()
        )
        return member.id


@pytest.mark.asyncio
async def test_the_change_is_computed_server_side(owner_client) -> None:
    """The client never says how much change to give."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="200.00")

    response = await _checkout(client, headers, body)

    assert response.status_code == 201, response.text
    data = response.json()["data"]

    assert data["grand_total"] == "125.00"
    assert data["change_amount"] == "75.00"
    assert data["paid_amount"] == "125.00"
    assert data["payments"][0]["amount"] == "200.00"
    assert data["payments"][0]["applied_amount"] == "125.00"
    assert data["payments"][0]["change_amount"] == "75.00"


@pytest.mark.asyncio
async def test_a_part_payment_leaves_a_balance_due(owner_client) -> None:
    """A sale may be part-paid; the balance is recorded, not hidden."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    methods = await payment_method_ids()
    body = await _cart(medicine_id, quantity="10")
    body["payments"] = [
        {
            "payment_method_id": methods["card"],
            "amount": "50.00",
            "reference_number": "AUTH-001",
        }
    ]

    response = await _checkout(client, headers, body)

    assert response.status_code == 201, response.text
    data = response.json()["data"]

    assert data["payment_status"] == "partial"
    assert data["balance_due"] == "75.00"
    assert data["change_amount"] == "0.00"


# --- the stock -----------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_stock_is_deducted_and_the_ledger_records_it(owner_client) -> None:
    """The sale writes a movement row and moves the projection."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")

    response = await _checkout(client, headers, body)
    assert response.status_code == 201, response.text

    level = await stock_level_for(batch_id)
    assert level is not None
    assert level.quantity_on_hand == 90
    assert level.quantity_available == 90

    async with AsyncSessionLocal() as session:
        movement = (
            await session.execute(
                select(StockMovement).where(
                    StockMovement.reference_type == "sale",
                    StockMovement.batch_id == uuid.UUID(batch_id),
                )
            )
        ).scalar_one()

        assert movement.movement_type == "sale"
        assert movement.quantity_delta == -10
        assert movement.quantity_before == 100
        assert movement.quantity_after == 90


@pytest.mark.asyncio
async def test_fefo_picks_the_earliest_expiry_batch(owner_client) -> None:
    """FEFO is the default: the batch that expires soonest is sold first."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    later = await seed_batch(medicine_id, expiry_in_days=300)
    sooner = await seed_batch(medicine_id, expiry_in_days=30)
    await seed_stock(later, on_hand="100")
    await seed_stock(sooner, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")

    response = await _checkout(client, headers, body)
    assert response.status_code == 201, response.text

    data = response.json()["data"]
    assert data["items"][0]["batch_id"] == sooner

    # The later batch is untouched.
    level = await stock_level_for(later)
    assert level.quantity_available == 100


@pytest.mark.asyncio
async def test_a_line_that_exceeds_the_first_batch_is_split(owner_client) -> None:
    """A line too big for one batch draws from the next, expiry ascending."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    first = await seed_batch(medicine_id, expiry_in_days=30)
    second = await seed_batch(medicine_id, expiry_in_days=120)
    await seed_stock(first, on_hand="20")
    await seed_stock(second, on_hand="100")

    body = await _cash_body(medicine_id, quantity="30", amount="375.00")

    response = await _checkout(client, headers, body)
    assert response.status_code == 201, response.text

    data = response.json()["data"]

    # Two lines, one per batch — the receipt names the batch the customer
    # is actually receiving.
    assert len(data["items"]) == 2
    assert data["items"][0]["batch_id"] == first
    assert data["items"][0]["quantity"] == "20"
    assert data["items"][1]["batch_id"] == second
    assert data["items"][1]["quantity"] == "10"
    assert data["grand_total"] == "375.00"

    first_level = await stock_level_for(first)
    second_level = await stock_level_for(second)
    assert first_level.quantity_available == 0
    assert second_level.quantity_available == 90


@pytest.mark.asyncio
async def test_an_expired_batch_is_never_sold(owner_client) -> None:
    """An expired batch is not in the selection, so it cannot be sold."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    expired = await seed_batch(medicine_id, expiry_in_days=-1)
    await seed_stock(expired, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")
    body["items"][0]["batch_id"] = expired

    before = await _count_sales()
    response = await _checkout(client, headers, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "batch.override_not_allowed"

    # Nothing was written.
    assert await _count_sales() == before


@pytest.mark.asyncio
async def test_a_recalled_batch_is_never_sold(owner_client) -> None:
    """A recalled batch is not sellable by anyone, at any price."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    recalled = await seed_batch(medicine_id, status="recalled")
    await seed_stock(recalled, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")
    body["items"][0]["batch_id"] = recalled
    body["items"][0]["batch_override_reason"] = "The earlier batch is recalled"

    response = await _checkout(client, headers, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "batch.override_not_allowed"


@pytest.mark.asyncio
async def test_a_quarantined_batch_is_never_sold(owner_client) -> None:
    """A quarantined batch is not sellable by anyone."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    quarantined = await seed_batch(medicine_id, status="quarantined")
    await seed_stock(quarantined, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")
    body["items"][0]["batch_id"] = quarantined
    body["items"][0]["batch_override_reason"] = "Pending a quality check"

    response = await _checkout(client, headers, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "batch.override_not_allowed"


@pytest.mark.asyncio
async def test_insufficient_stock_is_refused_and_writes_nothing(owner_client) -> None:
    """There is not enough stock, so the whole checkout rolls back."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="5")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")

    before = await _count_sales()
    response = await _checkout(client, headers, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "stock.insufficient"
    assert await _count_sales() == before

    # The stock is untouched.
    level = await stock_level_for(batch_id)
    assert level.quantity_available == 5


# --- the batch override (DEC-5) -----------------------------------------------


@pytest.mark.asyncio
async def test_a_batch_override_is_audited_within_the_sale(owner_client) -> None:
    """The override row is written in the checkout transaction."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    fefo = await seed_batch(medicine_id, expiry_in_days=30)
    chosen = await seed_batch(medicine_id, expiry_in_days=300)
    await seed_stock(fefo, on_hand="100")
    await seed_stock(chosen, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")
    body["items"][0]["batch_id"] = chosen
    body["items"][0]["batch_override_reason"] = "The earlier batch is on hold"

    response = await _checkout(client, headers, body)
    assert response.status_code == 201, response.text

    data = response.json()["data"]
    assert data["items"][0]["batch_id"] == chosen

    async with AsyncSessionLocal() as session:
        audit = (
            (
                await session.execute(
                    select(AuditLog)
                    .where(AuditLog.action == "batch.override")
                    .order_by(AuditLog.occurred_at.desc())
                )
            )
            .scalars()
            .first()
        )

        assert audit.entity_id == uuid.UUID(data["id"])
        assert audit.reason == "The earlier batch is on hold"
        after = audit.after_data
        assert after["batch_id"] == chosen
        assert after["skipped_batch_id"] == fefo


@pytest.mark.asyncio
async def test_an_override_without_a_reason_is_refused(owner_client) -> None:
    """An override needs a written reason."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    # The FEFO batch must hold stock, or there is nothing to override
    # — the chosen batch would simply *be* the FEFO batch.
    fefo = await seed_batch(medicine_id, expiry_in_days=30)
    await seed_stock(fefo, on_hand="100")
    chosen = await seed_batch(medicine_id, expiry_in_days=300)
    await seed_stock(chosen, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")
    body["items"][0]["batch_id"] = chosen

    response = await _checkout(client, headers, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "batch.override_reason_required"


# --- the idempotency ----------------------------------------------------------


@pytest.mark.asyncio
async def test_a_repeat_of_the_same_key_returns_the_original_sale(owner_client) -> None:
    """A retry does not write a second sale."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")

    key = str(uuid.uuid4())
    before = await _count_sales()

    first = await _checkout(client, headers, body, key=key)
    assert first.status_code == 201, first.text

    second = await _checkout(client, headers, body, key=key)
    assert second.status_code == 200, second.text

    assert first.json()["data"]["id"] == second.json()["data"]["id"]
    assert first.json()["data"]["sale_number"] == second.json()["data"]["sale_number"]
    assert await _count_sales() == before + 1

    # The stock was deducted once, not twice.
    level = await stock_level_for(batch_id)
    assert level.quantity_available == 90


@pytest.mark.asyncio
async def test_a_repeat_of_the_same_local_sale_id_returns_the_original(
    owner_client,
) -> None:
    """The offline client's UUID is the primary duplicate guard."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    local_sale_id = str(uuid.uuid4())
    body = await _cash_body(medicine_id, quantity="10", amount="125.00")
    body["local_sale_id"] = local_sale_id

    before = await _count_sales()

    first = await _checkout(client, headers, body)
    assert first.status_code == 201, first.text

    second = await _checkout(client, headers, body)
    assert second.status_code == 200, second.text

    assert first.json()["data"]["id"] == second.json()["data"]["id"]
    assert await _count_sales() == before + 1


@pytest.mark.asyncio
async def test_a_checkout_without_an_idempotency_key_is_refused(owner_client) -> None:
    """The key is required — a write that cannot be retried safely is refused."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")

    response = await client.post("/api/v1/sales", json=body, headers=headers)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


# --- the server is the authority ------------------------------------------------


@pytest.mark.asyncio
async def test_a_tampered_client_price_does_not_change_the_sale(owner_client) -> None:
    """A client-sent price is ignored and recomputed, never compared."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")
    # The client tries to buy ten tablets for one taka each.
    body["items"][0]["unit_price"] = "0.10"
    body["total"] = "1.00"
    body["subtotal"] = "1.00"

    response = await _checkout(client, headers, body)
    assert response.status_code == 201, response.text
    data = response.json()["data"]

    assert data["grand_total"] == "125.00"
    assert data["items"][0]["unit_price"] == "12.50"


@pytest.mark.asyncio
async def test_a_tampered_client_total_does_not_change_the_sale(owner_client) -> None:
    """The total comes from the server's calculation, never from the client."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")
    body["grand_total"] = "1.00"

    response = await _checkout(client, headers, body)

    assert response.status_code == 201, response.text
    assert response.json()["data"]["grand_total"] == "125.00"


# --- the discount (DEC-6) ------------------------------------------------------


@pytest.mark.asyncio
async def test_the_group_discount_applies_to_everyone_who_can_sell(
    owner_client,
) -> None:
    """The group discount is a customer benefit, not a privilege."""
    client, headers = owner_client
    group_id = await seed_customer_group(
        discount_percent="10.0000", max_discount_percent="10.0000"
    )
    customer_id = await seed_customer(customer_group_id=group_id)

    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    body = await _cash_body(medicine_id, quantity="10", amount="125.00")
    body["customer_id"] = customer_id

    response = await _checkout(client, headers, body)

    assert response.status_code == 201, response.text
    data = response.json()["data"]

    # 10 x 12.50 = 125.00, less 10% = 112.50.
    assert data["line_discount_total"] == "12.50"
    assert data["grand_total"] == "112.50"
    assert data["items"][0]["discount_percent"] == "10.0000"


@pytest.mark.asyncio
async def test_a_discount_above_the_group_cap_is_refused(owner_client) -> None:
    """A cashier may not exceed the group's cap (DEC-6)."""
    client, headers = owner_client
    group_id = await seed_customer_group(
        discount_percent="0.0000", max_discount_percent="5.0000"
    )
    customer_id = await seed_customer(customer_group_id=group_id)

    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    methods = await payment_method_ids()
    body = await _cart(medicine_id, quantity="10")
    body["customer_id"] = customer_id
    body["items"][0]["discount_percent"] = "15.0000"
    body["payments"] = [{"payment_method_id": methods["cash"], "amount": "125.00"}]

    before = await _count_sales()
    response = await _checkout(client, headers, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "sale.discount_exceeds_cap"
    assert await _count_sales() == before


# --- the payments ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_card_payment_needs_a_reference(owner_client) -> None:
    """A card authorisation code is required, not optional."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    methods = await payment_method_ids()
    body = await _cart(medicine_id, quantity="10")
    body["payments"] = [{"payment_method_id": methods["card"], "amount": "125.00"}]

    response = await _checkout(client, headers, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "payment.reference_required"


@pytest.mark.asyncio
async def test_a_store_credit_tender_needs_a_customer(owner_client) -> None:
    """There is no account to owe the balance to (DEC-4)."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    methods = await payment_method_ids()
    body = await _cart(medicine_id, quantity="10")
    body["payments"] = [
        {"payment_method_id": methods["store_credit"], "amount": "125.00"}
    ]

    response = await _checkout(client, headers, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "sale.credit_requires_customer"


@pytest.mark.asyncio
async def test_store_credit_beyond_the_balance_is_refused(owner_client) -> None:
    """The credit tender is bounded by the outstanding balance (DEC-4)."""
    client, headers = owner_client
    customer_id = await seed_customer()

    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    methods = await payment_method_ids()
    body = await _cart(medicine_id, quantity="10")
    body["customer_id"] = customer_id
    body["payments"] = [
        {"payment_method_id": methods["store_credit"], "amount": "125.00"}
    ]

    response = await _checkout(client, headers, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "sale.credit_exceeds_balance"


@pytest.mark.asyncio
async def test_a_cash_sale_needs_an_open_register_session(owner_client) -> None:
    """DEC-15: a cash sale is posted against a drawer session."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    methods = await payment_method_ids()
    body = await _cart(medicine_id, quantity="10")
    body["payments"] = [{"payment_method_id": methods["cash"], "amount": "125.00"}]

    before = await _count_sales()
    response = await _checkout(client, headers, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "sale.register_session_required"
    assert await _count_sales() == before


@pytest.mark.asyncio
async def test_a_cash_sale_posts_a_cash_movement(owner_client) -> None:
    """The cash movement is written inside the checkout transaction."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    methods = await payment_method_ids()
    body = await _cart(medicine_id, quantity="10")
    body["cash_register_session_id"] = await open_register_session(
        staff_member_id=str(await _owner_id())
    )
    body["payments"] = [{"payment_method_id": methods["cash"], "amount": "125.00"}]

    response = await _checkout(client, headers, body)
    assert response.status_code == 201, response.text

    from app.models.cash_movements import CashMovement

    async with AsyncSessionLocal() as session:
        # Scoped to **this** sale's drawer: the API writes commit for
        # real, so other tests' movements are in the table too.
        movement = (
            (
                await session.execute(
                    select(CashMovement).where(
                        CashMovement.cash_register_session_id
                        == uuid.UUID(body["cash_register_session_id"]),
                        CashMovement.movement_type == "sale",
                    )
                )
            )
            .scalars()
            .first()
        )

        assert movement is not None
        assert movement.movement_type == "sale"
        assert movement.direction == "in"
        assert movement.amount == 125
        assert movement.description.startswith("Sale - ")


# --- the rollback ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_failure_in_the_last_step_leaves_zero_rows(owner_client) -> None:
    """The checkout is one transaction: on failure, nothing remains."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    methods = await payment_method_ids()

    # A card payment with no reference fails in the payment step — after
    # the cart has been priced and the sale number allocated.
    body = await _cart(medicine_id, quantity="10")
    body["payments"] = [{"payment_method_id": methods["card"], "amount": "125.00"}]

    sales_before = await _count_sales()
    async with AsyncSessionLocal() as session:
        items_before = (
            await session.execute(select(func.count(SaleItem.id)))
        ).scalar_one()
        movements_before = (
            await session.execute(select(func.count(StockMovement.id)))
        ).scalar_one()
        payments_before = (
            await session.execute(select(func.count(SalePayment.id)))
        ).scalar_one()
        audits_before = (
            await session.execute(select(func.count(AuditLog.id)))
        ).scalar_one()

    response = await _checkout(client, headers, body)

    assert response.status_code == 422, response.text

    # Every count is unchanged: the transaction rolled back and **zero
    # rows** remain from this attempt.
    async with AsyncSessionLocal() as session:
        assert (
            await session.execute(select(func.count(Sale.id)))
        ).scalar_one() == sales_before
        assert (
            await session.execute(select(func.count(SaleItem.id)))
        ).scalar_one() == items_before
        assert (
            await session.execute(select(func.count(StockMovement.id)))
        ).scalar_one() == movements_before
        assert (
            await session.execute(select(func.count(SalePayment.id)))
        ).scalar_one() == payments_before
        assert (
            await session.execute(select(func.count(AuditLog.id)))
        ).scalar_one() == audits_before

    # The stock was not touched either.
    level = await stock_level_for(batch_id)
    assert level.quantity_available == 100
