"""The three stock writes end to end — adjustments, transfers and counts.

These are the three documents the API specifies and the frontend had no
endpoint to call. What is under test here is not "does the route return
200" but the set of promises each document makes:

- **The ledger's arithmetic holds.** Every movement carries the balance
  before and the balance after, and the arithmetic
  `after = before + delta` holds for every type — addition, restock,
  subtraction, expiry, damage, transfer out, transfer in and count.
- **The stock never goes negative.** A subtraction that would take the
  shelf below zero is refused, and the refusal names the figures.
- **A transfer conserves the total.** The source loses exactly what the
  destination gains.
- **A count snapshots the system's belief.** The variance is measured
  against what the shelf held *at the moment of posting*, and it does not
  change afterwards.
- **The ledger is append-only.** The database refuses an `UPDATE` of a
  line, and refuses a rewrite of a posted document's figures.
- **A retry does not post twice.** The same `Idempotency-Key` returns the
  original document.
- **A failure leaves nothing behind.** A write that fails part-way
  through leaves zero rows, not a header with no lines.

**Test isolation.** Writes through the `client` fixture commit for real,
so every test uses its own medicine, batch and stock level, and its own
`Idempotency-Key`. Reads of the ledger go through a **separate
connection** so that a test proves the rows were committed rather than
merely flushed.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from tests.pos_fixtures import (
    default_location_id,
    seed_batch,
    seed_medicine,
    seed_stock,
    unit_ids,
)

from app.config import db_settings
from app.database.session import AsyncSessionLocal
from app.models.locations import Location

#: The reason codes the contract fixes.
REASON_DAMAGED_IN_TRANSIT = "damaged_in_transit"
REASON_EXPIRED_IN_STORAGE = "expired_in_storage"
REASON_COUNT_CORRECTION = "count_correction"
REASON_RETURNED_TO_SUPPLIER = "returned_to_supplier"
REASON_FOUND_IN_STOCK = "found_in_stock"
REASON_OTHER = "other"


# --- helpers -------------------------------------------------------------


def _key(prefix: str) -> str:
    """A unique idempotency key."""
    return f"{prefix}-{uuid.uuid4().hex}"


async def _second_location_id() -> str:
    """A second location, so a transfer has somewhere to go.

    The seeded database has one default location. A transfer needs two, and
    the second one is created here with a unique code so two tests never
    collide on the unique index.
    """
    async with AsyncSessionLocal() as session:
        location = Location(
            code=f"WH-{uuid.uuid4().hex[:6].upper()}",
            name=f"Warehouse {uuid.uuid4().hex[:6]}",
            type="warehouse",
            is_default=False,
            is_active=True,
        )
        session.add(location)
        await session.commit()
        return str(location.id)


async def _level_quantity(batch_id: str, location_id: str) -> Decimal:
    """What a shelf holds, read from a separate connection."""
    engine = create_async_engine(db_settings.DATABASE_URL)
    try:
        async with engine.connect() as connection:
            row = await connection.execute(
                text(
                    "SELECT quantity_on_hand FROM stock_levels "
                    "WHERE batch_id = :batch_id AND location_id = :location_id"
                ),
                {"batch_id": batch_id, "location_id": location_id},
            )
            value = row.scalar_one_or_none()
            return Decimal(str(value)) if value is not None else Decimal("0.000")
    finally:
        await engine.dispose()


async def _movements_for(reference_id: str) -> list[dict[str, object]]:
    """The ledger rows a document wrote, read from a separate connection.

    Reading from a **separate connection** is what makes this a test of
    what was committed. A read inside the request's own transaction would
    see rows that were later rolled back.
    """
    engine = create_async_engine(db_settings.DATABASE_URL)
    try:
        async with engine.connect() as connection:
            rows = await connection.execute(
                text(
                    "SELECT movement_type, quantity_delta, quantity_before, "
                    "quantity_after, reference_type, unit_cost_snapshot "
                    "FROM stock_movements WHERE reference_id = :reference_id "
                    "ORDER BY occurred_at, id"
                ),
                {"reference_id": reference_id},
            )
            return [dict(row._mapping) for row in rows]
    finally:
        await engine.dispose()


async def _count_rows(table: str, column: str, value: str) -> int:
    """How many rows a table holds with a given value in a given column."""
    engine = create_async_engine(db_settings.DATABASE_URL)
    try:
        async with engine.connect() as connection:
            rows = await connection.execute(
                text(f"SELECT count(*) FROM {table} WHERE {column} = :value"),  # noqa: S608 — the table and column names are literals above
                {"value": value},
            )
            return int(rows.scalar_one())
    finally:
        await engine.dispose()


async def _seed_shelf(on_hand: str = "100") -> tuple[str, str, str, str]:
    """A medicine, a batch and a stock level at the default location."""
    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id, unit_cost="8.20")
    await seed_stock(batch_id, on_hand=on_hand)
    location_id = await default_location_id()
    return medicine_id, batch_id, location_id, batch_id


# --- adjustments ---------------------------------------------------------


class TestTheStockAdjustment:
    """`POST /stock-adjustments` — the shelf does not hold what we think."""

    async def test_an_addition_increases_the_shelf(self, owner_client):
        """An `addition` moves the quantity up and says so in the ledger."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_FOUND_IN_STOCK,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "5",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-add")},
        )

        assert response.status_code == 201, response.text
        body = response.json()["data"]

        assert body["adjustment_type"] == "addition"
        assert body["status"] == "posted"
        assert body["total_quantity"] == "5.000"
        assert body["items"][0]["quantity_before"] == "100.000"
        assert body["items"][0]["quantity_after"] == "105.000"

        assert await _level_quantity(batch_id, location_id) == Decimal("105.000")

    async def test_a_restock_increases_the_shelf(self, owner_client):
        """A `restock` moves the quantity up, like an `addition`."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="40")

        response = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "restock",
                "reason_code": REASON_FOUND_IN_STOCK,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "12",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-restock")},
        )

        assert response.status_code == 201, response.text
        body = response.json()["data"]
        assert body["items"][0]["quantity_before"] == "40.000"
        assert body["items"][0]["quantity_after"] == "52.000"

    @pytest.mark.parametrize(
        ("adjustment_type", "reason_code"),
        [
            ("subtraction", REASON_DAMAGED_IN_TRANSIT),
            ("expiry", REASON_EXPIRED_IN_STORAGE),
            ("damage", REASON_DAMAGED_IN_TRANSIT),
        ],
    )
    async def test_a_decreasing_type_takes_the_stock_off_the_shelf(
        self, owner_client, adjustment_type, reason_code
    ):
        """`subtraction`, `expiry` and `damage` all move the quantity down."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": adjustment_type,
                "reason_code": reason_code,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "7",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-dec")},
        )

        assert response.status_code == 201, response.text
        body = response.json()["data"]
        assert body["items"][0]["quantity_before"] == "100.000"
        assert body["items"][0]["quantity_after"] == "93.000"
        assert body["items"][0]["quantity"] == "-7.000"

        assert await _level_quantity(batch_id, location_id) == Decimal("93.000")

    async def test_the_ledger_carries_the_balance_before_and_after(self, owner_client):
        """Every movement says what the shelf held before and after.

        The ledger's own arithmetic (`after = before + delta`) is what
        makes the history reconstructable without joining back to the
        projection.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "subtraction",
                "reason_code": REASON_DAMAGED_IN_TRANSIT,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "4",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-ledger")},
        )

        assert response.status_code == 201, response.text
        adjustment_id = response.json()["data"]["id"]

        movements = await _movements_for(adjustment_id)
        assert len(movements) == 1

        movement = movements[0]
        assert movement["movement_type"] == "adjustment_subtraction"
        assert movement["reference_type"] == "stock_adjustment"
        assert Decimal(str(movement["quantity_delta"])) == Decimal("-4.000")
        assert Decimal(str(movement["quantity_before"])) == Decimal("100.000")
        assert Decimal(str(movement["quantity_after"])) == Decimal("96.000")
        assert Decimal(str(movement["quantity_before"])) + Decimal(
            str(movement["quantity_delta"])
        ) == Decimal(str(movement["quantity_after"]))

    async def test_each_type_writes_its_own_movement_type(self, owner_client):
        """The five adjustment types are distinguishable in the ledger."""
        http_client, headers = owner_client

        expected = {
            "addition": "adjustment_addition",
            "restock": "adjustment_restock",
            "subtraction": "adjustment_subtraction",
            "expiry": "adjustment_expiry",
            "damage": "adjustment_damage",
        }

        for adjustment_type, movement_type in expected.items():
            medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

            response = await http_client.post(
                "/api/v1/stock-adjustments",
                json={
                    "location_id": location_id,
                    "adjustment_type": adjustment_type,
                    "reason_code": REASON_OTHER,
                    "items": [
                        {
                            "medicine_id": medicine_id,
                            "batch_id": batch_id,
                            "quantity": "2",
                        }
                    ],
                },
                headers={**headers, "Idempotency-Key": _key("adj-type")},
            )

            assert response.status_code == 201, response.text
            adjustment_id = response.json()["data"]["id"]

            movements = await _movements_for(adjustment_id)
            assert len(movements) == 1
            assert movements[0]["movement_type"] == movement_type

    async def test_a_negative_stock_is_refused(self, owner_client):
        """A subtraction that would take the shelf below zero is refused.

        The refusal says what happened — the before, the delta and the
        location — because an operator who is told only "no" cannot act.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="10")

        response = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "subtraction",
                "reason_code": REASON_DAMAGED_IN_TRANSIT,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "25",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-negative")},
        )

        assert response.status_code == 422, response.text
        error = response.json()["error"]
        assert error["code"] == "stock.negative_blocked"
        assert error["params"]["batch_id"] == batch_id
        assert error["params"]["quantity_before"] == "10.000"
        assert error["params"]["quantity_delta"] == "-25.000"

        # The shelf is untouched.
        assert await _level_quantity(batch_id, location_id) == Decimal("10.000")

    async def test_a_negative_adjustment_leaves_no_rows_behind(self, owner_client):
        """A refused adjustment writes no header, no lines and no movements.

        The transaction boundary is the router's, and the refusal happens
        before the commit, so nothing survives it.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="10")
        key = _key("adj-rollback")

        response = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "subtraction",
                "reason_code": REASON_DAMAGED_IN_TRANSIT,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "25",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": key},
        )

        assert response.status_code == 422

        assert await _count_rows("stock_adjustments", "idempotency_key", key) == 0
        assert await _count_rows("stock_adjustment_items", "batch_id", batch_id) == 0

    async def test_an_unknown_adjustment_type_is_refused(self, owner_client):
        """A type the vocabulary does not carry cannot be written."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "teleportation",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-bad-type")},
        )

        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == "validation.failed"

    async def test_an_unknown_reason_code_is_refused(self, owner_client):
        """A reason the vocabulary does not carry cannot be written.

        An adjustment without a controlled reason is a silent change to a
        stock figure, so the reason is mandatory and checked.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": "because_i_said_so",
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-bad-reason")},
        )

        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == "validation.failed"

    async def test_the_client_may_not_send_the_balance(self, owner_client):
        """`quantity_before` is the server's figure, not the client's.

        A client that sent its own would be asking the server to believe
        a number it can check.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                        "quantity_before": "999",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-extra")},
        )

        assert response.status_code == 422, response.text

    async def test_the_write_needs_an_idempotency_key(self, owner_client):
        """A write without the key is refused, not silently non-idempotent."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                    }
                ],
            },
            headers=headers,
        )

        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == "validation.failed"

    async def test_the_write_needs_the_csrf_token(self, owner_client):
        """A write is CSRF-protected."""
        http_client, _ = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                    }
                ],
            },
            headers={"Idempotency-Key": _key("adj-csrf")},
        )

        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "auth.csrf_failed"

    async def test_a_replay_returns_the_original_adjustment(self, owner_client):
        """The same key twice posts one adjustment, not two."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")
        key = _key("adj-replay")

        payload = {
            "location_id": location_id,
            "adjustment_type": "addition",
            "reason_code": REASON_OTHER,
            "items": [
                {
                    "medicine_id": medicine_id,
                    "batch_id": batch_id,
                    "quantity": "3",
                }
            ],
        }

        first = await http_client.post(
            "/api/v1/stock-adjustments",
            json=payload,
            headers={**headers, "Idempotency-Key": key},
        )
        assert first.status_code == 201, first.text

        second = await http_client.post(
            "/api/v1/stock-adjustments",
            json=payload,
            headers={**headers, "Idempotency-Key": key},
        )

        assert second.status_code == 200, second.text
        assert second.json()["data"]["id"] == first.json()["data"]["id"]

        # The shelf moved once, not twice.
        assert await _level_quantity(batch_id, location_id) == Decimal("103.000")

    async def test_the_adjustment_can_be_read_back(self, owner_client):
        """The document survives the request that made it."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-read")},
        )
        assert created.status_code == 201, created.text
        adjustment_id = created.json()["data"]["id"]

        response = await http_client.get(f"/api/v1/stock-adjustments/{adjustment_id}")

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["id"] == adjustment_id
        assert len(body["items"]) == 1

    async def test_the_adjustment_appears_in_the_list(self, owner_client):
        """The list carries the new document."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-list")},
        )
        assert created.status_code == 201, created.text
        adjustment_id = created.json()["data"]["id"]

        response = await http_client.get(
            "/api/v1/stock-adjustments", params={"page_size": 100}
        )

        assert response.status_code == 200, response.text
        ids = [row["id"] for row in response.json()]
        assert adjustment_id in ids


# --- transfers -----------------------------------------------------------


class TestTheStockTransfer:
    """`POST /stock-transfers` — the two-phase move between two shelves."""

    async def test_a_transfer_starts_in_draft_and_moves_nothing(self, owner_client):
        """Creating a transfer checks the source but moves nothing."""
        http_client, headers = owner_client
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="100")
        to_location = await _second_location_id()
        units = await unit_ids()

        response = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "10",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-create")},
        )

        assert response.status_code == 201, response.text
        body = response.json()["data"]
        assert body["status"] == "draft"
        assert body["total_quantity"] == "10.000"

        # Nothing moved.
        assert await _level_quantity(batch_id, from_location) == Decimal("100.000")

    async def test_a_transfer_to_the_same_location_is_refused(self, owner_client):
        """A transfer that goes nowhere is not a transfer."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")
        units = await unit_ids()

        response = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": location_id,
                "to_location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-same")},
        )

        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == "stock.location_mismatch"

    async def test_a_transfer_the_source_cannot_cover_is_refused(self, owner_client):
        """A transfer larger than the source's stock is refused at creation."""
        http_client, headers = owner_client
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="10")
        to_location = await _second_location_id()
        units = await unit_ids()

        response = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "50",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-short")},
        )

        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == "stock.insufficient"

    async def test_dispatch_takes_the_stock_off_the_source(self, owner_client):
        """Dispatching writes a `transfer_out` and drops the source."""
        http_client, headers = owner_client
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="100")
        to_location = await _second_location_id()
        units = await unit_ids()

        created = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "30",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-disp")},
        )
        assert created.status_code == 201, created.text
        transfer_id = created.json()["data"]["id"]

        response = await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/dispatch",
            headers={**headers, "Idempotency-Key": _key("trf-disp-key")},
        )

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["status"] == "dispatched"
        assert body["dispatched_at"] is not None

        assert await _level_quantity(batch_id, from_location) == Decimal("70.000")

        movements = await _movements_for(transfer_id)
        assert len(movements) == 1
        assert movements[0]["movement_type"] == "transfer_out"
        assert Decimal(str(movements[0]["quantity_delta"])) == Decimal("-30.000")
        assert Decimal(str(movements[0]["quantity_before"])) == Decimal("100.000")
        assert Decimal(str(movements[0]["quantity_after"])) == Decimal("70.000")

    async def test_receiving_puts_the_stock_on_the_destination(self, owner_client):
        """Receiving writes a `transfer_in` and raises the destination."""
        http_client, headers = owner_client
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="100")
        to_location = await _second_location_id()
        units = await unit_ids()

        created = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "30",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-recv")},
        )
        transfer_id = created.json()["data"]["id"]

        dispatched = await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/dispatch",
            headers={**headers, "Idempotency-Key": _key("trf-recv-d")},
        )
        assert dispatched.status_code == 200, dispatched.text

        response = await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/receive",
            headers={**headers, "Idempotency-Key": _key("trf-recv-r")},
        )

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["status"] == "received"
        assert body["received_at"] is not None
        assert body["items"][0]["quantity_received"] == "30.000"

        assert await _level_quantity(batch_id, to_location) == Decimal("30.000")

    async def test_the_two_movements_are_equal_and_opposite(self, owner_client):
        """The source loses exactly what the destination gains.

        This is the property that makes the transfer a transfer: the
        total across the two locations is conserved.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="100")
        to_location = await _second_location_id()
        units = await unit_ids()

        created = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "30",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-pair")},
        )
        transfer_id = created.json()["data"]["id"]

        await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/dispatch",
            headers={**headers, "Idempotency-Key": _key("trf-pair-d")},
        )
        await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/receive",
            headers={**headers, "Idempotency-Key": _key("trf-pair-r")},
        )

        movements = await _movements_for(transfer_id)
        assert len(movements) == 2

        by_type = {row["movement_type"]: row for row in movements}
        assert set(by_type) == {"transfer_out", "transfer_in"}

        out_delta = Decimal(str(by_type["transfer_out"]["quantity_delta"]))
        in_delta = Decimal(str(by_type["transfer_in"]["quantity_delta"]))
        assert out_delta == Decimal("-30.000")
        assert in_delta == Decimal("30.000")
        assert out_delta + in_delta == Decimal("0.000")

    async def test_the_total_across_the_two_locations_is_conserved(self, owner_client):
        """The stock neither appears nor disappears across a transfer."""
        http_client, headers = owner_client
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="100")
        to_location = await _second_location_id()
        units = await unit_ids()

        before = await _level_quantity(batch_id, from_location) + await _level_quantity(
            batch_id, to_location
        )

        created = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "30",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-cons")},
        )
        transfer_id = created.json()["data"]["id"]

        await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/dispatch",
            headers={**headers, "Idempotency-Key": _key("trf-cons-d")},
        )
        await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/receive",
            headers={**headers, "Idempotency-Key": _key("trf-cons-r")},
        )

        after = await _level_quantity(batch_id, from_location) + await _level_quantity(
            batch_id, to_location
        )

        assert after == before == Decimal("100.000")

    async def test_a_transfer_cannot_be_received_before_it_is_dispatched(
        self, owner_client
    ):
        """The two phases are in order."""
        http_client, headers = owner_client
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="100")
        to_location = await _second_location_id()
        units = await unit_ids()

        created = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "5",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-order")},
        )
        transfer_id = created.json()["data"]["id"]

        response = await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/receive",
            headers={**headers, "Idempotency-Key": _key("trf-order-r")},
        )

        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "stock_transfer.not_receivable"

    async def test_a_dispatched_transfer_cannot_be_dispatched_again(self, owner_client):
        """A second dispatch is refused rather than taking the stock twice."""
        http_client, headers = owner_client
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="100")
        to_location = await _second_location_id()
        units = await unit_ids()

        created = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "5",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-twice")},
        )
        transfer_id = created.json()["data"]["id"]

        first = await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/dispatch",
            headers={**headers, "Idempotency-Key": _key("trf-twice-d1")},
        )
        assert first.status_code == 200, first.text

        second = await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/dispatch",
            headers={**headers, "Idempotency-Key": _key("trf-twice-d2")},
        )

        assert second.status_code == 409, second.text
        assert second.json()["error"]["code"] == "stock_transfer.not_dispatchable"

        # The stock left the source once.
        assert await _level_quantity(batch_id, from_location) == Decimal("95.000")

    async def test_a_replayed_dispatch_does_not_take_the_stock_twice(
        self, owner_client
    ):
        """The same dispatch key twice moves the stock once."""
        http_client, headers = owner_client
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="100")
        to_location = await _second_location_id()
        units = await unit_ids()

        created = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "5",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-replay")},
        )
        transfer_id = created.json()["data"]["id"]
        key = _key("trf-replay-d")

        first = await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/dispatch",
            headers={**headers, "Idempotency-Key": key},
        )
        assert first.status_code == 200, first.text

        second = await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/dispatch",
            headers={**headers, "Idempotency-Key": key},
        )

        assert second.status_code == 200, second.text
        assert await _level_quantity(batch_id, from_location) == Decimal("95.000")

        movements = await _movements_for(transfer_id)
        assert len(movements) == 1

    async def test_the_transfer_can_be_read_back(self, owner_client):
        """The document survives the request that made it."""
        http_client, headers = owner_client
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="100")
        to_location = await _second_location_id()
        units = await unit_ids()

        created = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "5",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-read")},
        )
        transfer_id = created.json()["data"]["id"]

        response = await http_client.get(f"/api/v1/stock-transfers/{transfer_id}")

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["id"] == transfer_id
        assert len(body["items"]) == 1


# --- counts --------------------------------------------------------------


class TestTheStockCount:
    """`POST /stock-counts` — what the shelf actually holds."""

    async def test_a_count_opens_in_draft(self, owner_client):
        """Opening a count does not move anything."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await http_client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": "97",
                    }
                ],
            },
            headers=headers,
        )

        assert response.status_code == 201, response.text
        body = response.json()["data"]
        assert body["status"] == "draft"
        assert body["posted_at"] is None

        # The expected quantity is not known until posting.
        assert body["items"][0]["expected_quantity"] == "0.000"

        assert await _level_quantity(batch_id, location_id) == Decimal("100.000")

    async def test_posting_snapshots_the_system_quantity(self, owner_client):
        """The variance is measured against what the shelf held.

        The snapshot is taken at the moment of posting, so the count
        answers "what did we believe, and what was actually there?" with
        both halves from the same moment.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": "97",
                    }
                ],
            },
            headers=headers,
        )
        count_id = created.json()["data"]["id"]

        response = await http_client.post(
            f"/api/v1/stock-counts/{count_id}/post",
            headers={**headers, "Idempotency-Key": _key("cnt-post")},
        )

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["status"] == "posted"
        assert body["posted_at"] is not None

        item = body["items"][0]
        assert item["expected_quantity"] == "100.000"
        assert item["counted_quantity"] == "97.000"
        assert item["variance_quantity"] == "-3.000"
        assert item["variance_value"] == "-24.60"

        assert body["total_variance_quantity"] == "-3.000"
        assert body["total_variance_value"] == "-24.60"

        assert await _level_quantity(batch_id, location_id) == Decimal("97.000")

    async def test_the_count_writes_a_movement(self, owner_client):
        """A count's variance lands in the ledger."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": "97",
                    }
                ],
            },
            headers=headers,
        )
        count_id = created.json()["data"]["id"]

        await http_client.post(
            f"/api/v1/stock-counts/{count_id}/post",
            headers={**headers, "Idempotency-Key": _key("cnt-mov")},
        )

        movements = await _movements_for(count_id)
        assert len(movements) == 1
        movement = movements[0]
        assert movement["movement_type"] == "stock_count"
        assert movement["reference_type"] == "stock_count"
        assert Decimal(str(movement["quantity_delta"])) == Decimal("-3.000")
        assert Decimal(str(movement["quantity_before"])) == Decimal("100.000")
        assert Decimal(str(movement["quantity_after"])) == Decimal("97.000")

    async def test_a_line_counted_correctly_writes_no_movement(self, owner_client):
        """Nothing changed, so there is nothing to record.

        The ledger refuses a zero-delta movement (`CHECK (quantity_delta <>
        0)`), and rightly so.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": "100",
                    }
                ],
            },
            headers=headers,
        )
        count_id = created.json()["data"]["id"]

        response = await http_client.post(
            f"/api/v1/stock-counts/{count_id}/post",
            headers={**headers, "Idempotency-Key": _key("cnt-zero")},
        )

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["items"][0]["variance_quantity"] == "0.000"

        assert await _movements_for(count_id) == []

    async def test_a_line_that_was_not_counted_blocks_the_posting(self, owner_client):
        """ "Not counted" is not "counted as zero".

        The distinction is the difference between a stocktake and a
        write-off, so a count with an uncounted line is refused rather
        than silently leaving the shelf alone.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": None,
                    }
                ],
            },
            headers=headers,
        )
        assert created.status_code == 201, created.text
        count_id = created.json()["data"]["id"]

        response = await http_client.post(
            f"/api/v1/stock-counts/{count_id}/post",
            headers={**headers, "Idempotency-Key": _key("cnt-uncounted")},
        )

        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == "stock.count_not_counted"

        # The shelf is untouched and no movement was written.
        assert await _level_quantity(batch_id, location_id) == Decimal("100.000")
        assert await _movements_for(count_id) == []

    async def test_a_counted_zero_takes_the_stock_off_the_shelf(self, owner_client):
        """A line counted as zero writes the stock off."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": "0",
                    }
                ],
            },
            headers=headers,
        )
        count_id = created.json()["data"]["id"]

        response = await http_client.post(
            f"/api/v1/stock-counts/{count_id}/post",
            headers={**headers, "Idempotency-Key": _key("cnt-zeroed")},
        )

        assert response.status_code == 200, response.text
        assert await _level_quantity(batch_id, location_id) == Decimal("0.000")

    async def test_a_count_can_correct_the_stock_upwards(self, owner_client):
        """A count that finds more than the system believed is a correction.

        A count is not only a write-off. A shelf that was found to hold
        *more* than the system believed had the difference added back,
        and the variance is positive.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="10")

        created = await http_client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": "25",
                    }
                ],
            },
            headers=headers,
        )
        count_id = created.json()["data"]["id"]

        response = await http_client.post(
            f"/api/v1/stock-counts/{count_id}/post",
            headers={**headers, "Idempotency-Key": _key("cnt-up")},
        )

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["items"][0]["variance_quantity"] == "15.000"
        assert await _level_quantity(batch_id, location_id) == Decimal("25.000")

    async def test_a_count_can_be_posted_only_once(self, owner_client):
        """A second posting with a new key is refused.

        The count is a fact about a moment in time. A second posting
        would write the variance against a quantity that has already
        been corrected, which is not what the operator meant.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": "97",
                    }
                ],
            },
            headers=headers,
        )
        count_id = created.json()["data"]["id"]

        first = await http_client.post(
            f"/api/v1/stock-counts/{count_id}/post",
            headers={**headers, "Idempotency-Key": _key("cnt-once-1")},
        )
        assert first.status_code == 200, first.text

        second = await http_client.post(
            f"/api/v1/stock-counts/{count_id}/post",
            headers={**headers, "Idempotency-Key": _key("cnt-once-2")},
        )

        assert second.status_code == 409, second.text
        assert second.json()["error"]["code"] == "stock_count.already_posted"

        # The stock moved once.
        assert await _level_quantity(batch_id, location_id) == Decimal("97.000")
        assert len(await _movements_for(count_id)) == 1

    async def test_a_replayed_posting_posts_the_count_once(self, owner_client):
        """The same key twice posts the count once."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")
        key = _key("cnt-replay")

        created = await http_client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": "97",
                    }
                ],
            },
            headers=headers,
        )
        count_id = created.json()["data"]["id"]

        first = await http_client.post(
            f"/api/v1/stock-counts/{count_id}/post",
            headers={**headers, "Idempotency-Key": key},
        )
        assert first.status_code == 200, first.text

        second = await http_client.post(
            f"/api/v1/stock-counts/{count_id}/post",
            headers={**headers, "Idempotency-Key": key},
        )

        assert second.status_code == 200, second.text
        assert await _level_quantity(batch_id, location_id) == Decimal("97.000")
        assert len(await _movements_for(count_id)) == 1

    async def test_the_count_can_be_read_back(self, owner_client):
        """The document survives the request that made it."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": "97",
                    }
                ],
            },
            headers=headers,
        )
        count_id = created.json()["data"]["id"]

        response = await http_client.get(f"/api/v1/stock-counts/{count_id}")

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["id"] == count_id
        assert len(body["items"]) == 1

    async def test_the_count_appears_in_the_list(self, owner_client):
        """The list carries the new document."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": "97",
                    }
                ],
            },
            headers=headers,
        )
        count_id = created.json()["data"]["id"]

        response = await http_client.get(
            "/api/v1/stock-counts", params={"page_size": 100}
        )

        assert response.status_code == 200, response.text
        ids = [row["id"] for row in response.json()]
        assert count_id in ids


# --- the append-only guarantee --------------------------------------------


class TestTheLedgerIsAppendOnly:
    """The database refuses to rewrite what the three documents wrote."""

    async def test_a_movement_cannot_be_edited(self, owner_client):
        """A movement row is evidence, and evidence is not edited.

        The row is the one the adjustment wrote, so the test proves the
        guard on a real ledger row rather than on a row built to fit it.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "5",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-mov-edit")},
        )
        assert created.status_code == 201, created.text
        adjustment_id = created.json()["data"]["id"]

        engine = create_async_engine(db_settings.DATABASE_URL)
        try:
            async with engine.begin() as connection:
                with pytest.raises(Exception) as caught:
                    await connection.execute(
                        text(
                            "UPDATE stock_movements SET quantity_delta = 500.000 "
                            "WHERE reference_id = :id"
                        ),
                        {"id": adjustment_id},
                    )
        finally:
            await engine.dispose()

        assert "append-only" in str(caught.value).lower()

    async def test_an_adjustment_line_cannot_be_edited(self, owner_client):
        """A posted adjustment's line is a fact about the shelf.

        The line is frozen once its parent document has left `draft`, and
        a posted adjustment is a document that has been posted.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "5",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-line-edit")},
        )
        assert created.status_code == 201, created.text
        adjustment_id = created.json()["data"]["id"]

        engine = create_async_engine(db_settings.DATABASE_URL)
        try:
            async with engine.begin() as connection:
                with pytest.raises(Exception) as caught:
                    await connection.execute(
                        text(
                            "UPDATE stock_adjustment_items SET quantity = 500.000 "
                            "WHERE stock_adjustment_id = :id"
                        ),
                        {"id": adjustment_id},
                    )
        finally:
            await engine.dispose()

        assert "append-only" in str(caught.value).lower()

    async def test_a_posted_adjustment_cannot_be_deleted(self, owner_client):
        """A posted adjustment is not deletable.

        The check runs on its own connection because the `client` fixture
        commits for real, and a refused DELETE aborts the transaction.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-del")},
        )
        adjustment_id = created.json()["data"]["id"]

        engine = create_async_engine(db_settings.DATABASE_URL)
        try:
            async with engine.begin() as connection:
                with pytest.raises(Exception) as caught:
                    await connection.execute(
                        text("DELETE FROM stock_adjustments WHERE id = :id"),
                        {"id": adjustment_id},
                    )
        finally:
            await engine.dispose()

        assert "append-only" in str(caught.value).lower()

    async def test_a_posted_adjustment_figure_cannot_be_rewritten(self, owner_client):
        """The totals on a posted adjustment are frozen.

        The trigger refuses a change to the figures but permits the
        documented status transitions, so a guard that blocks everything
        would be theatre.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        created = await http_client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-rewrite")},
        )
        adjustment_id = created.json()["data"]["id"]

        engine = create_async_engine(db_settings.DATABASE_URL)
        try:
            async with engine.begin() as connection:
                with pytest.raises(Exception) as caught:
                    await connection.execute(
                        text(
                            "UPDATE stock_adjustments SET total_quantity = 999.000 "
                            "WHERE id = :id"
                        ),
                        {"id": adjustment_id},
                    )
        finally:
            await engine.dispose()

        assert "immutable" in str(caught.value).lower()

    async def test_a_draft_transfer_can_still_be_dispatched(self, owner_client):
        """The guard permits the documented transitions.

        This is the case that stops the guard from being theatre. A
        transfer that cannot be dispatched is a shop that cannot move
        stock between its shelves.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="100")
        to_location = await _second_location_id()
        units = await unit_ids()

        created = await http_client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "5",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-lifecycle")},
        )
        transfer_id = created.json()["data"]["id"]

        response = await http_client.post(
            f"/api/v1/stock-transfers/{transfer_id}/dispatch",
            headers={**headers, "Idempotency-Key": _key("trf-lifecycle-d")},
        )

        assert response.status_code == 200, response.text
        assert response.json()["data"]["status"] == "dispatched"


# --- the permissions ------------------------------------------------------


class TestThePermissions:
    """Each of the three writes is a permission of its own."""

    async def _cashier_client(self, client, owner):
        """A client signed in as a cashier, who cannot write stock."""
        from app.core.passwords import hash_password
        from app.models.staff_members import StaffMember
        from app.models.staff_roles import StaffRole

        email = f"cashier-{uuid.uuid4().hex[:8]}@example.com"
        async with AsyncSessionLocal() as session:
            role = (
                await session.execute(
                    text("SELECT id FROM roles WHERE role_key = 'cashier'")
                )
            ).scalar_one()
            member = StaffMember(
                staff_code=f"CSH-{uuid.uuid4().hex[:8]}",
                full_name="Stock Cashier",
                email=email,
                password_hash=hash_password("Str0ngPass!2026"),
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
                    role_id=role,
                    assigned_by=member.id,
                )
            )
            await session.commit()

        login = await client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": "Str0ngPass!2026"},
        )
        assert login.status_code == 200, login.text
        csrf = login.json()["csrf_token"]
        return {"X-CSRF-Token": csrf}

    async def test_a_cashier_cannot_post_an_adjustment(self, client, owner):
        """`stock.adjust` is a permission of its own."""
        headers = await self._cashier_client(client, owner)
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("adj-perm")},
        )

        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "permission.denied"

    async def test_a_cashier_cannot_create_a_transfer(self, client, owner):
        """`stock.transfer` is a permission of its own."""
        headers = await self._cashier_client(client, owner)
        medicine_id, batch_id, from_location, _ = await _seed_shelf(on_hand="100")
        to_location = await _second_location_id()
        units = await unit_ids()

        response = await client.post(
            "/api/v1/stock-transfers",
            json={
                "from_location_id": from_location,
                "to_location_id": to_location,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                        "unit_id": units["PCS"],
                    }
                ],
            },
            headers={**headers, "Idempotency-Key": _key("trf-perm")},
        )

        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "permission.denied"

    async def test_a_cashier_cannot_open_a_count(self, client, owner):
        """`stock.count` is a permission of its own."""
        headers = await self._cashier_client(client, owner)
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await client.post(
            "/api/v1/stock-counts",
            json={
                "location_id": location_id,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "counted_quantity": "10",
                    }
                ],
            },
            headers=headers,
        )

        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "permission.denied"

    async def test_an_anonymous_caller_cannot_post_an_adjustment(self, client):
        """The routes are not public."""
        medicine_id, batch_id, location_id, _ = await _seed_shelf(on_hand="100")

        response = await client.post(
            "/api/v1/stock-adjustments",
            json={
                "location_id": location_id,
                "adjustment_type": "addition",
                "reason_code": REASON_OTHER,
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": batch_id,
                        "quantity": "1",
                    }
                ],
            },
        )

        assert response.status_code == 401, response.text
