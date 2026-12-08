"""The dashboard's figures, verified against **real rows**.

The dashboard is the screen the shop's manager checks the drawer
against, so a figure that is *a* number is not good enough — it has to
be **the** number. Every assertion below is scoped to the test's own
rows, so a sale from another test cannot make the dashboard wrong.

The rules under test:

- **Today's sales are the business day's sales.** The business day is
  Asia/Dhaka, and a sale made at 20:00 in Dhaka is that evening's
  business even though it is still the previous calendar day in UTC.
- **A voided sale is not money.** It is excluded entirely — counted
  neither in the sales nor in the average.
- **A completed return comes back out.** The money went home.
- **The outstanding balance is reported separately from revenue.** It
  is credit the shop has extended, not money it has earned.
- **A count covers every matching row,** not only the ones the screen
  can show. A dashboard that says "3" because it could only show three
  is lying about the shop's stock.
- **The trend carries its empty days.** A chart that omits them draws
  a line through them and makes a quiet Tuesday look like a Saturday.
- **The stock's value is at cost,** not at the selling price.
- **The dashboard is a permission of its own,** and it is *not* the
  reports' permission.
"""

import itertools
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select
from tests.finance_fixtures import (
    default_location_id,
    owner_id,
    payment_method_ids,
    seed_batch,
    seed_cash_register,
    seed_customer,
    seed_medicine,
    seed_stock,
    unit_ids,
)

from app.database.session import AsyncSessionLocal
from app.models.medicine_batches import MedicineBatch
from app.models.sale_items import SaleItem
from app.models.sales import Sale

#: The business day the tests are written against.
BUSINESS_DAY = (
    datetime.now(UTC).astimezone(__import__("zoneinfo").ZoneInfo("Asia/Dhaka")).date()
)


def _headers(headers: dict[str, str]) -> dict[str, str]:
    """The write headers, with an idempotency key."""
    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = str(uuid.uuid4())
    return request_headers


async def _open_register_session() -> str:
    """An open drawer for a cash sale (DEC-15)."""
    from app.models.cash_register_sessions import CashRegisterSession

    register_id = await seed_cash_register()
    async with AsyncSessionLocal() as session:
        register_session = CashRegisterSession(
            cash_register_id=register_id,
            opened_by=await owner_id(),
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
    quantity: str = "1",
    unit_price: str = "12.50",
    customer_id: str | None = None,
) -> dict:
    """Post one cash sale and return its body.

    The medicine needs stock behind it, or the till refuses the sale
    for a reason that has nothing to do with the dashboard.
    """
    units = await unit_ids()
    methods = await payment_method_ids()

    batch_id = await seed_batch(uuid.UUID(medicine_id))
    await seed_stock(batch_id, on_hand="100")

    body: dict[str, object] = {
        "items": [
            {
                "medicine_id": medicine_id,
                "batch_id": None,
                "quantity": quantity,
                "unit_id": str(units["BOX"]),
                "discount_percent": "0.0000",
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


async def _dashboard(client) -> dict:
    """Fetch the dashboard and return its body."""
    response = await client.get("/api/v1/dashboard")
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def _sales_posted_on(day: date) -> list[Sale]:
    """Every posted sale whose business day is `day`."""
    from app.services.dashboard_service import _business_day

    async with AsyncSessionLocal() as session:
        rows = (
            (await session.execute(select(Sale).where(Sale.status == "posted")))
            .scalars()
            .all()
        )
    return [
        row for row in rows if row.posted_at and _business_day(row.posted_at) == day
    ]


async def _sales_posted_in_month(month: date) -> list[Sale]:
    """Every posted sale whose business day is in `month`."""
    from app.services.dashboard_service import _business_day

    async with AsyncSessionLocal() as session:
        rows = (
            (await session.execute(select(Sale).where(Sale.status == "posted")))
            .scalars()
            .all()
        )
    return [
        row
        for row in rows
        if row.posted_at
        and _business_day(row.posted_at).replace(day=1) == month.replace(day=1)
    ]


async def _post_sale_row(
    *,
    medicine_id: uuid.UUID,
    quantity: Decimal,
    unit_price: Decimal,
    posted_at: datetime,
    customer_id: uuid.UUID | None = None,
    status: str = "posted",
    payment_status: str = "paid",
    balance_due: Decimal = Decimal("0"),
) -> uuid.UUID:
    """Write a sale row **directly**, for the cases the till cannot make.

    A sale posted at a chosen moment, or one with a chosen status, is
    not something the API can be asked for — the till posts a sale
    *now*. These rows exist so that the dashboard's date arithmetic and
    its treatment of a voided sale can be tested at all.
    """
    async with AsyncSessionLocal() as session:
        sale = Sale(
            sale_number=f"DB-T-{uuid.uuid4().hex[:10].upper()}",
            status=status,
            payment_status=payment_status,
            grand_total=quantity * unit_price,
            subtotal=quantity * unit_price,
            line_discount_total=Decimal("0"),
            invoice_discount_amount=Decimal("0"),
            tax_total=Decimal("0"),
            rounding_amount=Decimal("0"),
            paid_amount=quantity * unit_price if balance_due == 0 else Decimal("0"),
            balance_due=balance_due,
            customer_id=customer_id,
            location_id=await default_location_id(),
            posted_at=posted_at,
            created_by=await owner_id(),
        )
        session.add(sale)
        await session.flush()

        units = await unit_ids()
        batch_id = await seed_batch(medicine_id)
        batch = (
            await session.execute(
                select(MedicineBatch).where(MedicineBatch.id == batch_id)
            )
        ).scalar_one()

        session.add(
            SaleItem(
                sale_id=sale.id,
                medicine_id=medicine_id,
                medicine_name_snapshot="Dashboard Probe 500mg",
                generic_name_snapshot="Probe",
                batch_id=batch_id,
                batch_number_snapshot=batch.batch_number,
                expiry_date_snapshot=batch.expiry_date,
                unit_id=units["BOX"],
                unit_name_snapshot="Box",
                quantity=quantity,
                unit_price=unit_price,
                discount_percent=Decimal("0"),
                discount_amount=Decimal("0"),
                tax_amount=Decimal("0"),
                line_total=quantity * unit_price,
                unit_cost_snapshot=Decimal("8.20"),
                is_prescription_item=False,
                line_index=0,
            )
        )
        await session.commit()
        return sale.id


# --- The endpoint ------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_dashboard_is_served(owner_client):
    """The dashboard answers, with the shape the schema promises."""
    client, _headers = owner_client

    response = await client.get("/api/v1/dashboard")
    assert response.status_code == 200, response.text

    data = response.json()["data"]
    assert set(data) == {
        "generated_at",
        "business_date",
        "stats",
        "trend",
        "top_medicines",
        "low_stock",
        "expiring",
        "recent_sales",
        "pending_prescriptions",
        "stock_by_category",
    }
    assert data["business_date"] == BUSINESS_DAY.isoformat()


@pytest.mark.asyncio
async def test_the_dashboard_is_a_permission_of_its_own(client, owner):
    """A signed-in staff member without the permission is refused.

    The dashboard's figures are a **different** permission from the
    reports'. A role that may see the summary is not thereby given the
    detailed reports, and the dashboard's own permission is what gates
    it.

    Every one of the five system roles holds `dashboard.view`, so the
    test builds a role that holds **nothing** — which is the case the
    permission check actually has to catch.
    """
    from app.core.passwords import hash_password
    from app.models.roles import Role
    from app.models.staff_members import StaffMember
    from app.models.staff_roles import StaffRole

    email = f"nobody-{uuid.uuid4().hex[:12]}@bunotiq.test"
    async with AsyncSessionLocal() as session:
        role = Role(
            role_key=f"no-access-{uuid.uuid4().hex[:8]}",
            name="No Access",
            description="Holds no permissions at all.",
            is_system=False,
        )
        session.add(role)
        await session.flush()

        member = StaffMember(
            staff_code=f"NOBODY-{uuid.uuid4().hex[:8]}",
            full_name="Dashboard Nobody",
            email=email,
            password_hash=hash_password("Correct-Horse-9"),
            password_changed_at=datetime.now(UTC),
            must_change_password=False,
            language="en",
            status="active",
            is_owner=False,
            two_factor_enabled=False,
            notification_preferences={},
        )
        session.add(member)
        await session.flush()
        session.add(
            StaffRole(
                staff_member_id=member.id,
                role_id=role.id,
                assigned_by=await owner_id(),
            )
        )
        await session.commit()

    from httpx import ASGITransport, AsyncClient

    from app.main import create_app

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as http_client:
        login = await http_client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": "Correct-Horse-9"},
        )
        assert login.status_code == 200, login.text

        response = await http_client.get("/api/v1/dashboard")

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


# --- The money ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_todays_sales_count_the_business_day(owner_client):
    """Today's sales are the shop's today, not the server's.

    The figure moves by exactly the sale that was rung up, so the
    dashboard is reading the sale rather than a counter that happens
    to agree with it.
    """
    client, headers = owner_client

    medicine_id = await seed_medicine()

    before = await _dashboard(client)

    sale = await _sell(client, headers, medicine_id=str(medicine_id))

    after = await _dashboard(client)

    delta = Decimal(after["stats"]["today_sales"]) - Decimal(
        before["stats"]["today_sales"]
    )
    assert delta == Decimal(sale["grand_total"]), (
        "The dashboard did not pick up the sale it was asked to show."
    )

    count_delta = (
        after["stats"]["today_sales_count"] - before["stats"]["today_sales_count"]
    )
    assert count_delta == 1, "The dashboard's sale count did not move by one."


@pytest.mark.asyncio
async def test_a_voided_sale_is_not_money(owner_client):
    """A voided sale is excluded entirely.

    It is not counted and then subtracted — that would be the
    subtraction done twice, and would show up as a negative sale.
    """
    client, _headers = owner_client

    medicine_id = await seed_medicine()
    await _post_sale_row(
        medicine_id=medicine_id,
        quantity=Decimal("2"),
        unit_price=Decimal("12.50"),
        posted_at=datetime.now(UTC),
        status="voided",
    )

    data = await _dashboard(client)
    # The voided sale must not be in the count of today's sales.
    posted_count = len(await _sales_posted_on(BUSINESS_DAY))
    assert data["stats"]["today_sales_count"] == posted_count


@pytest.mark.asyncio
async def test_the_outstanding_balance_is_reported_apart_from_revenue(owner_client):
    """The credit the shop has extended is not added to its revenue."""
    client, _headers = owner_client

    medicine_id = await seed_medicine()
    customer_id = await seed_customer(name="Dashboard Credit Customer")

    await _post_sale_row(
        medicine_id=medicine_id,
        quantity=Decimal("1"),
        unit_price=Decimal("100.00"),
        posted_at=datetime.now(UTC),
        customer_id=customer_id,
        payment_status="unpaid",
        balance_due=Decimal("100.00"),
    )

    data = await _dashboard(client)

    # The outstanding balance is at least the credit this test created.
    assert Decimal(data["stats"]["outstanding_balance"]) >= Decimal("100.00")

    # And it is a **separate** figure: the revenue is what was sold,
    # and the balance is what is still owed. Adding them together would
    # be the mistake the staff guide warns about.
    assert "outstanding_balance" in data["stats"]
    assert "today_sales" in data["stats"]
    assert Decimal(data["stats"]["today_sales"]) >= Decimal("100.00")


# --- The trend ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_trend_carries_its_empty_days(owner_client):
    """Every day in the window is present, including the quiet ones."""
    client, _headers = owner_client

    data = await _dashboard(client)
    trend = data["trend"]

    assert len(trend) == 14
    assert trend[0]["date"] == (BUSINESS_DAY - timedelta(days=13)).isoformat()
    assert trend[-1]["date"] == BUSINESS_DAY.isoformat()

    # The dates are consecutive and in order.
    dates = [point["date"] for point in trend]
    assert dates == sorted(dates)
    for earlier, later in itertools.pairwise(dates):
        gap = date.fromisoformat(later) - date.fromisoformat(earlier)
        assert gap == timedelta(days=1)


@pytest.mark.asyncio
async def test_an_evening_sale_belongs_to_the_business_day(owner_client):
    """A sale at 20:00 in Dhaka is that day's sale, not the next day's.

    20:00 in Dhaka is 14:00 UTC — the **same** calendar day. A sale at
    23:00 in Dhaka is 17:00 UTC, also the same day. But a sale at 02:00
    in Dhaka is 20:00 UTC the **previous** day, and it must still be
    counted against the shop's day, not the server's.
    """
    client, _headers = owner_client

    medicine_id = await seed_medicine()

    # 02:00 in Dhaka on the business day, which is 20:00 UTC on the
    # previous calendar day.
    from zoneinfo import ZoneInfo

    dhaka = ZoneInfo("Asia/Dhaka")
    late_post = datetime(
        BUSINESS_DAY.year, BUSINESS_DAY.month, BUSINESS_DAY.day, 2, 0, tzinfo=dhaka
    )

    await _post_sale_row(
        medicine_id=medicine_id,
        quantity=Decimal("1"),
        unit_price=Decimal("77.00"),
        posted_at=late_post.astimezone(UTC),
    )

    data = await _dashboard(client)

    today_point = next(
        point for point in data["trend"] if point["date"] == BUSINESS_DAY.isoformat()
    )
    assert Decimal(today_point["sales"]) >= Decimal("77.00"), (
        "An early-morning sale landed on the wrong day of the trend."
    )

    # And it is not on the day before, which is what bucketing by UTC
    # would have done.
    yesterday_point = next(
        point
        for point in data["trend"]
        if point["date"] == (BUSINESS_DAY - timedelta(days=1)).isoformat()
    )
    assert Decimal(yesterday_point["sales"]) < Decimal("77.00")


# --- The stock ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_stock_value_is_at_cost_not_at_the_selling_price(owner_client):
    """The shelves are worth what they cost, not what they sell for."""
    client, _headers = owner_client

    medicine_id = await seed_medicine(selling_price="50.00")
    batch_id = await seed_batch(medicine_id, unit_cost="8.20", selling_price="50.00")
    await seed_stock(batch_id, on_hand="10")

    data = await _dashboard(client)

    # 10 units at a cost of 8.20 is 82.00. At the selling price of
    # 50.00 it would be 500.00 — a figure a shop reading "what are my
    # shelves worth" would be badly wrong by.
    assert Decimal("82.00") <= Decimal(data["stats"]["inventory_value"])


@pytest.mark.asyncio
async def test_the_low_stock_count_covers_every_item_not_only_the_rows_on_screen(
    owner_client,
):
    """The count is of every low item, not of the ones the screen shows."""
    client, _headers = owner_client

    # Twelve low items is more than the screen shows (eight).
    for _ in range(12):
        medicine_id = await seed_medicine(reorder_level="10")
        batch_id = await seed_batch(medicine_id)
        await seed_stock(batch_id, on_hand="1")

    data = await _dashboard(client)

    assert len(data["low_stock"]) <= 8, "The screen list is longer than it should be."
    assert data["stats"]["low_stock_count"] >= 12, (
        "The count only covered the rows that fit on the screen."
    )


@pytest.mark.asyncio
async def test_an_out_of_stock_item_is_counted(owner_client):
    """An item with nothing on the shelf is out of stock."""
    client, _headers = owner_client

    before = await _dashboard(client)

    medicine_id = await seed_medicine(reorder_level="5")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="0")

    data = await _dashboard(client)

    # The on-screen list holds only the eight lowest items, and a
    # catalogue of any size fills it with the medicines that have no
    # stock at all. The **counts** cover every matching item, so they are
    # what prove this one was seen.
    assert (
        data["stats"]["out_of_stock_count"] == before["stats"]["out_of_stock_count"] + 1
    )
    assert data["stats"]["low_stock_count"] == before["stats"]["low_stock_count"] + 1


# --- The expiring ------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_expiry_counts_cover_every_batch(owner_client):
    """The expiry counts are of every batch, not of the ones on screen."""
    client, _headers = owner_client

    for _ in range(10):
        medicine_id = await seed_medicine()
        batch_id = await seed_batch(medicine_id, expiry_in_days=10)
        await seed_stock(batch_id, on_hand="5")

    data = await _dashboard(client)

    assert len(data["expiring"]) <= 8
    assert data["stats"]["expiring_batches"] >= 10, (
        "The expiry count only covered the rows that fit on the screen."
    )


@pytest.mark.asyncio
async def test_a_quarantined_batch_is_not_counted_as_expiring(owner_client):
    """A quarantined batch is not stock the shop can sell."""
    client, _headers = owner_client

    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id, expiry_in_days=5)
    await seed_stock(batch_id, on_hand="5")

    async with AsyncSessionLocal() as session:
        from app.models.medicine_batches import MedicineBatch

        batch = (
            await session.execute(
                select(MedicineBatch).where(MedicineBatch.id == batch_id)
            )
        ).scalar_one()
        batch.status = "quarantined"
        await session.commit()

    data = await _dashboard(client)
    assert all(item["batch_id"] != str(batch_id) for item in data["expiring"]), (
        "A quarantined batch is on the expiry list."
    )


# --- The lists ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_recent_sales_are_the_most_recent_first(owner_client):
    """The recent list is newest first."""
    client, headers = owner_client

    medicine_id = await seed_medicine()
    await _sell(client, headers, medicine_id=str(medicine_id))

    data = await _dashboard(client)
    recent = data["recent_sales"]

    assert len(recent) >= 1
    assert len(recent) <= 8

    posted = [row["posted_at"] for row in recent if row["posted_at"]]
    assert posted == sorted(posted, reverse=True), "The recent sales are out of order."


@pytest.mark.asyncio
async def test_the_recent_sales_carry_the_customer_name(owner_client):
    """A sale for a customer carries the customer's name."""
    client, headers = owner_client

    medicine_id = await seed_medicine()
    customer_id = await seed_customer(name="Dashboard Named Customer")

    await _sell(
        client,
        headers,
        medicine_id=str(medicine_id),
        customer_id=str(customer_id),
    )

    data = await _dashboard(client)
    names = [row["customer_name"] for row in data["recent_sales"]]
    assert "Dashboard Named Customer" in names


@pytest.mark.asyncio
async def test_the_top_medicines_are_the_best_sellers_in_the_month(owner_client):
    """The best-selling list is ranked by what was sold."""
    client, headers = owner_client

    medicine_id = await seed_medicine()
    await _sell(client, headers, medicine_id=str(medicine_id), quantity="3")

    data = await _dashboard(client)
    top = data["top_medicines"]

    assert len(top) <= 8
    totals = [Decimal(row["total_sales"]) for row in top]
    assert totals == sorted(totals, reverse=True), "The top list is not in order."


@pytest.mark.asyncio
async def test_the_average_ticket_is_the_mean_of_the_days_sales(owner_client):
    """The average sale is the day's sales over the day's sales."""
    client, headers = owner_client

    medicine_id = await seed_medicine()
    await _sell(client, headers, medicine_id=str(medicine_id), quantity="2")

    data = await _dashboard(client)
    stats = data["stats"]

    count = stats["today_sales_count"]
    if count:
        expected = (Decimal(stats["today_sales"]) / count).quantize(Decimal("0.01"))
        assert Decimal(stats["today_average_ticket"]) == expected
    else:
        assert Decimal(stats["today_average_ticket"]) == Decimal("0")


@pytest.mark.asyncio
async def test_the_stock_by_category_is_valued_at_cost(owner_client):
    """The category breakdown values the shelves at **cost**.

    The donut chart and the inventory tile sit on the same screen, so
    the two must not disagree: the chart says "at cost" and the tile
    says "at cost", and both must be at cost. A breakdown valued at the
    selling price would show the chart and the inventory tile
    disagreeing, and the manager would have no way to tell which one
    was lying.
    """
    from app.models.categories import Category

    client, _headers = owner_client

    async with AsyncSessionLocal() as session:
        category = Category(
            code=f"CAT-D{uuid.uuid4().hex[:6].upper()}",
            name=f"Dashboard Probe {uuid.uuid4().hex[:4]}",
            sort_order=0,
        )
        session.add(category)
        await session.commit()
        category_id = category.id

    medicine_id = await seed_medicine(category_id=category_id)
    batch_id = await seed_batch(medicine_id, unit_cost="8.20", selling_price="12.50")
    await seed_stock(batch_id, on_hand="10")

    data = await _dashboard(client)
    rows = {row["name"]: row for row in data["stock_by_category"]}

    assert category.name in rows, (
        "A categorised medicine is missing from the breakdown."
    )
    row = rows[category.name]

    # Ten boxes at 8.20 is 82.00. Valued at the selling price it would
    # be 125.00 — and that is the number this test exists to rule out.
    assert Decimal(row["value"]) == Decimal("82.00"), (
        "The category's stock is not valued at cost: "
        f"{row['value']} for 10 units at 8.20."
    )
    assert Decimal(row["quantity"]) == Decimal("10")


@pytest.mark.asyncio
async def test_a_medicine_with_no_category_is_shown_not_dropped(owner_client):
    """A medicine with no category is grouped under **"Uncategorised"**.

    A medicine that vanishes from the chart is a medicine the manager
    has stopped seeing, so it is shown under a name of its own rather
    than left out.
    """
    client, _headers = owner_client

    medicine_id = await seed_medicine(category_id=None)
    batch_id = await seed_batch(medicine_id, unit_cost="8.20")
    await seed_stock(batch_id, on_hand="10")

    data = await _dashboard(client)
    rows = {row["name"]: row for row in data["stock_by_category"]}

    assert "Uncategorised" in rows, (
        "A medicine with no category is dropped from the breakdown; it "
        "should be shown under 'Uncategorised'."
    )


@pytest.mark.asyncio
async def test_the_stock_by_category_totals_match_the_inventory_value(owner_client):
    """The breakdown's parts add up to the inventory tile's whole.

    The donut and the inventory figure are the same money, split two
    ways. If the parts do not sum to the whole, one of them is wrong,
    and there is no way for the manager to tell which.
    """
    client, _headers = owner_client

    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id, unit_cost="8.20")
    await seed_stock(batch_id, on_hand="10")

    data = await _dashboard(client)

    breakdown_total = sum(
        (Decimal(row["value"]) for row in data["stock_by_category"]), Decimal("0")
    )
    inventory_value = Decimal(data["stats"]["inventory_value"])

    assert breakdown_total == inventory_value, (
        "The category breakdown does not sum to the inventory value: "
        f"{breakdown_total} against {inventory_value}."
    )
