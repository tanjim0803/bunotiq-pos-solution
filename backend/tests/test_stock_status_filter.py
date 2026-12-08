"""The `stock_status=low` filter.

The filter used to be **accepted and silently ignored** — both services
declared `STOCK_STATUS_LOW = "low"` and then branched only on `in_stock`
and `out_of_stock`, so `low` fell through and returned *every* row. A
value that is accepted and does nothing looks exactly like a filter that
works.

The rules under test:

- **"Low" has one definition** — the medicine's total available (summed
  over every batch) against **its own** `reorder_level`, or nothing
  physically on hand. The filter and the dashboard's `low_stock_count`
  must never disagree, so the test holds them to the same answer.
- **The two lists have different grains.** The medicine list is one line
  per medicine; the stock list is one line per (batch, location) — the
  shelf, not the summary — so `low` there returns the *rows* of a low
  medicine.
- **An unknown value is a `422`**, not a no-op. A filter that cannot
  silently do nothing is the real fix for the class of bug.
"""

import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app.database.session import AsyncSessionLocal
from app.models.locations import Location
from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.stock_levels import StockLevel
from app.models.units import Unit


def _today() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka)."""
    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


async def _seed_medicine(*, reorder_level: str = "10") -> str:
    """Create a medicine with its own reorder level, and return its id."""
    async with AsyncSessionLocal() as session:
        units = {
            row.code: row.id
            for row in (await session.execute(select(Unit))).scalars().all()
        }
        medicine = Medicine(
            medicine_code=f"MED-L{uuid.uuid4().hex[:6].upper()}",
            name=f"Low{uuid.uuid4().hex[:8]} 500mg",
            generic_name="Paracetamol",
            base_unit_id=units["PCS"],
            sale_unit_id=units["BOX"],
            pack_size=20,
            default_purchase_price=8.20,
            default_selling_price=12.50,
            default_mrp=15.00,
            reorder_level=reorder_level,
        )
        session.add(medicine)
        await session.commit()
        return str(medicine.id)


async def _seed_batch(medicine_id: str, *, expiry_in_days: int = 200) -> str:
    """Create a batch and return its id."""
    async with AsyncSessionLocal() as session:
        batch = MedicineBatch(
            medicine_id=uuid.UUID(medicine_id),
            batch_number=f"B-{uuid.uuid4().hex[:8].upper()}",
            manufacture_date=_today() - timedelta(days=30),
            expiry_date=_today() + timedelta(days=expiry_in_days),
            status="active",
            unit_cost=8.20,
            selling_price=12.50,
            mrp=15.00,
        )
        session.add(batch)
        await session.commit()
        return str(batch.id)


async def _seed_stock(batch_id: str, *, on_hand: str) -> str:
    """Create a stock level at the default location and return its id."""
    async with AsyncSessionLocal() as session:
        location = (
            await session.execute(select(Location).where(Location.is_default.is_(True)))
        ).scalar_one()

        level = StockLevel(
            batch_id=uuid.UUID(batch_id),
            location_id=location.id,
            quantity_on_hand=on_hand,
            quantity_reserved="0",
            quantity_available=on_hand,
        )
        session.add(level)
        await session.commit()
        return str(level.id)


async def _seed_low_medicine() -> str:
    """A medicine whose available stock is at its reorder level."""
    medicine_id = await _seed_medicine(reorder_level="10")
    batch_id = await _seed_batch(medicine_id)
    await _seed_stock(batch_id, on_hand="10")
    return medicine_id


async def _seed_healthy_medicine() -> str:
    """A medicine with plenty of stock, well above its reorder level."""
    medicine_id = await _seed_medicine(reorder_level="10")
    batch_id = await _seed_batch(medicine_id)
    await _seed_stock(batch_id, on_hand="500")
    return medicine_id


async def _seed_empty_medicine() -> str:
    """A medicine with nothing physically on hand."""
    medicine_id = await _seed_medicine(reorder_level="10")
    batch_id = await _seed_batch(medicine_id)
    await _seed_stock(batch_id, on_hand="0")
    return medicine_id


async def _seed_unstocked_medicine() -> str:
    """A medicine that has **never** been stocked.

    No batch, no stock row, no figure at all. It is the most low-stock
    item there is, and it is the one the join used to drop: an **inner**
    join to the totals found no row to join to, so the medicine vanished
    from the low list and from the dashboard's count — while the shop
    was about to be asked for it and could not supply it.
    """
    return await _seed_medicine(reorder_level="10")


async def _all_low_medicine_ids(client) -> set[str]:
    """Every medicine the `low` filter returns, across all its pages.

    The list is paginated, `page_size` is capped at 100, and the test
    database accumulates committed writes — so a single page cannot be
    held against the dashboard's global count. Walking every page is
    what makes the comparison exact whatever else is in the catalogue.
    """
    ids: set[str] = set()
    page = 1
    while True:
        response = await client.get(
            "/api/v1/medicines",
            params={"stock_status": "low", "page_size": 100, "page": page},
        )
        assert response.status_code == 200, response.text
        batch = response.json()
        ids.update(row["id"] for row in batch)
        if len(batch) < 100:
            return ids
        page += 1


# --- the medicine list --------------------------------------------------------


@pytest.mark.asyncio
async def test_the_medicine_list_low_filter_returns_only_the_low_medicines(
    owner_client,
) -> None:
    """`low` selects the medicines at or below their reorder level."""
    client, _headers = owner_client
    low = await _seed_low_medicine()
    healthy = await _seed_healthy_medicine()

    ids = await _all_low_medicine_ids(client)

    assert low in ids
    assert healthy not in ids


@pytest.mark.asyncio
async def test_the_medicine_list_low_filter_counts_across_the_batches(
    owner_client,
) -> None:
    """The comparison is on the **sum** over the batches, not one batch."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine(reorder_level="10")
    first = await _seed_batch(medicine_id)
    second = await _seed_batch(medicine_id)
    # Each batch alone is below the reorder level; together they are above.
    await _seed_stock(first, on_hand="4")
    await _seed_stock(second, on_hand="40")

    response = await client.get(
        "/api/v1/medicines", params={"stock_status": "low", "page_size": 100}
    )

    assert response.status_code == 200, response.text
    ids = {row["id"] for row in response.json()}
    assert medicine_id not in ids


@pytest.mark.asyncio
async def test_the_medicine_list_low_filter_excludes_the_healthy_medicines(
    owner_client,
) -> None:
    """A medicine above its reorder level is not low."""
    client, _headers = owner_client
    healthy = await _seed_healthy_medicine()

    response = await client.get(
        "/api/v1/medicines", params={"stock_status": "low", "page_size": 100}
    )

    assert response.status_code == 200, response.text
    assert healthy not in {row["id"] for row in response.json()}


# --- a medicine with no stock at all -------------------------------------------


@pytest.mark.asyncio
async def test_the_low_filter_includes_a_medicine_that_was_never_stocked(
    owner_client,
) -> None:
    """A medicine with no stock rows is the lowest there is, so it is low.

    The `on_hand <= 0` clause exists for exactly this case. An inner
    join to the stock totals made the clause unreachable for the one
    situation it was written for: there is no totals row to join to, so
    the medicine was dropped before the condition was ever applied.
    """
    client, _headers = owner_client
    unstocked = await _seed_unstocked_medicine()

    ids = await _all_low_medicine_ids(client)

    assert unstocked in ids


@pytest.mark.asyncio
async def test_the_dashboard_counts_a_medicine_that_was_never_stocked(
    owner_client,
) -> None:
    """The dashboard counted the same set the filter returns.

    The two read one definition, so an unstocked medicine is in the
    filter's answer and in the count. When they were read through an
    inner join they agreed with each other — and both were wrong.
    """
    client, _headers = owner_client
    unstocked = await _seed_unstocked_medicine()

    dashboard = await client.get("/api/v1/dashboard")
    assert dashboard.status_code == 200, dashboard.text
    stats = dashboard.json()["data"]["stats"]

    ids = await _all_low_medicine_ids(client)

    assert unstocked in ids
    assert len(ids) == stats["low_stock_count"]


@pytest.mark.asyncio
async def test_the_dashboard_reports_an_unstocked_medicine_as_out_of_stock(
    owner_client,
) -> None:
    """It has nothing on hand, so the out-of-stock count includes it.

    The figures read `NULL` rather than zero through the outer join, and
    `NULL` is not a quantity — `NULL <= 0` is `NULL`, so the medicine
    would be judged by no clause at all and would fall out of both the
    count and the filter. That the count moves at all is the proof the
    coalescing works; the on-screen panel holds only the eight lowest
    items, so it is the count and the filter that are asserted here.
    """
    client, _headers = owner_client

    before = await client.get("/api/v1/dashboard")
    assert before.status_code == 200, before.text
    before_stats = before.json()["data"]["stats"]

    unstocked = await _seed_unstocked_medicine()

    response = await client.get("/api/v1/dashboard")
    assert response.status_code == 200, response.text
    stats = response.json()["data"]["stats"]

    assert stats["low_stock_count"] == before_stats["low_stock_count"] + 1
    assert stats["out_of_stock_count"] == before_stats["out_of_stock_count"] + 1
    assert unstocked in await _all_low_medicine_ids(client)


# --- the stock list -----------------------------------------------------------


@pytest.mark.asyncio
async def test_the_stock_list_low_filter_returns_the_rows_of_a_low_medicine(
    owner_client,
) -> None:
    """The stock list is per (batch, location), so `low` gives the rows."""
    client, _headers = owner_client
    low = await _seed_low_medicine()
    healthy = await _seed_healthy_medicine()

    response = await client.get(
        "/api/v1/stock", params={"stock_status": "low", "page_size": 100}
    )

    assert response.status_code == 200, response.text
    ids = {row["medicine"]["id"] for row in response.json()}
    assert low in ids
    assert healthy not in ids


@pytest.mark.asyncio
async def test_the_stock_list_low_filter_omits_the_empty_rows(owner_client) -> None:
    """A row of nothing is an out-of-stock row, and `out_of_stock` has it."""
    client, _headers = owner_client
    empty = await _seed_empty_medicine()

    response = await client.get(
        "/api/v1/stock", params={"stock_status": "low", "page_size": 100}
    )

    assert response.status_code == 200, response.text
    assert empty not in {row["medicine"]["id"] for row in response.json()}


@pytest.mark.asyncio
async def test_the_low_filter_composes_with_the_other_filters(owner_client) -> None:
    """`low` narrows the other filters; it does not replace them."""
    client, _headers = owner_client
    low = await _seed_low_medicine()
    other = await _seed_low_medicine()

    # Both are low. Asking for one medicine must return only that one.
    response = await client.get(
        "/api/v1/stock",
        params={"stock_status": "low", "medicine_id": low, "page_size": 100},
    )

    assert response.status_code == 200, response.text
    ids = {row["medicine"]["id"] for row in response.json()}
    assert ids == {low}
    assert other not in ids


# --- the two filters and the dashboard must agree ------------------------------


@pytest.mark.asyncio
async def test_the_low_filter_agrees_with_the_dashboards_low_stock_count(
    owner_client,
) -> None:
    """The filter and the dashboard read one definition, so they agree.

    The dashboard computes `low_stock_count` over the whole catalogue;
    the filter returns the same set of medicines. If they ever drift, one
    of the two is lying to the pharmacist about what needs reordering.
    """
    client, _headers = owner_client
    await _seed_low_medicine()
    await _seed_healthy_medicine()

    dashboard = await client.get("/api/v1/dashboard")
    assert dashboard.status_code == 200, dashboard.text
    low_stock_count = dashboard.json()["data"]["stats"]["low_stock_count"]

    assert len(await _all_low_medicine_ids(client)) == low_stock_count


# --- an unknown value is refused ----------------------------------------------


@pytest.mark.asyncio
async def test_an_unknown_stock_status_is_a_422_on_the_medicine_list(
    owner_client,
) -> None:
    """An unrecognised value is refused at the edge, not silently ignored."""
    client, _headers = owner_client

    response = await client.get(
        "/api/v1/medicines", params={"stock_status": "nearly_out"}
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_an_unknown_stock_status_is_a_422_on_the_stock_list(
    owner_client,
) -> None:
    """The same on the stock list."""
    client, _headers = owner_client

    response = await client.get("/api/v1/stock", params={"stock_status": "nearly_out"})

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_the_known_stock_statuses_are_accepted(owner_client) -> None:
    """The three named statuses are the ones that work."""
    client, _headers = owner_client

    for status in ("in_stock", "low", "out_of_stock"):
        response = await client.get(
            "/api/v1/stock", params={"stock_status": status, "page_size": 100}
        )
        assert response.status_code == 200, response.text
