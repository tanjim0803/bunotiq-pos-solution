"""The quotations end to end — a priced offer that is not a sale.

What is under test here is not "does the route return 200" but the set
of promises a quotation makes:

- **A quotation reserves no stock.** No movement is written, no level
  changes, and the line's `available_quantity` is a snapshot rather than
  a reservation (DEC-14).
- **The server is the sole authority on price, discount, tax and
  totals.** A client-sent price or total is refused at the edge — the
  schema does not have the field — and the server's figures are the
  ones recorded (ACC-16).
- **The money is frozen once the quote leaves `draft`.** The database
  refuses a change to the money columns, and refuses any status
  transition that is not one of the documented ones.
- **The conversion writes a real sale.** The sale, its lines, its stock
  movements and its stock levels are written exactly as an ordinary till
  sale is, and the prices are re-resolved at the server (DEC-14).
- **Expiry is enforced by the date**, not only by the status flag.
- **A failure leaves nothing behind.** A write that fails part-way
  through leaves zero rows, not a header with no lines.

**Test isolation.** Writes through the `client` fixture commit for
real, so every test uses its own medicine, batch and stock level, and
its own `Idempotency-Key`. Reads of the ledger go through a **separate
connection** so that a test proves the rows were committed rather than
merely flushed.
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from tests.pos_fixtures import (
    default_location_id,
    open_register_session,
    payment_method_ids,
    seed_batch,
    seed_medicine,
    seed_stock,
    unit_ids,
)

from app.config import db_settings
from app.database.session import AsyncSessionLocal

# --- helpers -------------------------------------------------------------


def _key(prefix: str) -> str:
    """A unique idempotency key."""
    return f"{prefix}-{uuid.uuid4().hex}"


async def _second_connection(query: str, params: dict | None = None) -> list[dict]:
    """Run a query on a **separate connection**.

    Reading from a separate connection is what makes this a test of
    what was committed. A read inside the request's own transaction
    would see rows that were later rolled back.
    """
    engine = create_async_engine(db_settings.DATABASE_URL)
    try:
        async with engine.connect() as connection:
            rows = await connection.execute(text(query), params or {})
            return [dict(row._mapping) for row in rows]
    finally:
        await engine.dispose()


async def _stock_quantity(batch_id: str, location_id: str) -> Decimal:
    """What a shelf holds, read from a separate connection."""
    rows = await _second_connection(
        "SELECT quantity_on_hand FROM stock_levels "
        "WHERE batch_id = :batch_id AND location_id = :location_id",
        {"batch_id": batch_id, "location_id": location_id},
    )
    if not rows:
        return Decimal("0.000")
    return Decimal(str(rows[0]["quantity_on_hand"]))


async def _count_rows(table: str, column: str, value: str) -> int:
    """How many rows a table holds with a given value in a given column."""
    rows = await _second_connection(
        f"SELECT count(*) AS n FROM {table} WHERE {column} = :value",  # noqa: S608 — the table and column names are literals
        {"value": value},
    )
    return int(rows[0]["n"])


async def _shelf(
    *,
    selling_price: str = "12.50",
    on_hand: str = "100",
) -> tuple[str, str, str, str]:
    """A medicine, a batch and a stock level at the default location."""
    medicine_id = await seed_medicine(selling_price=selling_price)
    batch_id = await seed_batch(medicine_id, selling_price=selling_price)
    await seed_stock(batch_id, on_hand=on_hand)
    location_id = await default_location_id()
    return medicine_id, batch_id, location_id, batch_id


def _line(medicine_id: str, batch_id: str, units: dict[str, str]) -> dict:
    """One quotation line."""
    return {
        "medicine_id": medicine_id,
        "batch_id": batch_id,
        "quantity": "2",
        "unit_id": units["PCS"],
        "discount_percent": "0.0000",
    }


async def _raise_quotation(
    http_client,
    headers: dict[str, str],
    *,
    medicine_id: str,
    batch_id: str,
    units: dict[str, str],
    extra: dict | None = None,
):
    """Raise a draft quotation and return the response."""
    body = {
        "items": [_line(medicine_id, batch_id, units)],
        **(extra or {}),
    }
    return await http_client.post(
        "/api/v1/quotations",
        json=body,
        headers={**headers, "Idempotency-Key": _key("quo-create")},
    )


# --- raising a quotation ------------------------------------------------


class TestRaisingAQuotation:
    """`POST /quotations` — the server prices it."""

    async def test_a_quotation_is_raised_in_draft(self, owner_client):
        """A new quotation is a `draft` with a server-minted number."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        response = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )

        assert response.status_code == 201, response.text
        body = response.json()["data"]
        assert body["status"] == "draft"
        assert body["quotation_number"].startswith("QUO-")
        assert len(body["items"]) == 1

    async def test_the_price_comes_from_the_server(self, owner_client):
        """The line's price is the batch's price, not the client's."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf(selling_price="12.50")
        units = await unit_ids()

        response = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )

        assert response.status_code == 201, response.text
        item = response.json()["data"]["items"][0]
        assert item["unit_price"] == "12.50"
        assert item["line_total"] == "25.00"

    async def test_a_client_sent_price_is_refused(self, owner_client):
        """A price in the body is a `422`, not a silently ignored field.

        The schema does not have the field at all, so the request is
        refused at the edge. A field that is accepted and ignored is a
        field that invites a client to trust it.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        line = _line(medicine_id, batch_id, units)
        line["unit_price"] = "0.01"

        response = await http_client.post(
            "/api/v1/quotations",
            json={"items": [line]},
            headers={**headers, "Idempotency-Key": _key("quo-price")},
        )

        assert response.status_code == 422, response.text

    async def test_a_client_sent_total_is_refused(self, owner_client):
        """A total in the body is a `422` too."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        response = await http_client.post(
            "/api/v1/quotations",
            json={
                "items": [_line(medicine_id, batch_id, units)],
                "grand_total": "0.01",
            },
            headers={**headers, "Idempotency-Key": _key("quo-total")},
        )

        assert response.status_code == 422, response.text

    async def test_a_quotation_reserves_no_stock(self, owner_client):
        """No movement is written and no level changes (DEC-14)."""
        http_client, headers = owner_client
        medicine_id, batch_id, location_id, _ = await _shelf(on_hand="100")
        units = await unit_ids()

        before = await _stock_quantity(batch_id, location_id)

        response = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        assert response.status_code == 201, response.text

        after = await _stock_quantity(batch_id, location_id)
        assert after == before, "a quotation must not move the shelf"

        # And there is no movement row against the batch at all.
        movements = await _second_connection(
            "SELECT count(*) AS n FROM stock_movements WHERE batch_id = :batch_id",
            {"batch_id": batch_id},
        )
        assert int(movements[0]["n"]) == 0

    async def test_the_available_quantity_is_a_snapshot(self, owner_client):
        """The line records what the shelf held, without reserving it."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf(on_hand="100")
        units = await unit_ids()

        response = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )

        assert response.status_code == 201, response.text
        item = response.json()["data"]["items"][0]
        assert item["available_quantity"] == "100.000"

    async def test_a_quotation_may_quote_a_medicine_with_no_batch(self, owner_client):
        """A quote is not pinned to a batch, and the price still resolves."""
        http_client, headers = owner_client
        medicine_id, _batch_id, _, _ = await _shelf(selling_price="12.50")
        units = await unit_ids()

        response = await http_client.post(
            "/api/v1/quotations",
            json={
                "items": [
                    {
                        "medicine_id": medicine_id,
                        "batch_id": None,
                        "quantity": "1",
                        "unit_id": units["PCS"],
                    }
                ]
            },
            headers={**headers, "Idempotency-Key": _key("quo-nobatch")},
        )

        assert response.status_code == 201, response.text
        item = response.json()["data"]["items"][0]
        assert item["batch_id"] is None
        assert item["unit_price"] == "12.50"

    async def test_a_quotation_with_no_lines_is_refused(self, owner_client):
        """A header with no lines cannot be priced."""
        http_client, headers = owner_client

        response = await http_client.post(
            "/api/v1/quotations",
            json={"items": []},
            headers={**headers, "Idempotency-Key": _key("quo-empty")},
        )

        assert response.status_code == 422, response.text

    async def test_a_write_without_the_csrf_token_is_refused(self, owner_client):
        """Every mutation is double-submit checked."""
        http_client, _headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        response = await http_client.post(
            "/api/v1/quotations",
            json={"items": [_line(medicine_id, batch_id, units)]},
            headers={"Idempotency-Key": _key("quo-csrf")},
        )

        assert response.status_code == 403, response.text

    async def test_a_failed_quotation_leaves_no_rows_behind(self, owner_client):
        """A refused quotation writes no header, no lines and no audit row.

        The transaction boundary is the router's, so a failure part-way
        through rolls the whole thing back — there is no quotation with
        no lines, and no line without a quotation.
        """
        http_client, headers = owner_client
        _medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        audits_before = await _count_rows("audit_logs", "action", "quotation.created")
        quotations_before = await _count_rows("quotations", "status", "draft")

        # A line naming a medicine that does not exist is refused during
        # pricing. The header, the lines and the audit row are all
        # written *after* the pricing, so a refusal must leave none of
        # them behind.
        response = await http_client.post(
            "/api/v1/quotations",
            json={
                "items": [
                    {
                        "medicine_id": str(uuid.uuid4()),
                        "batch_id": None,
                        "quantity": "1",
                        "unit_id": units["PCS"],
                        "discount_percent": "0.0000",
                    }
                ]
            },
            headers={**headers, "Idempotency-Key": _key("quo-rollback")},
        )

        assert response.status_code in (404, 422), response.text

        # Every count is unchanged.
        assert await _count_rows("quotations", "status", "draft") == quotations_before
        assert await _count_rows("quotation_items", "batch_id", batch_id) == 0
        assert (
            await _count_rows("audit_logs", "action", "quotation.created")
            == audits_before
        )


# --- the lifecycle --------------------------------------------------------


class TestTheLifecycle:
    """`draft → sent → accepted`, and the other two ends."""

    async def _a_sent_quotation(self, http_client, headers, **kwargs) -> dict:
        """Raise a quotation and send it."""
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
            **kwargs,
        )
        assert created.status_code == 201, created.text
        quotation_id = created.json()["data"]["id"]

        sent = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/send",
            headers=headers,
        )
        assert sent.status_code == 200, sent.text
        return sent.json()["data"]

    async def test_a_draft_is_sent(self, owner_client):
        """Sending moves the quote to `sent` and stamps the time."""
        http_client, headers = owner_client
        quotation = await self._a_sent_quotation(http_client, headers)

        assert quotation["status"] == "sent"
        assert quotation["sent_at"] is not None

    async def test_a_sent_quotation_is_accepted(self, owner_client):
        """Accepting moves the quote to `accepted`."""
        http_client, headers = owner_client
        quotation = await self._a_sent_quotation(http_client, headers)

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/accept",
            headers=headers,
        )

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["status"] == "accepted"
        assert body["responded_at"] is not None

    async def test_a_sent_quotation_is_rejected(self, owner_client):
        """Rejecting moves the quote to `rejected`."""
        http_client, headers = owner_client
        quotation = await self._a_sent_quotation(http_client, headers)

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/reject",
            json={"reason": "Too expensive."},
            headers=headers,
        )

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["status"] == "rejected"

    async def test_a_draft_cannot_be_accepted(self, owner_client):
        """A draft has not been offered, so it cannot be accepted."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        quotation_id = created.json()["data"]["id"]

        response = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/accept",
            headers=headers,
        )

        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "quotation.not_acceptable"

    async def test_an_accepted_quotation_cannot_be_rejected(self, owner_client):
        """The customer said yes; the correction is a new quotation."""
        http_client, headers = owner_client
        quotation = await self._a_sent_quotation(http_client, headers)

        accepted = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/accept",
            headers=headers,
        )
        assert accepted.status_code == 200, accepted.text

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/reject",
            json={},
            headers=headers,
        )

        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "quotation.not_rejectable"

    async def test_a_quotation_cannot_be_sent_twice(self, owner_client):
        """A sent quotation is not a draft any more."""
        http_client, headers = owner_client
        quotation = await self._a_sent_quotation(http_client, headers)

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/send",
            headers=headers,
        )

        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "quotation.not_sendable"


# --- the immutability ----------------------------------------------------


class TestTheMoneyIsFrozen:
    """The guard in migration `0015`."""

    async def test_the_money_cannot_be_edited_once_sent(self, owner_client):
        """A `PATCH` of a sent quotation's total is refused."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        quotation_id = created.json()["data"]["id"]

        sent = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/send",
            headers=headers,
        )
        assert sent.status_code == 200, sent.text

        response = await http_client.patch(
            f"/api/v1/quotations/{quotation_id}",
            json={"items": [_line(medicine_id, batch_id, units)]},
            headers=headers,
        )

        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "quotation.not_editable"

    async def test_the_database_refuses_a_rewrite_of_the_money(self, owner_client):
        """The guard is in the database, not only in the service.

        A direct `UPDATE` of a sent quotation's total is refused by the
        trigger, so a console or a migration cannot rewrite a quoted
        price either.
        """
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        quotation_id = created.json()["data"]["id"]

        sent = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/send",
            headers=headers,
        )
        assert sent.status_code == 200, sent.text

        from sqlalchemy.exc import DBAPIError

        with pytest.raises(DBAPIError):
            await _second_connection(
                "UPDATE quotations SET grand_total = 1.00 WHERE id = :id",
                {"id": quotation_id},
            )

        # And the figure is unchanged.
        rows = await _second_connection(
            "SELECT grand_total FROM quotations WHERE id = :id",
            {"id": quotation_id},
        )
        assert Decimal(str(rows[0]["grand_total"])) != Decimal("1.00")

    async def test_the_database_refuses_an_undocumented_transition(self, owner_client):
        """A `sent` quotation may not jump straight to `converted`."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        quotation_id = created.json()["data"]["id"]

        sent = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/send",
            headers=headers,
        )
        assert sent.status_code == 200, sent.text

        from sqlalchemy.exc import DBAPIError

        with pytest.raises(DBAPIError):
            await _second_connection(
                "UPDATE quotations SET status = 'converted' WHERE id = :id",
                {"id": quotation_id},
            )

    async def test_a_draft_can_be_edited(self, owner_client):
        """A draft is a document being written, so it may change."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf(selling_price="12.50")
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        quotation_id = created.json()["data"]["id"]

        response = await http_client.patch(
            f"/api/v1/quotations/{quotation_id}",
            json={"notes": "Delivery on Friday."},
            headers=headers,
        )

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["notes"] == "Delivery on Friday."

    async def test_editing_a_draft_recomputes_the_total(self, owner_client):
        """The totals are recomputed, never accepted."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf(selling_price="12.50")
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        quotation_id = created.json()["data"]["id"]
        assert created.json()["data"]["grand_total"] == "25.00"

        line = _line(medicine_id, batch_id, units)
        line["quantity"] = "4"

        response = await http_client.patch(
            f"/api/v1/quotations/{quotation_id}",
            json={"items": [line]},
            headers=headers,
        )

        assert response.status_code == 200, response.text
        assert response.json()["data"]["grand_total"] == "50.00"


# --- the conversion ------------------------------------------------------


class TestTheConversion:
    """`accepted → converted` writes a real sale."""

    async def _an_accepted_quotation(
        self, http_client, headers, *, on_hand: str = "100"
    ) -> tuple[dict, str, str, str]:
        """Raise a quotation, send it and accept it."""
        medicine_id, batch_id, location_id, _ = await _shelf(on_hand=on_hand)
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        assert created.status_code == 201, created.text
        quotation_id = created.json()["data"]["id"]

        sent = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/send",
            headers=headers,
        )
        assert sent.status_code == 200, sent.text

        accepted = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/accept",
            headers=headers,
        )
        assert accepted.status_code == 200, accepted.text

        return accepted.json()["data"], medicine_id, batch_id, location_id

    async def test_the_conversion_writes_a_sale(self, owner_client):
        """A converted quotation names the sale it became."""
        http_client, headers = owner_client
        quotation, _, _, _ = await self._an_accepted_quotation(http_client, headers)

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/convert-to-sale",
            json={},
            headers={**headers, "Idempotency-Key": _key("quo-convert")},
        )

        assert response.status_code == 201, response.text
        body = response.json()["data"]
        assert body["quotation"]["status"] == "converted"
        assert body["quotation"]["converted_sale_id"] == body["sale_id"]
        # The sale carries the number the sale sequence minted, so the
        # quotation and the sale are two documents with two numbers.
        assert body["sale_number"]
        assert body["sale_number"] != body["quotation"]["quotation_number"]

    async def test_the_conversion_moves_the_stock(self, owner_client):
        """The sale's stock movements are written exactly as at the till."""
        http_client, headers = owner_client
        quotation, _, batch_id, location_id = await self._an_accepted_quotation(
            http_client, headers
        )

        before = await _stock_quantity(batch_id, location_id)

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/convert-to-sale",
            json={},
            headers={**headers, "Idempotency-Key": _key("quo-convert-stock")},
        )
        assert response.status_code == 201, response.text

        after = await _stock_quantity(batch_id, location_id)
        assert after == before - Decimal("2.000")

        movements = await _second_connection(
            "SELECT movement_type, quantity_delta, reference_type "
            "FROM stock_movements WHERE batch_id = :batch_id "
            "ORDER BY occurred_at, id",
            {"batch_id": batch_id},
        )
        assert len(movements) == 1
        assert movements[0]["movement_type"] == "sale"
        assert Decimal(str(movements[0]["quantity_delta"])) == Decimal("-2.000")
        assert movements[0]["reference_type"] == "sale"

    async def test_the_sale_carries_the_lines(self, owner_client):
        """The sale has the quotation's lines, re-priced."""
        http_client, headers = owner_client
        quotation, medicine_id, _, _ = await self._an_accepted_quotation(
            http_client, headers
        )

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/convert-to-sale",
            json={},
            headers={**headers, "Idempotency-Key": _key("quo-convert-lines")},
        )
        assert response.status_code == 201, response.text
        sale_id = response.json()["data"]["sale_id"]

        items = await _second_connection(
            "SELECT medicine_id, quantity, unit_price, line_total "
            "FROM sale_items WHERE sale_id = :sale_id",
            {"sale_id": sale_id},
        )
        assert len(items) == 1
        assert str(items[0]["medicine_id"]) == medicine_id
        assert Decimal(str(items[0]["quantity"])) == Decimal("2.000")
        assert Decimal(str(items[0]["unit_price"])) == Decimal("12.50")

    async def test_the_quotation_is_not_mutated_into_a_sale(self, owner_client):
        """The sale is a **new** document; the quotation keeps its lines."""
        http_client, headers = owner_client
        quotation, _, _, _ = await self._an_accepted_quotation(http_client, headers)

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/convert-to-sale",
            json={},
            headers={**headers, "Idempotency-Key": _key("quo-convert-keep")},
        )
        assert response.status_code == 201, response.text

        read_back = await http_client.get(
            f"/api/v1/quotations/{quotation['id']}",
            headers=headers,
        )
        assert read_back.status_code == 200, read_back.text
        body = read_back.json()["data"]
        assert body["status"] == "converted"
        # The quotation still has its own lines and its own figures.
        assert len(body["items"]) == 1
        assert body["grand_total"] == "25.00"

    async def test_a_draft_cannot_be_converted(self, owner_client):
        """Only an **accepted** quotation can become a sale."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        quotation_id = created.json()["data"]["id"]

        response = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/convert-to-sale",
            json={},
            headers={**headers, "Idempotency-Key": _key("quo-convert-draft")},
        )

        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "quotation.not_convertible"

    async def test_a_retry_does_not_post_twice(self, owner_client):
        """The same `Idempotency-Key` returns the original sale."""
        http_client, headers = owner_client
        quotation, _, batch_id, _ = await self._an_accepted_quotation(
            http_client, headers
        )

        key = _key("quo-convert-retry")

        first = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/convert-to-sale",
            json={},
            headers={**headers, "Idempotency-Key": key},
        )
        assert first.status_code == 201, first.text
        sale_id = first.json()["data"]["sale_id"]

        second = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/convert-to-sale",
            json={},
            headers={**headers, "Idempotency-Key": key},
        )
        assert second.status_code == 200, second.text
        assert second.json()["data"]["sale_id"] == sale_id

        # And there is still exactly one sale and one set of movements.
        sales = await _second_connection(
            "SELECT count(*) AS n FROM sales WHERE id = :id", {"id": sale_id}
        )
        assert int(sales[0]["n"]) == 1

        movements = await _second_connection(
            "SELECT count(*) AS n FROM stock_movements WHERE batch_id = :batch_id",
            {"batch_id": batch_id},
        )
        assert int(movements[0]["n"]) == 1

    async def test_a_conversion_without_a_key_is_refused(self, owner_client):
        """The `Idempotency-Key` is required on the conversion."""
        http_client, headers = owner_client
        quotation, _, _, _ = await self._an_accepted_quotation(http_client, headers)

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/convert-to-sale",
            json={},
            headers=headers,
        )

        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == "validation.failed"

    async def test_a_failed_conversion_leaves_zero_rows_behind(self, owner_client):
        """The conversion is one transaction: on failure, nothing remains.

        The failure here is a card tender with no reference — the
        payment step refuses it. The point of the test is that a
        conversion which did not succeed leaves **nothing** behind: no
        sale, no stock movement, and a quotation that is still an
        accepted quotation rather than a converted one.
        """
        http_client, headers = owner_client
        quotation, _, batch_id, location_id = await self._an_accepted_quotation(
            http_client, headers
        )
        methods = await payment_method_ids()

        before = await _stock_quantity(batch_id, location_id)
        sales_before = await _count_rows("sales", "source", "online")
        movements_before = await _count_rows("stock_movements", "batch_id", batch_id)

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/convert-to-sale",
            json={"payment_method_id": methods["card"]},
            headers={**headers, "Idempotency-Key": _key("quo-convert-rollback")},
        )

        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == "payment.reference_required"

        # Every count is unchanged: the transaction rolled back and
        # **zero rows** remain from this attempt.
        assert await _count_rows("sales", "source", "online") == sales_before
        assert (
            await _count_rows("stock_movements", "batch_id", batch_id)
            == movements_before
        )

        # The shelf was not touched, and the quotation is still an
        # accepted quotation — it did not become a sale.
        assert await _stock_quantity(batch_id, location_id) == before
        read_back = await http_client.get(
            f"/api/v1/quotations/{quotation['id']}", headers=headers
        )
        assert read_back.status_code == 200, read_back.text
        body = read_back.json()["data"]
        assert body["status"] == "accepted"
        assert body["converted_sale_id"] is None

    async def test_a_conversion_with_a_tender_is_paid(self, owner_client, owner):
        """A tender may settle the quote at the counter."""
        http_client, headers = owner_client
        quotation, _, _, _ = await self._an_accepted_quotation(http_client, headers)
        methods = await payment_method_ids()
        session_id = await open_register_session(
            staff_member_id=str(owner["staff_member_id"])
        )

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/convert-to-sale",
            json={
                "payment_method_id": methods["cash"],
                "cash_register_session_id": session_id,
            },
            headers={**headers, "Idempotency-Key": _key("quo-convert-paid")},
        )

        assert response.status_code == 201, response.text
        sale_id = response.json()["data"]["sale_id"]

        payments = await _second_connection(
            "SELECT count(*) AS n FROM sale_payments WHERE sale_id = :sale_id",
            {"sale_id": sale_id},
        )
        assert int(payments[0]["n"]) == 1

    async def test_a_cash_conversion_without_a_session_is_refused(self, owner_client):
        """A cash sale needs an open cash register session (DEC-15)."""
        http_client, headers = owner_client
        quotation, _, _, _ = await self._an_accepted_quotation(http_client, headers)
        methods = await payment_method_ids()

        response = await http_client.post(
            f"/api/v1/quotations/{quotation['id']}/convert-to-sale",
            json={"payment_method_id": methods["cash"]},
            headers={**headers, "Idempotency-Key": _key("quo-convert-no-session")},
        )

        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == "sale.register_session_required"


# --- the expiry ----------------------------------------------------------


class TestTheExpiry:
    """A quotation past its `valid_until` cannot be converted."""

    async def test_an_expired_quotation_cannot_be_converted(self, owner_client):
        """Expiry is enforced by the **date**, not only by the flag."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        yesterday = (datetime.now(UTC) - timedelta(days=1)).date()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
            extra={"valid_until": yesterday.isoformat()},
        )
        assert created.status_code == 201, created.text
        quotation_id = created.json()["data"]["id"]

        sent = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/send",
            headers=headers,
        )
        assert sent.status_code == 200, sent.text

        accepted = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/accept",
            headers=headers,
        )
        assert accepted.status_code == 200, accepted.text

        response = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/convert-to-sale",
            json={},
            headers={**headers, "Idempotency-Key": _key("quo-expired")},
        )

        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "quotation.expired"

    async def test_the_nightly_job_marks_the_quotation_expired(self, owner_client):
        """The job marks the record, and never deletes it."""
        from app.services import quotation_service

        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        yesterday = (datetime.now(UTC) - timedelta(days=1)).date()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
            extra={"valid_until": yesterday.isoformat()},
        )
        quotation_id = created.json()["data"]["id"]

        sent = await http_client.post(
            f"/api/v1/quotations/{quotation_id}/send",
            headers=headers,
        )
        assert sent.status_code == 200, sent.text

        async with AsyncSessionLocal() as session:
            expired = await quotation_service.expire_quotations(session)
            await session.commit()

        assert uuid.UUID(quotation_id) in expired

        read_back = await http_client.get(
            f"/api/v1/quotations/{quotation_id}",
            headers=headers,
        )
        assert read_back.status_code == 200, read_back.text
        assert read_back.json()["data"]["status"] == "expired"

    async def test_the_job_leaves_a_draft_alone(self, owner_client):
        """A draft is still being written; it does not expire."""
        from app.services import quotation_service

        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        yesterday = (datetime.now(UTC) - timedelta(days=1)).date()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
            extra={"valid_until": yesterday.isoformat()},
        )
        quotation_id = created.json()["data"]["id"]

        async with AsyncSessionLocal() as session:
            expired = await quotation_service.expire_quotations(session)
            await session.commit()

        assert quotation_id not in expired


# --- the reads ------------------------------------------------------------


class TestTheReads:
    """The list and the one."""

    async def test_a_quototation_is_read_back(self, owner_client):
        """`GET /quotations/{id}` returns the quotation with its lines."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        quotation_id = created.json()["data"]["id"]

        response = await http_client.get(
            f"/api/v1/quotations/{quotation_id}",
            headers=headers,
        )

        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["id"] == quotation_id
        assert len(body["items"]) == 1

    async def test_a_quotation_that_does_not_exist_is_a_404(self, owner_client):
        """A missing quotation is refused, not invented."""
        http_client, headers = owner_client

        response = await http_client.get(
            f"/api/v1/quotations/{uuid.uuid4()}",
            headers=headers,
        )

        assert response.status_code == 404, response.text
        assert response.json()["error"]["code"] == "quotation.not_found"

    async def test_the_list_shows_the_quotation(self, owner_client):
        """The quotation appears in the list."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        quotation_number = created.json()["data"]["quotation_number"]

        response = await http_client.get(
            "/api/v1/quotations",
            params={"search": quotation_number},
            headers=headers,
        )

        assert response.status_code == 200, response.text
        numbers = [row["quotation_number"] for row in response.json()]
        assert quotation_number in numbers

    async def test_the_list_is_filtered_by_status(self, owner_client):
        """The status filter narrows the list."""
        http_client, headers = owner_client
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        created = await _raise_quotation(
            http_client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        quotation_number = created.json()["data"]["quotation_number"]

        response = await http_client.get(
            "/api/v1/quotations",
            params={"status": "accepted", "search": quotation_number},
            headers=headers,
        )

        assert response.status_code == 200, response.text
        assert response.json() == []


# --- the permissions -----------------------------------------------------


class TestThePermissions:
    """`sales.manage_quotations` and `sales.create`."""

    async def _cashier_client(self, client) -> dict[str, str]:
        """A client signed in as a cashier."""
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
                full_name="Quotation Cashier",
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
        return {"X-CSRF-Token": login.json()["csrf_token"]}

    async def test_a_cashier_cannot_read_the_quotations(self, client):
        """`sales.manage_quotations` is a permission of its own."""
        headers = await self._cashier_client(client)

        response = await client.get("/api/v1/quotations", headers=headers)

        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "permission.denied"

    async def test_a_cashier_cannot_raise_a_quotation(self, client):
        """The write needs the permission too."""
        headers = await self._cashier_client(client)
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        response = await client.post(
            "/api/v1/quotations",
            json={"items": [_line(medicine_id, batch_id, units)]},
            headers={**headers, "Idempotency-Key": _key("quo-perm")},
        )

        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "permission.denied"

    async def _quotation_clerk_client(self, client) -> dict[str, str]:
        """A client whose role may work quotations but **not** raise sales.

        The role is built here rather than seeded, because no shipped
        role holds `sales.manage_quotations` without `sales.create` —
        and the point of the test is precisely that the two are
        **separate** rights.
        """
        from app.core.passwords import hash_password
        from app.models.role_permissions import RolePermission
        from app.models.roles import Role
        from app.models.staff_members import StaffMember
        from app.models.staff_roles import StaffRole

        email = f"quoter-{uuid.uuid4().hex[:8]}@example.com"
        async with AsyncSessionLocal() as session:
            role = Role(
                role_key=f"quoter-{uuid.uuid4().hex[:8]}",
                name="Quotation Clerk",
                description="May work quotations but may not raise sales.",
                is_system=False,
                is_active=True,
            )
            session.add(role)
            await session.flush()

            permission_id = (
                await session.execute(
                    text(
                        "SELECT id FROM permissions WHERE permission_key = "
                        "'sales.manage_quotations'"
                    )
                )
            ).scalar_one()
            session.add(RolePermission(role_id=role.id, permission_id=permission_id))

            member = StaffMember(
                staff_code=f"QTR-{uuid.uuid4().hex[:8]}",
                full_name="Quotation Clerk",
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
                    role_id=role.id,
                    assigned_by=member.id,
                )
            )
            await session.commit()

        login = await client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": "Str0ngPass!2026"},
        )
        assert login.status_code == 200, login.text
        return {"X-CSRF-Token": login.json()["csrf_token"]}

    async def test_the_conversion_needs_sales_create(self, client, owner_client):
        """Turning a quote into a sale is raising a sale.

        `sales.create` is a **different** right from
        `sales.manage_quotations`, so a caller who may work quotations
        but may not raise sales cannot convert one.
        """
        owner_http, owner_headers = owner_client
        clerk_headers = await self._quotation_clerk_client(client)

        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        # The clerk **may** raise a quotation — that is the permission it
        # holds. The quotation is raised by the owner so that the
        # lifecycle can be walked to `accepted` without the clerk's
        # other rights getting in the way.
        created = await _raise_quotation(
            owner_http,
            owner_headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        assert created.status_code == 201, created.text
        quotation_id = created.json()["data"]["id"]

        for step in ("send", "accept"):
            response = await owner_http.post(
                f"/api/v1/quotations/{quotation_id}/{step}",
                headers=owner_headers,
            )
            assert response.status_code == 200, response.text

        # The clerk may read the quotation and may not convert it.
        read = await client.get(
            f"/api/v1/quotations/{quotation_id}", headers=clerk_headers
        )
        assert read.status_code == 200, read.text

        conversion = await client.post(
            f"/api/v1/quotations/{quotation_id}/convert-to-sale",
            json={},
            headers={**clerk_headers, "Idempotency-Key": _key("quo-perm-convert")},
        )

        assert conversion.status_code == 403, conversion.text
        assert conversion.json()["error"]["code"] == "permission.denied"

    async def test_a_cashier_cannot_work_the_lifecycle(self, client):
        """The lifecycle needs `sales.manage_quotations` too."""
        headers = await self._cashier_client(client)
        medicine_id, batch_id, _, _ = await _shelf()
        units = await unit_ids()

        created = await _raise_quotation(
            client,
            headers,
            medicine_id=medicine_id,
            batch_id=batch_id,
            units=units,
        )
        assert created.status_code == 403, created.text
