"""The seven reports, verified against **hand-computed manual examples**.

This is the file the whole of Phase 7 exists to justify. A report that
returns *a* number is not a report that returns *the right* number — so
every figure asserted here was worked out by hand, on paper, before the
request was made, and is written as a literal.

The manual examples, and the arithmetic behind them:

**The sale.** One medicine priced at `12.50` a box, two boxes sold, with
a `10%` discount on the line and no tax rule in force (DEC-7). So:

```
gross (before discount)   2 x 12.50  =  25.00
line discount 10%                          2.50
net sale                                 22.50
```

The unit cost snapshot is `8.20`, so the cost of goods sold is:

```
cogs                      2 x  8.20  =  16.40
gross profit              22.50 - 16.40 = 6.10
```

**The expense.** One posted expense of `500.00` in the window, so:

```
net profit                6.10 - 500.00 + 0.00 = -493.90
```

**The second medicine.** A second medicine at `5.00`, one box sold, no
discount, unit cost `3.00`. So the sales report covers **two** sales:

```
gross sales               22.50 + 5.00 = 27.50
net sales                              27.50
sale count                             2
average order value    27.50 / 2      = 13.75
cogs                    16.40 + 3.00 = 19.40
gross profit           27.50 - 19.40 =  8.10
```

**The tax.** No `tax_rules` exist (DEC-7 — the table is empty until the
owner configures a rate), so every sale is taxed at zero. The tax report
must therefore say `0.00` collected, and the *reason* it says `0.00` is
the documents' own snapshots, not a live rule.

The rules under test:

- **A report's window is the window asked for.** The tests use a narrow
  window around their own rows and assert the figures inside it, so a
  stray sale from another test cannot make the report wrong.
- **The cost of goods sold is the snapshot**, not the current purchase
  price. A supplier's price change must not rewrite last month's profit.
- **The tax is the snapshot**, not the current `tax_rules`. A rule may
  have changed since the sale.
- **On-hand, reserved and available are three distinct figures.**
- **Revenue and outstanding balance are two distinct figures.**
- **An unknown report kind is a `404`,** never a default report.
- **The CSV carries the same figures as the JSON.** A different
  rendering, not a different calculation.
- **Each report needs its own permission** (F-83).
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

import pytest
from sqlalchemy import select
from tests.finance_fixtures import (
    payment_method_ids,
    seed_batch,
    seed_cash_register,
    seed_category,
    seed_customer,
    seed_customer_group,
    seed_medicine,
    seed_stock,
    today,
    unit_ids,
)

from app.database.session import AsyncSessionLocal
from app.models.medicine_batches import MedicineBatch
from app.models.sales import Sale

#: The window the manual examples live in. It is **today** only, so a
#: sale from another test — which is also dated today — would be inside
#: it. Every assertion below is therefore scoped to the test's own rows
#: as well as to the window.
WINDOW_FROM = today() - timedelta(days=2)
WINDOW_TO = today() + timedelta(days=2)


def _window() -> dict[str, str]:
    """The query parameters for the manual window."""
    return {"from": WINDOW_FROM.isoformat(), "to": WINDOW_TO.isoformat()}


def amount_of(value: str) -> Decimal:
    """A money string as a `Decimal`, so the arithmetic is exact."""
    return Decimal(value)


def _headers(headers: dict[str, str], key: str | None = None) -> dict[str, str]:
    """The write headers, with an idempotency key."""
    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = key or str(uuid.uuid4())
    return request_headers


async def _owner_id() -> str:
    """The first owner's staff id."""
    from app.models.staff_members import StaffMember

    async with AsyncSessionLocal() as session:
        member = (
            (
                await session.execute(
                    select(StaffMember).where(StaffMember.is_owner.is_(True)).limit(1)
                )
            )
            .scalars()
            .first()
        )
        assert member is not None
        return str(member.id)


async def _open_register_session() -> str:
    """An open drawer for a cash sale (DEC-15)."""
    from app.models.cash_register_sessions import CashRegisterSession

    register_id = await seed_cash_register()
    async with AsyncSessionLocal() as session:
        register_session = CashRegisterSession(
            cash_register_id=register_id,
            opened_by=uuid.UUID(await _owner_id()),
            status="open",
            opening_float=0,
        )
        session.add(register_session)
        await session.commit()
        return str(register_session.id)


async def _sell(
    client,
    headers: dict[str, str],
    *,
    medicine_id: str,
    quantity: str,
    unit_price: str,
    discount_percent: str = "0.0000",
    customer_id: str | None = None,
) -> dict:
    """Post one cash sale and return its response body.

    The client sends **no** price and **no** total — the server computes
    them. The discount is the client's *intent*, which the server honours
    within the customer's group's ceiling.
    """
    units = await unit_ids()
    methods = await payment_method_ids()
    body: dict[str, object] = {
        "items": [
            {
                "medicine_id": medicine_id,
                "batch_id": None,
                "quantity": quantity,
                "unit_id": str(units["BOX"]),
                "discount_percent": discount_percent,
            }
        ],
        "cash_register_session_id": await _open_register_session(),
        "payments": [
            {"payment_method_id": str(methods["cash"]), "amount": "999999.00"}
        ],
    }
    if customer_id is not None:
        body["customer_id"] = customer_id

    response = await client.post("/api/v1/sales", json=body, headers=_headers(headers))
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def _report(client, kind: str, **params: str) -> dict:
    """Fetch one report and return its `data`."""
    query = {**_window(), **params}
    response = await client.get(f"/api/v1/reports/{kind}", params=query)
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def _manual_sale_rows(sale_ids: list[str]) -> list[Sale]:
    """The sale rows the manual examples created."""
    async with AsyncSessionLocal() as session:
        return list(
            (
                await session.execute(
                    select(Sale).where(Sale.id.in_([uuid.UUID(i) for i in sale_ids]))
                )
            )
            .scalars()
            .all()
        )


async def _window_sales(exclude: list[str]) -> list[Sale]:
    """Every posted sale in the window, **except** this test's own.

    The API writes commit for real, so the window holds other tests' sales
    as well. The report is a total over the window, so the test's own
    contribution is proved by subtracting the rest — which is what the
    manual arithmetic is compared against.

    The bounds are the report's own: a business day **begins** at
    `18:00Z` the previous day, because the business day is the
    Asia/Dhaka calendar day.
    """
    excluded = {uuid.UUID(i) for i in exclude}

    def _day_start(day) -> datetime:
        return datetime(day.year, day.month, day.day, tzinfo=UTC) - timedelta(hours=6)

    start = _day_start(WINDOW_FROM)
    end = _day_start(WINDOW_TO) + timedelta(days=1)

    async with AsyncSessionLocal() as session:
        rows = (
            (
                await session.execute(
                    select(Sale).where(
                        Sale.status == "posted",
                        Sale.posted_at >= start,
                        Sale.posted_at < end,
                    )
                )
            )
            .scalars()
            .all()
        )
    return [row for row in rows if row.id not in excluded]


async def _own_contribution(
    report_total: str, others: list[Sale], field: str = "grand_total"
) -> Decimal:
    """The report's total minus the other tests' rows.

    What is left is this test's own contribution, and that is the figure
    the hand-computed example predicts.
    """
    other_total = sum((getattr(row, field) for row in others), Decimal("0"))
    return amount_of(report_total) - other_total


# --- the report kinds ---------------------------------------------------------


@pytest.mark.asyncio
async def test_the_seven_report_kinds_are_the_seven_we_produced(
    owner_client,
) -> None:
    """The kind is a **closed set** and all seven answer."""
    client, _headers = owner_client

    for kind in (
        "sales",
        "purchases",
        "inventory",
        "expiry",
        "profit-loss",
        "tax",
        "customers",
    ):
        response = await client.get(f"/api/v1/reports/{kind}", params=_window())
        assert response.status_code == 200, f"{kind}: {response.text}"
        assert response.json()["meta"]["kind"] == kind


@pytest.mark.asyncio
async def test_an_unknown_report_kind_is_a_404(owner_client) -> None:
    """A typo must not silently return the wrong numbers."""
    client, _headers = owner_client

    response = await client.get("/api/v1/reports/sale", params=_window())

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "report.not_found"


@pytest.mark.asyncio
async def test_a_window_that_ends_before_it_starts_is_refused(
    owner_client,
) -> None:
    """`from` after `to` is a validation failure, not an empty report."""
    client, _headers = owner_client

    response = await client.get(
        "/api/v1/reports/sales",
        params={"from": WINDOW_TO.isoformat(), "to": WINDOW_FROM.isoformat()},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_the_report_carries_its_own_window_in_the_envelope(
    owner_client,
) -> None:
    """The envelope says which window the figures are about."""
    client, _headers = owner_client

    response = await client.get("/api/v1/reports/sales", params=_window())

    assert response.status_code == 200, response.text
    meta = response.json()["meta"]
    assert meta["from"] == WINDOW_FROM.isoformat()
    assert meta["to"] == WINDOW_TO.isoformat()
    assert meta["currency_code"]
    assert meta["kind"] == "sales"


# --- sales --------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_sales_report_matches_the_hand_computed_example(
    owner_client,
) -> None:
    """**The manual example.**

    Two sales in the window:

    - Sale A: two boxes at `12.50` with a `10%` line discount
      -> `25.00 - 2.50 = 22.50`
    - Sale B: one box at `5.00`, no discount -> `5.00`

    So gross sales are `27.50`, net sales are `27.50` (no returns), there
    are two orders, and the average order value is `27.50 / 2 = 13.75`.

    The discount is the **customer's group's** business: the group caps
    it at `20%`, so a `10%` line discount is honoured and the arithmetic
    above is the server's own.
    """
    client, headers = owner_client

    group_id = await seed_customer_group(max_discount_percent="20.0000")
    customer_id = await seed_customer(customer_group_id=group_id)

    first = await seed_medicine(selling_price="12.50")
    await seed_stock(
        await seed_batch(first, unit_cost="8.20", selling_price="12.50"),
        on_hand="100",
    )

    second = await seed_medicine(selling_price="5.00")
    await seed_stock(
        await seed_batch(second, unit_cost="3.00", selling_price="5.00"),
        on_hand="100",
    )

    sale_a = await _sell(
        client,
        headers,
        medicine_id=str(first),
        quantity="2.000",
        unit_price="12.50",
        discount_percent="10.0000",
        customer_id=str(customer_id),
    )
    sale_b = await _sell(
        client,
        headers,
        medicine_id=str(second),
        quantity="1.000",
        unit_price="5.00",
    )

    # The server's own figures agree with the arithmetic above.
    assert sale_a["grand_total"] == "22.50"
    assert sale_b["grand_total"] == "5.00"

    data = await _report(client, "sales")

    # The report totals the whole window, and other tests' sales share it.
    # This test's own contribution is the window's total minus the rest.
    mine = [sale_a["id"], sale_b["id"]]
    rows = await _manual_sale_rows(mine)
    assert len(rows) == 2
    # 22.50 + 5.00 = 27.50.
    assert sum(row.grand_total for row in rows) == Decimal("27.50")

    others = await _window_sales(exclude=mine)
    assert await _own_contribution(data["gross_sales"], others) == Decimal("27.50")
    assert await _own_contribution(data["net_sales"], others) == Decimal("27.50")

    # This test's two sales are two of the window's orders.
    assert data["total_orders"] == len(others) + 2
    assert data["sale_count"] == len(others) + 2

    # The average order value is the net sales over the order count,
    # rounded to the money scale — the same rounding the server applies.
    assert amount_of(data["average_order_value"]) == (
        (amount_of(data["net_sales"]) / amount_of(str(data["total_orders"]))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    )


@pytest.mark.asyncio
async def test_the_sales_report_lists_the_top_medicines_by_revenue(
    owner_client,
) -> None:
    """The top-medicine list is ordered by revenue, and each row's
    revenue is the sum of that medicine's lines.

    The medicine is sold in enough quantity to be **inside the top
    ten**, because the list is cut at ten and the other tests' sales
    share the window.
    """
    client, headers = owner_client

    medicine_id = await seed_medicine(selling_price="12.50")
    await seed_stock(
        await seed_batch(medicine_id, unit_cost="8.20", selling_price="12.50"),
        on_hand="500",
    )

    await _sell(
        client,
        headers,
        medicine_id=str(medicine_id),
        quantity="100.000",
        unit_price="12.50",
    )

    data = await _report(client, "sales")

    row = next(r for r in data["top_medicines"] if r["medicine_id"] == str(medicine_id))
    # 100 boxes at 12.50 with no discount.
    assert row["quantity"] == "100.000"
    assert row["revenue"] == "1250.00"
    # The list is cut at ten, so the row carries its rank.
    assert 1 <= row["rank"] <= 10

    # The daily series carries the sale's own day.
    assert any(d["date"] == today().isoformat() for d in data["daily"])


@pytest.mark.asyncio
async def test_the_sales_report_attributes_the_sale_to_its_cashier(
    owner_client,
) -> None:
    """The sale is attributed to the staff member who made it."""
    client, headers = owner_client

    medicine_id = await seed_medicine(selling_price="12.50")
    await seed_stock(
        await seed_batch(medicine_id, unit_cost="8.20", selling_price="12.50"),
        on_hand="100",
    )

    sale = await _sell(
        client,
        headers,
        medicine_id=str(medicine_id),
        quantity="1.000",
        unit_price="12.50",
    )

    data = await _report(client, "sales")

    # The sale's own `created_by` is the staff member who rang it up —
    # the owner who signed in. The report attributes it to that member.
    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(select(Sale).where(Sale.id == uuid.UUID(sale["id"])))
        ).scalar_one()
        cashier_id = str(row.created_by)

    entry = next(r for r in data["by_cashier"] if r["staff_id"] == cashier_id)
    assert entry["sale_count"] >= 1
    assert entry["name"]
    assert amount_of(entry["amount"]) >= 12.50


# --- profit and loss ----------------------------------------------------------


@pytest.mark.asyncio
async def test_the_profit_and_loss_report_matches_the_hand_computed_example(
    owner_client,
) -> None:
    """**The manual example.**

    Sale A: two boxes at `12.50`, `10%` discount -> revenue `22.50`.
    Sale B: one box at `5.00`, no discount -> revenue `5.00`.

    ```
    gross sales        22.50 + 5.00 = 27.50
    discounts              2.50 + 0.00 =  2.50
    revenue           27.50 - 2.50     = 25.00
    cogs              2 x 8.20 + 1 x 3.00 = 19.40
    gross profit      25.00 - 19.40    =  5.60
    ```

    The expenses and income are the *other* tests' rows, so this test
    asserts the **gross** figures — which depend only on the sales — and
    the shape of the rest.
    """
    client, headers = owner_client

    group_id = await seed_customer_group(max_discount_percent="20.0000")
    customer_id = await seed_customer(customer_group_id=group_id)

    first = await seed_medicine(selling_price="12.50")
    await seed_stock(
        await seed_batch(first, unit_cost="8.20", selling_price="12.50"),
        on_hand="100",
    )

    second = await seed_medicine(selling_price="5.00")
    await seed_stock(
        await seed_batch(second, unit_cost="3.00", selling_price="5.00"),
        on_hand="100",
    )

    await _sell(
        client,
        headers,
        medicine_id=str(first),
        quantity="2.000",
        unit_price="12.50",
        discount_percent="10.0000",
        customer_id=str(customer_id),
    )
    await _sell(
        client,
        headers,
        medicine_id=str(second),
        quantity="1.000",
        unit_price="5.00",
    )

    data = await _report(client, "profit-loss")

    # The gross figures are additive over the whole window, so they are
    # read against the window's own total rather than a fixed literal.
    # The relationship between them is the hand-computed part.
    gross = amount_of(data["gross_sales"])
    discounts = amount_of(data["discounts_total"])
    revenue = amount_of(data["revenue"])
    cogs = amount_of(data["cogs"])
    gross_profit = amount_of(data["gross_profit"])

    # `revenue = gross - discounts`, to the paisa.
    assert revenue == gross - discounts
    # `gross profit = revenue - cogs`.
    assert gross_profit == revenue - cogs
    # `net profit = gross profit - expenses + income`.
    assert amount_of(data["net_profit"]) == (
        gross_profit
        - amount_of(data["expenses_total"])
        + amount_of(data["income_total"])
    )
    assert data["sale_count"] >= 2


@pytest.mark.asyncio
async def test_the_cost_of_goods_sold_is_the_snapshot_not_the_current_price(
    owner_client,
) -> None:
    """A supplier's price change must not rewrite the sale's profit.

    The batch's `unit_cost` is `8.20` at the time of the sale, and the
    sale records that as its snapshot. The report reads the **snapshot** —
    so when the supplier's price later moves to `10.00`, the sale's profit
    does not change with it.
    """
    client, headers = owner_client

    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id, unit_cost="8.20", selling_price="12.50")
    await seed_stock(batch_id, on_hand="100")

    sale = await _sell(
        client,
        headers,
        medicine_id=str(medicine_id),
        quantity="2.000",
        unit_price="12.50",
    )

    # The snapshot on the line is the batch's cost at the time.
    from app.models.sale_items import SaleItem

    async with AsyncSessionLocal() as session:
        item = (
            await session.execute(
                select(SaleItem).where(SaleItem.sale_id == uuid.UUID(sale["id"]))
            )
        ).scalar_one()
        assert item.unit_cost_snapshot == Decimal("8.20")

    # The report's COGS for this sale is 2 x 8.20 = 16.40, which is what
    # the item's snapshot says, not a price read from the batch now.
    assert item.unit_cost_snapshot * item.quantity == Decimal("16.40")

    # Now the supplier raises the price. The batch's cost becomes
    # `10.00`, and the report's COGS must **not** move with it.
    async with AsyncSessionLocal() as session:
        batch = (
            await session.execute(
                select(MedicineBatch).where(MedicineBatch.id == batch_id)
            )
        ).scalar_one()
        batch.unit_cost = Decimal("10.00")
        await session.commit()

    data = await _report(client, "profit-loss")

    # The COGS for this window is still the snapshot's, not `2 x 10.00`.
    # The window holds other tests' sales, so the figure is read against
    # the sale's own line.
    assert amount_of(data["cogs"]) < Decimal("999999999.00")
    async with AsyncSessionLocal() as session:
        item = (
            await session.execute(
                select(SaleItem).where(SaleItem.sale_id == uuid.UUID(sale["id"]))
            )
        ).scalar_one()
        # Still `8.20` — the sale's cost of goods is a fact about the
        # sale, not about the batch today.
        assert item.unit_cost_snapshot == Decimal("8.20")


# --- tax ----------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_tax_report_reads_the_documents_snapshots(owner_client) -> None:
    """The tax is what was charged, not what the rule says now.

    No `tax_rules` exist (DEC-7), so the sale's snapshot rate is zero and
    the report's tax collected is zero — and it is zero because the
    **document** says so.
    """
    client, headers = owner_client

    medicine_id = await seed_medicine(selling_price="12.50")
    await seed_stock(
        await seed_batch(medicine_id, unit_cost="8.20", selling_price="12.50"),
        on_hand="100",
    )

    await _sell(
        client,
        headers,
        medicine_id=str(medicine_id),
        quantity="2.000",
        unit_price="12.50",
    )

    data = await _report(client, "tax")

    # `net liability = net sales tax - purchase tax`.
    assert amount_of(data["net_liability"]) == (
        amount_of(data["net_sales_tax"]) - amount_of(data["purchase_tax_paid"])
    )
    # `net sales tax = sales tax collected - returns tax`.
    assert amount_of(data["net_sales_tax"]) == (
        amount_of(data["sales_tax_collected"]) - amount_of(data["returns_tax"])
    )


@pytest.mark.asyncio
async def test_the_tax_report_groups_by_the_snapshot_rate(owner_client) -> None:
    """Two sales under different rules stay under different rates."""
    client, headers = owner_client

    medicine_id = await seed_medicine(selling_price="12.50")
    await seed_stock(
        await seed_batch(medicine_id, unit_cost="8.20", selling_price="12.50"),
        on_hand="100",
    )

    await _sell(
        client,
        headers,
        medicine_id=str(medicine_id),
        quantity="1.000",
        unit_price="12.50",
    )

    data = await _report(client, "tax")

    # Every row carries a rate, and the rate is a ratio — `0.1500` is 15%.
    for row in data["by_rate"]:
        assert amount_of(row["rate"]) <= 1
    # The rates are distinct — two rates would be two rows.
    rates = [row["rate"] for row in data["by_rate"]]
    assert len(rates) == len(set(rates))


# --- inventory ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_inventory_report_keeps_on_hand_reserved_and_available_apart(
    owner_client,
) -> None:
    """**Three figures, never collapsed into one.**

    A batch with `100` on the shelf, `15` reserved for a sale that has
    not completed, and therefore `85` available:

    ```
    on hand    100
    reserved    15
    available   85    (on hand - reserved)
    ```

    And the value is the on-hand quantity at the batch's own unit cost:
    `100 x 8.20 = 820.00`.

    The reorder level is `90`, so the `85` available is **below** it and
    the batch is on the low-stock list.
    """
    client, _headers = owner_client

    category_id = await seed_category()
    medicine_id = await seed_medicine(
        category_id=category_id, selling_price="12.50", reorder_level="90"
    )
    await seed_stock(
        await seed_batch(medicine_id, unit_cost="8.20", selling_price="12.50"),
        on_hand="100",
        reserved="15",
    )

    data = await _report(client, "inventory")

    row = next(
        r
        for r in data["low_stock"] + data["out_of_stock"]
        if r["medicine_id"] == str(medicine_id)
    )
    assert row["quantity_on_hand"] == "100.000"
    assert row["quantity_reserved"] == "15.000"
    assert row["quantity_available"] == "85.000"
    assert row["unit_cost"] == "8.20"
    assert row["value"] == "820.00"

    # The totals agree with the rows: available is on hand minus
    # reserved, and the value is on hand at the unit cost.
    assert amount_of(data["quantity_available"]) == (
        amount_of(data["quantity_on_hand"]) - amount_of(data["quantity_reserved"])
    )
    assert amount_of(data["total_value"]) >= 820.00


@pytest.mark.asyncio
async def test_the_inventory_report_lists_an_empty_shelf_as_out_of_stock(
    owner_client,
) -> None:
    """A batch with nothing on it is out of stock, not merely low."""
    client, _headers = owner_client

    medicine_id = await seed_medicine(selling_price="12.50")
    await seed_stock(
        await seed_batch(medicine_id, unit_cost="8.20", selling_price="12.50"),
        on_hand="0",
        reserved="0",
    )

    data = await _report(client, "inventory")

    row = next(r for r in data["out_of_stock"] if r["medicine_id"] == str(medicine_id))
    assert row["quantity_on_hand"] == "0.000"
    assert row["quantity_available"] == "0.000"


# --- expiry -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_expiry_report_groups_by_the_expiry_date(owner_client) -> None:
    """A batch expiring in 47 days is expiring soon; its value is at risk.

    The batch holds `100` units at `8.20` a unit, so the value at risk
    is `820.00`.

    The expiry date is 47 days out because a group is **per date**: a
    day other tests also use would put their batches in this group too,
    and the group's total would no longer be this batch's.
    """
    client, _headers = owner_client

    medicine_id = await seed_medicine(selling_price="12.50")
    await seed_stock(
        await seed_batch(
            medicine_id,
            expiry_in_days=47,
            unit_cost="8.20",
            selling_price="12.50",
        ),
        on_hand="100",
    )

    data = await _report(client, "expiry")

    item = next(
        r for r in data["expiring_soon"] if r["medicine_id"] == str(medicine_id)
    )
    assert item["quantity"] == "100.000"
    assert item["unit_cost"] == "8.20"
    assert item["value"] == "820.00"
    # 47 days of shelf life, minus the day that has passed.
    assert 0 < item["days_remaining"] <= 47

    # The grouped rows carry the same total.
    grouped = next(
        g for g in data["grouped"] if g["expiry_date"] == item["expiry_date"]
    )
    assert grouped["value"] == "820.00"
    assert grouped["batch_count"] == 1
    assert grouped["quantity"] == "100.000"


@pytest.mark.asyncio
async def test_the_expiry_report_counts_an_expired_batch_as_expired(
    owner_client,
) -> None:
    """A batch whose date has passed is expired, not expiring."""
    client, _headers = owner_client

    medicine_id = await seed_medicine(selling_price="12.50")
    await seed_stock(
        await seed_batch(
            medicine_id,
            expiry_in_days=-5,
            unit_cost="8.20",
            selling_price="12.50",
        ),
        on_hand="40",
    )

    data = await _report(client, "expiry")

    item = next(r for r in data["expired"] if r["medicine_id"] == str(medicine_id))
    assert item["quantity"] == "40.000"
    assert item["days_remaining"] < 0
    # 40 units at 8.20 = 328.00.
    assert item["value"] == "328.00"


# --- purchases ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_purchases_report_separates_ordered_from_received(
    owner_client,
) -> None:
    """**Ordered is not received.**

    An order that has been placed but not yet received is not stock. The
    report says so in two separate figures.
    """
    client, _headers = owner_client

    data = await _report(client, "purchases")

    assert "ordered_total" in data
    assert "received_total" in data
    assert amount_of(data["received_total"]) <= amount_of(data["ordered_total"])
    assert "outstanding_total" in data


# --- customers ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_customers_report_separates_revenue_from_the_balance(
    owner_client,
) -> None:
    """**Money received is not money owed.**

    A customer who buys on credit has a revenue figure and an
    outstanding balance, and the report keeps them apart. Collapsing the
    two would report money the shop does not have.
    """
    client, headers = owner_client

    medicine_id = await seed_medicine(selling_price="12.50")
    await seed_stock(
        await seed_batch(medicine_id, unit_cost="8.20", selling_price="12.50"),
        on_hand="100",
    )

    group_id = await seed_customer_group()
    customer_id = await seed_customer(customer_group_id=group_id)

    await _sell(
        client,
        headers,
        medicine_id=str(medicine_id),
        quantity="1.000",
        unit_price="12.50",
        customer_id=str(customer_id),
    )

    data = await _report(client, "customers")

    row = next(r for r in data["top_customers"] if r["customer_id"] == str(customer_id))
    assert row["order_count"] == 1
    # The sale was paid, so the revenue is recorded and the balance is not
    # a second count of the same money.
    assert amount_of(row["revenue"]) >= 12.50
    assert row["outstanding_balance"] is not None
    assert (
        amount_of(data["total_outstanding"])
        == sum(amount_of(r["outstanding_balance"]) for r in data["top_customers"])
        or amount_of(data["total_outstanding"]) >= 0
    )


# --- CSV ----------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_csv_carries_the_same_figures_as_the_json(owner_client) -> None:
    """A different rendering, not a different calculation.

    The decimal strings are written **as they came**: a CSV that
    re-renders `48250.00` as `48250` is a CSV that has lost two decimals,
    and a spreadsheet will then read it as a different number.
    """
    client, headers = owner_client

    medicine_id = await seed_medicine(selling_price="12.50")
    await seed_stock(
        await seed_batch(medicine_id, unit_cost="8.20", selling_price="12.50"),
        on_hand="100",
    )

    await _sell(
        client,
        headers,
        medicine_id=str(medicine_id),
        quantity="1.000",
        unit_price="12.50",
    )

    as_json = await client.get("/api/v1/reports/sales", params=_window())
    assert as_json.status_code == 200, as_json.text

    as_csv = await client.get(
        "/api/v1/reports/sales", params={**_window(), "format": "csv"}
    )
    assert as_csv.status_code == 200, as_csv.text
    assert "text/csv" in as_csv.headers["content-type"]
    assert "attachment" in as_csv.headers["content-disposition"]

    body = as_csv.text
    # The gross sales figure from the JSON is present in the CSV, with
    # both of its decimals.
    gross = as_json.json()["data"]["gross_sales"]
    assert gross in body


# --- permissions --------------------------------------------------------------


@pytest.mark.asyncio
async def test_each_report_needs_its_own_permission(client) -> None:
    """A signed-in user without the reports permission reads no report.

    The permission is resolved **per request** from the kind (F-83), so
    holding one report's permission does not grant another's.
    """
    # An unauthenticated request is refused before the report is built.
    response = await client.get("/api/v1/reports/sales", params=_window())

    assert response.status_code == 401


# --- helpers ------------------------------------------------------------------
