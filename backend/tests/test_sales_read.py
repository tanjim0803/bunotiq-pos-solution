"""The sales ledger — reading the sales back.

Three routes live here:

- `GET /sales` — the ledger, newest first, with the filter set the
  sales page needs.
- `GET /sales/{id}` — one sale, with its lines and its tenders. This is
  what the **receipt** renders from (spec §5.9).
- `GET /payment-methods` — the tenders the till accepts.

Two rules are under test beyond the plumbing:

- The receipt renders from the **server's** figures. A sale read back
  carries the same totals the checkout wrote, and the same batch number
  and expiry the customer was actually given.
- "Mixed" and "Online" are **not** payment methods. "Mixed" is a
  derived display value for a sale that took more than one tender; it
  has no row and is never seeded (DEC-10).
"""

import uuid

import pytest
from tests.pos_fixtures import (
    open_register_session,
    payment_method_ids,
    seed_batch,
    seed_customer,
    seed_medicine,
    seed_stock,
    unit_ids,
)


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


# --- the payment methods ------------------------------------------------------


@pytest.mark.asyncio
async def test_the_tenders_are_listed_in_display_order(owner_client) -> None:
    """Every active tender the till accepts is listed."""
    client, headers = owner_client
    response = await client.get("/api/v1/payment-methods", headers=headers)

    assert response.status_code == 200, response.text
    methods = response.json()

    codes = [method["code"] for method in methods]
    assert "cash" in codes
    assert "card" in codes

    # The display order is the sort order, then the name.
    orders = [method["sort_order"] for method in methods]
    assert orders == sorted(orders)


@pytest.mark.asyncio
async def test_mixed_and_online_are_not_payment_methods(owner_client) -> None:
    """DEC-10: "Mixed" is a derived display value, not a tender.

    It has no row and it is never seeded. A till that offered it as a
    tender could not be paid with it.
    """
    client, headers = owner_client
    response = await client.get("/api/v1/payment-methods", headers=headers)

    assert response.status_code == 200, response.text
    codes = [method["code"] for method in response.json()]

    assert "mixed" not in codes
    assert "online" not in codes


@pytest.mark.asyncio
async def test_the_tenders_carry_their_flags(owner_client) -> None:
    """The till needs to know which tender is cash, and which needs a reference."""
    client, headers = owner_client
    response = await client.get("/api/v1/payment-methods", headers=headers)

    assert response.status_code == 200, response.text
    methods = {method["code"]: method for method in response.json()}

    assert methods["cash"]["is_cash"] is True
    assert methods["card"]["is_cash"] is False
    assert methods["card"]["requires_reference"] is True


# --- one sale -----------------------------------------------------------------


@pytest.mark.asyncio
async def test_one_sale_is_read_back_with_its_lines(owner_client, owner) -> None:
    """The receipt renders from this, and it carries the server's figures."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    body = await _cash_body(medicine_id, owner_id=str(owner["staff_member_id"]))
    posted = await _post_sale(client, headers, body)

    response = await client.get(f"/api/v1/sales/{posted['id']}", headers=headers)

    assert response.status_code == 200, response.text
    sale = response.json()

    assert sale["id"] == posted["id"]
    assert sale["sale_number"] == posted["sale_number"]
    assert sale["status"] == "posted"
    assert sale["payment_status"] == "paid"
    assert sale["grand_total"] == "125.00"

    assert len(sale["items"]) == 1
    item = sale["items"][0]
    assert item["batch_id"] == batch_id
    assert item["quantity"] == "10.000"
    assert item["unit_price"] == "12.50"
    assert item["line_total"] == "125.00"

    assert len(sale["payments"]) == 1
    assert sale["payments"][0]["payment_method"]["code"] == "cash"
    assert sale["payments"][0]["amount"] == "125.00"


@pytest.mark.asyncio
async def test_an_unknown_sale_is_a_404(owner_client) -> None:
    """A sale that does not exist is not an empty sale."""
    client, headers = owner_client
    response = await client.get(f"/api/v1/sales/{uuid.uuid4()}", headers=headers)

    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "sale.not_found"


@pytest.mark.asyncio
async def test_a_sale_carries_its_customer(owner_client, owner) -> None:
    """The receipt names the customer the sale was posted for."""
    client, headers = owner_client
    customer_id = await seed_customer(name="Walk-In Customer")
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    body = await _cash_body(medicine_id, owner_id=str(owner["staff_member_id"]))
    body["customer_id"] = customer_id
    posted = await _post_sale(client, headers, body)

    response = await client.get(f"/api/v1/sales/{posted['id']}", headers=headers)

    assert response.status_code == 200, response.text
    customer = response.json()["customer"]

    assert customer is not None
    assert customer["id"] == customer_id
    assert customer["name"] == "Walk-In Customer"


@pytest.mark.asyncio
async def test_a_split_line_is_read_back_as_two_lines(owner_client, owner) -> None:
    """A line that spans two batches names both on the receipt.

    The customer is receiving two batches, so the receipt must say so —
    one line per batch, each with its own expiry.
    """
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    early = await seed_batch(medicine_id, expiry_in_days=30)
    late = await seed_batch(medicine_id, expiry_in_days=300)
    await seed_stock(early, on_hand="5")
    await seed_stock(late, on_hand="20")

    body = await _cash_body(
        medicine_id,
        quantity="10.000",
        amount="125.00",
        owner_id=str(owner["staff_member_id"]),
    )
    posted = await _post_sale(client, headers, body)

    response = await client.get(f"/api/v1/sales/{posted['id']}", headers=headers)

    assert response.status_code == 200, response.text
    items = response.json()["items"]

    assert len(items) == 2
    assert items[0]["batch_id"] == early
    assert items[0]["quantity"] == "5.000"
    assert items[1]["batch_id"] == late
    assert items[1]["quantity"] == "5.000"

    # The two lines add up to the sale's total.
    assert sum(float(item["line_total"]) for item in items) == 125.0


# --- the ledger ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_ledger_lists_the_sales_newest_first(owner_client, owner) -> None:
    """The ledger is a ledger — the newest sale is at the top."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    first = await _post_sale(
        client,
        headers,
        await _cash_body(medicine_id, owner_id=str(owner["staff_member_id"])),
    )
    second = await _post_sale(
        client,
        headers,
        await _cash_body(medicine_id, owner_id=str(owner["staff_member_id"])),
    )

    response = await client.get("/api/v1/sales", headers=headers)

    assert response.status_code == 200, response.text
    sales = response.json()

    ids = [sale["id"] for sale in sales]
    assert second["id"] in ids
    assert first["id"] in ids
    assert ids.index(second["id"]) < ids.index(first["id"])


@pytest.mark.asyncio
async def test_the_ledger_carries_the_server_s_figures(owner_client, owner) -> None:
    """The ledger row is priced by the server, like everything else."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    posted = await _post_sale(
        client,
        headers,
        await _cash_body(medicine_id, owner_id=str(owner["staff_member_id"])),
    )

    response = await client.get("/api/v1/sales", headers=headers)

    assert response.status_code == 200, response.text
    row = next(sale for sale in response.json() if sale["id"] == posted["id"])

    assert row["grand_total"] == "125.00"
    assert row["subtotal"] == "125.00"
    assert row["tax_total"] == "0.00"
    assert row["paid_amount"] == "125.00"
    assert row["balance_due"] == "0.00"
    assert row["currency_code"] == "BDT"
    assert row["source"] == "online"


@pytest.mark.asyncio
async def test_the_ledger_filters_by_customer(owner_client, owner) -> None:
    """The filter set the sales page needs actually filters."""
    client, headers = owner_client
    customer_id = await seed_customer()
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    with_customer = await _cash_body(
        medicine_id, owner_id=str(owner["staff_member_id"])
    )
    with_customer["customer_id"] = customer_id
    posted = await _post_sale(client, headers, with_customer)

    without_customer = await _post_sale(
        client,
        headers,
        await _cash_body(medicine_id, owner_id=str(owner["staff_member_id"])),
    )

    response = await client.get(
        f"/api/v1/sales?customer_id={customer_id}", headers=headers
    )

    assert response.status_code == 200, response.text
    ids = [sale["id"] for sale in response.json()]

    assert posted["id"] in ids
    assert without_customer["id"] not in ids


@pytest.mark.asyncio
async def test_the_ledger_filters_by_payment_status(owner_client, owner) -> None:
    """A paid sale is not an unpaid one."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    posted = await _post_sale(
        client,
        headers,
        await _cash_body(medicine_id, owner_id=str(owner["staff_member_id"])),
    )

    paid = await client.get("/api/v1/sales?payment_status=paid", headers=headers)
    unpaid = await client.get("/api/v1/sales?payment_status=unpaid", headers=headers)

    assert paid.status_code == 200, paid.text
    assert unpaid.status_code == 200, unpaid.text

    assert posted["id"] in [sale["id"] for sale in paid.json()]
    assert posted["id"] not in [sale["id"] for sale in unpaid.json()]


@pytest.mark.asyncio
async def test_the_ledger_filters_by_status(owner_client, owner) -> None:
    """The status filter is the one the sales page opens with."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    posted = await _post_sale(
        client,
        headers,
        await _cash_body(medicine_id, owner_id=str(owner["staff_member_id"])),
    )

    posted_rows = await client.get("/api/v1/sales?status=posted", headers=headers)
    void_rows = await client.get("/api/v1/sales?status=void", headers=headers)

    assert posted_rows.status_code == 200, posted_rows.text
    assert void_rows.status_code == 200, void_rows.text

    assert posted["id"] in [sale["id"] for sale in posted_rows.json()]
    assert posted["id"] not in [sale["id"] for sale in void_rows.json()]


@pytest.mark.asyncio
async def test_the_ledger_searches_by_sale_number(owner_client, owner) -> None:
    """The cashier searches by the number on the receipt."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    posted = await _post_sale(
        client,
        headers,
        await _cash_body(medicine_id, owner_id=str(owner["staff_member_id"])),
    )

    response = await client.get(
        f"/api/v1/sales?search={posted['sale_number']}", headers=headers
    )

    assert response.status_code == 200, response.text
    ids = [sale["id"] for sale in response.json()]
    assert posted["id"] in ids


@pytest.mark.asyncio
async def test_the_ledger_filters_by_source(owner_client, owner) -> None:
    """An online sale and an offline sale are told apart."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    posted = await _post_sale(
        client,
        headers,
        await _cash_body(medicine_id, owner_id=str(owner["staff_member_id"])),
    )

    online = await client.get("/api/v1/sales?source=online", headers=headers)

    assert online.status_code == 200, online.text
    assert posted["id"] in [sale["id"] for sale in online.json()]


@pytest.mark.asyncio
async def test_the_ledger_sorts_by_grand_total(owner_client, owner) -> None:
    """The sales page can sort by the amount."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    await _post_sale(
        client,
        headers,
        await _cash_body(
            medicine_id,
            quantity="2.000",
            amount="25.00",
            owner_id=str(owner["staff_member_id"]),
        ),
    )
    await _post_sale(
        client,
        headers,
        await _cash_body(
            medicine_id,
            quantity="10.000",
            amount="125.00",
            owner_id=str(owner["staff_member_id"]),
        ),
    )

    response = await client.get("/api/v1/sales?sort=grand_total", headers=headers)

    assert response.status_code == 200, response.text
    totals = [float(sale["grand_total"]) for sale in response.json()]
    assert totals == sorted(totals, reverse=True)


@pytest.mark.asyncio
async def test_the_ledger_pages(owner_client, owner) -> None:
    """The ledger is paginated, and the page size is honoured."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    for _ in range(3):
        await _post_sale(
            client,
            headers,
            await _cash_body(medicine_id, owner_id=str(owner["staff_member_id"])),
        )

    response = await client.get("/api/v1/sales?page=1&page_size=2", headers=headers)

    assert response.status_code == 200, response.text
    assert len(response.json()) == 2


@pytest.mark.asyncio
async def test_a_caller_without_the_permission_may_not_read_the_ledger(
    client,
) -> None:
    """The ledger is not public."""
    response = await client.get("/api/v1/sales")

    assert response.status_code == 401, response.text
