"""Batches, stock levels, the movement ledger and the expiry report.

The rules under test:

- the batch picker is **FEFO** — expiry ascending, so the batch that
  expires soonest comes first (api-contracts §3.5),
- expiry is **computed** from the expiry date, never stored: `is_expired`
  is derived and `is_sellable` follows from it,
- on-hand, reserved and available are **three distinct figures**, and the
  available figure is on-hand minus reserved (api-contracts §4.1) — the
  reserved column the POS ignores today (F-32),
- the ledger is **append-only** and each row carries the balance before
  and after, so the history reconstructs on its own,
- the expiry report returns only the batches still marked `active`.

The stock list is **paginated**, so a test that looks for one seeded row
asks for a page big enough to hold it. The suite shares one database, and
by the time these tests run the checkout tests have seeded many more
batches, so the default page of 25 no longer reaches the row under test.
"""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.database.session import AsyncSessionLocal
from app.models.locations import Location
from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.stock_levels import StockLevel
from app.models.stock_movements import StockMovement
from app.models.units import Unit


def _today() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka)."""
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


async def _seed_medicine() -> str:
    """Create a medicine and return its id."""
    async with AsyncSessionLocal() as session:
        units = {
            row.code: row.id
            for row in (await session.execute(select(Unit))).scalars().all()
        }
        medicine = Medicine(
            medicine_code=f"MED-T{uuid.uuid4().hex[:6].upper()}",
            name=f"Stock{uuid.uuid4().hex[:8]} 500mg",
            generic_name="Paracetamol",
            base_unit_id=units["PCS"],
            sale_unit_id=units["BOX"],
            pack_size=20,
            default_purchase_price=8.20,
            default_selling_price=12.50,
            default_mrp=15.00,
            reorder_level=10,
        )
        session.add(medicine)
        await session.commit()
        return str(medicine.id)


async def _seed_batch(
    medicine_id: str,
    *,
    expiry_in_days: int,
    batch_number: str | None = None,
    status: str = "active",
) -> str:
    """Create a batch and return its id."""
    async with AsyncSessionLocal() as session:
        batch = MedicineBatch(
            medicine_id=uuid.UUID(medicine_id),
            batch_number=batch_number or f"B-{uuid.uuid4().hex[:8].upper()}",
            manufacture_date=_today() - timedelta(days=30),
            expiry_date=_today() + timedelta(days=expiry_in_days),
            status=status,
            unit_cost=8.20,
            selling_price=12.50,
            mrp=15.00,
        )
        session.add(batch)
        await session.commit()
        return str(batch.id)


async def _seed_stock(
    batch_id: str,
    *,
    on_hand: str,
    reserved: str = "0",
) -> str:
    """Create a stock level at the default location and return its id."""
    async with AsyncSessionLocal() as session:
        location = (
            await session.execute(select(Location).where(Location.is_default.is_(True)))
        ).scalar_one()

        level = StockLevel(
            batch_id=uuid.UUID(batch_id),
            location_id=location.id,
            quantity_on_hand=on_hand,
            quantity_reserved=reserved,
            quantity_available=(float(on_hand) - float(reserved)),
        )
        session.add(level)
        await session.commit()
        return str(level.id)


async def _seed_movement(
    batch_id: str,
    *,
    delta: str,
    before: str,
    after: str,
    movement_type: str = "purchase_receipt",
    occurred_at: datetime | None = None,
) -> str:
    """Create a ledger row and return its id."""
    async with AsyncSessionLocal() as session:
        location = (
            await session.execute(select(Location).where(Location.is_default.is_(True)))
        ).scalar_one()

        movement = StockMovement(
            movement_type=movement_type,
            batch_id=uuid.UUID(batch_id),
            location_id=location.id,
            quantity_delta=delta,
            quantity_before=before,
            quantity_after=after,
            unit_cost_snapshot=8.20,
            reference_type="goods_receipt",
            reference_number=f"GRN-{uuid.uuid4().hex[:6].upper()}",
            occurred_at=occurred_at or datetime.now(UTC),
        )
        session.add(movement)
        await session.commit()
        return str(movement.id)


# --- batches ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_batches_are_in_expiry_order(owner_client) -> None:
    """FEFO — the batch that expires soonest comes first."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()

    late = await _seed_batch(medicine_id, expiry_in_days=300)
    soon = await _seed_batch(medicine_id, expiry_in_days=30)
    middle = await _seed_batch(medicine_id, expiry_in_days=120)

    response = await client.get(f"/api/v1/medicines/{medicine_id}/batches")

    assert response.status_code == 200, response.text
    ids = [row["id"] for row in response.json()]
    assert ids == [soon, middle, late]


@pytest.mark.asyncio
async def test_an_expired_batch_is_flagged_and_never_sellable(owner_client) -> None:
    """Expiry is computed from the date, and an expired batch is not sellable."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()

    expired = await _seed_batch(medicine_id, expiry_in_days=-1)
    fresh = await _seed_batch(medicine_id, expiry_in_days=180)

    response = await client.get(f"/api/v1/medicines/{medicine_id}/batches")
    assert response.status_code == 200, response.text

    by_id = {row["id"]: row for row in response.json()}

    assert by_id[expired]["is_expired"] is True
    assert by_id[expired]["is_sellable"] is False
    assert by_id[fresh]["is_expired"] is False
    assert by_id[fresh]["is_sellable"] is True


@pytest.mark.asyncio
async def test_a_recalled_batch_is_not_sellable(owner_client) -> None:
    """`status` carries the manual states; only `active` is sellable."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()

    recalled = await _seed_batch(medicine_id, expiry_in_days=200, status="recalled")

    response = await client.get(f"/api/v1/medicines/{medicine_id}/batches")
    by_id = {row["id"]: row for row in response.json()}

    assert by_id[recalled]["status"] == "recalled"
    assert by_id[recalled]["is_expired"] is False
    assert by_id[recalled]["is_sellable"] is False


@pytest.mark.asyncio
async def test_a_batch_carries_its_money_and_quantity(owner_client) -> None:
    """Money is two places; quantities are three."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()
    batch_id = await _seed_batch(medicine_id, expiry_in_days=100)
    await _seed_stock(batch_id, on_hand="120")

    response = await client.get(f"/api/v1/medicines/{medicine_id}/batches")
    by_id = {row["id"]: row for row in response.json()}

    assert by_id[batch_id]["unit_cost"] == "8.20"
    assert by_id[batch_id]["selling_price"] == "12.50"
    assert by_id[batch_id]["mrp"] == "15.00"
    assert by_id[batch_id]["quantity_available"] == "120.000"


@pytest.mark.asyncio
async def test_reading_the_batches_without_the_permission_is_denied() -> None:
    """The batch list needs `inventory.manage_batches`."""
    from tests.test_catalogue_reference_data import _client_with_permissions

    client, _headers = await _client_with_permissions(["inventory.view_medicines"])

    response = await client.get(f"/api/v1/medicines/{uuid.uuid4()}/batches")

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


# --- stock levels -------------------------------------------------------------


@pytest.mark.asyncio
async def test_on_hand_reserved_and_available_are_three_figures(owner_client) -> None:
    """The available figure is on-hand minus reserved (F-32)."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()
    batch_id = await _seed_batch(medicine_id, expiry_in_days=100)
    await _seed_stock(batch_id, on_hand="120", reserved="10")

    response = await client.get("/api/v1/stock", params={"page_size": 100})

    assert response.status_code == 200, response.text
    rows = [row for row in response.json() if row["batch"]["id"] == batch_id]
    assert len(rows) == 1

    row = rows[0]
    assert row["quantity_on_hand"] == "120.000"
    assert row["quantity_reserved"] == "10.000"
    assert row["quantity_available"] == "110.000"


@pytest.mark.asyncio
async def test_the_stock_row_carries_its_batch_medicine_and_location(
    owner_client,
) -> None:
    """One row is a (batch, location) pair, with its context."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()
    batch_id = await _seed_batch(medicine_id, expiry_in_days=100)
    await _seed_stock(batch_id, on_hand="50")

    response = await client.get("/api/v1/stock", params={"page_size": 100})
    rows = [row for row in response.json() if row["batch"]["id"] == batch_id]
    row = rows[0]

    assert row["medicine"]["id"] == medicine_id
    assert row["location"]["code"] == "MAIN"
    assert row["batch"]["is_expired"] is False
    assert row["batch"]["selling_price"] == "12.50"
    assert row["batch"]["unit_cost"] == "8.20"


@pytest.mark.asyncio
async def test_the_stock_list_filters_by_medicine(owner_client) -> None:
    """The list narrows to one medicine."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()
    batch_id = await _seed_batch(medicine_id, expiry_in_days=100)
    await _seed_stock(batch_id, on_hand="50")

    response = await client.get(
        "/api/v1/stock", params={"medicine_id": medicine_id, "page_size": 100}
    )

    assert response.status_code == 200, response.text
    assert all(row["medicine"]["id"] == medicine_id for row in response.json())


@pytest.mark.asyncio
async def test_the_stock_list_filters_by_stock_status(owner_client) -> None:
    """`in_stock` and `out_of_stock` are distinct filters."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()
    stocked = await _seed_batch(medicine_id, expiry_in_days=100)
    empty = await _seed_batch(medicine_id, expiry_in_days=110)
    await _seed_stock(stocked, on_hand="50")
    await _seed_stock(empty, on_hand="0")

    in_stock = await client.get(
        "/api/v1/stock", params={"stock_status": "in_stock", "page_size": 100}
    )
    assert stocked in {row["batch"]["id"] for row in in_stock.json()}
    assert empty not in {row["batch"]["id"] for row in in_stock.json()}

    out_of_stock = await client.get(
        "/api/v1/stock", params={"stock_status": "out_of_stock", "page_size": 100}
    )
    assert empty in {row["batch"]["id"] for row in out_of_stock.json()}
    assert stocked not in {row["batch"]["id"] for row in out_of_stock.json()}


@pytest.mark.asyncio
async def test_the_stock_locations_are_listed(owner_client) -> None:
    """The default location is seeded."""
    client, _headers = owner_client

    response = await client.get("/api/v1/stock/locations")

    assert response.status_code == 200, response.text
    rows = response.json()
    assert any(row["code"] == "MAIN" and row["is_default"] for row in rows)


@pytest.mark.asyncio
async def test_reading_the_stock_without_the_permission_is_denied() -> None:
    """The stock reads need `stock.view`."""
    from tests.test_catalogue_reference_data import _client_with_permissions

    client, _headers = await _client_with_permissions(["inventory.view_medicines"])

    response = await client.get("/api/v1/stock", params={"page_size": 100})

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


# --- the movement ledger ------------------------------------------------------


@pytest.mark.asyncio
async def test_the_ledger_carries_the_balance_before_and_after(owner_client) -> None:
    """Each row reconstructs the history on its own."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()
    batch_id = await _seed_batch(medicine_id, expiry_in_days=100)

    await _seed_movement(batch_id, delta="120", before="0", after="120")
    await _seed_movement(
        batch_id,
        delta="-10",
        before="120",
        after="110",
        movement_type="sale",
    )

    response = await client.get(f"/api/v1/stock/{batch_id}/movements")

    assert response.status_code == 200, response.text
    rows = response.json()
    assert len(rows) == 2

    newest = rows[0]
    assert newest["movement_type"] == "sale"
    assert newest["quantity_delta"] == "-10.000"
    assert newest["quantity_before"] == "120.000"
    assert newest["quantity_after"] == "110.000"
    assert newest["unit_cost_snapshot"] == "8.20"
    assert newest["reference_type"] == "goods_receipt"


@pytest.mark.asyncio
async def test_the_ledger_is_newest_first(owner_client) -> None:
    """The ledger reads newest first."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()
    batch_id = await _seed_batch(medicine_id, expiry_in_days=100)

    await _seed_movement(
        batch_id,
        delta="120",
        before="0",
        after="120",
        occurred_at=datetime.now(UTC) - timedelta(days=2),
    )
    await _seed_movement(
        batch_id,
        delta="-10",
        before="120",
        after="110",
        movement_type="sale",
        occurred_at=datetime.now(UTC) - timedelta(days=1),
    )

    response = await client.get(f"/api/v1/stock/{batch_id}/movements")

    rows = response.json()
    assert rows[0]["movement_type"] == "sale"
    assert rows[1]["movement_type"] == "purchase_receipt"


@pytest.mark.asyncio
async def test_an_unknown_batch_has_no_ledger(owner_client) -> None:
    """An unknown batch is `404 batch.not_found`."""
    client, _headers = owner_client

    response = await client.get(f"/api/v1/stock/{uuid.uuid4()}/movements")

    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "batch.not_found"


# --- the expiry report --------------------------------------------------------


@pytest.mark.asyncio
async def test_the_expiry_report_lists_the_batches_about_to_expire(
    owner_client,
) -> None:
    """The report covers the batches inside the horizon."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()

    soon = await _seed_batch(medicine_id, expiry_in_days=30)
    later = await _seed_batch(medicine_id, expiry_in_days=300)
    await _seed_stock(soon, on_hand="40")

    response = await client.get("/api/v1/stock/expiring", params={"within_days": 90})

    assert response.status_code == 200, response.text
    rows = response.json()
    ids = {row["id"] for row in rows}
    assert soon in ids
    assert later not in ids

    row = next(row for row in rows if row["id"] == soon)
    assert row["days_remaining"] == 30
    assert row["quantity_on_hand"] == "40.000"
    assert row["quantity_available"] == "40.000"


@pytest.mark.asyncio
async def test_the_expiry_report_skips_a_recalled_batch(owner_client) -> None:
    """Only the batches still marked `active` are returned."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()

    recalled = await _seed_batch(medicine_id, expiry_in_days=20, status="recalled")

    response = await client.get("/api/v1/stock/expiring", params={"within_days": 90})

    assert recalled not in {row["id"] for row in response.json()}


@pytest.mark.asyncio
async def test_the_expiry_report_skips_an_already_expired_batch(owner_client) -> None:
    """An expired batch has already been written off."""
    client, _headers = owner_client
    medicine_id = await _seed_medicine()

    expired = await _seed_batch(medicine_id, expiry_in_days=-5)

    response = await client.get("/api/v1/stock/expiring", params={"within_days": 90})

    assert expired not in {row["id"] for row in response.json()}
