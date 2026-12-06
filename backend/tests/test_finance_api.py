"""The Finance group — the drawer, the expenses, the income and the ledger.

The rules under test, all from api-contracts §9 and the Phase 7 decisions:

- **One open session per register** (DEC-15). A second open attempt is
  `409 register.session_already_open`.
- **The close is computed, never accepted.** The client sends what it
  counted; the server computes what the drawer should have held from the
  session's own cash movements and reports the variance. A client that
  could assert the expected figure could assert the variance away.
- **A cash expense needs an open drawer.** Cash that left the shop but
  was not recorded against a drawer cannot be reconciled by anyone.
- **Money that has been recorded is not rewritten.** A posted expense's
  amount is not editable; a mistake is a cancellation, and a cancellation
  **keeps the row** and writes a reversing movement and a reversing
  ledger row.
- **`Idempotency-Key` makes a retry return the original expense.**
- The category and source vocabularies are **closed** — an unknown value
  is a `422`, not a mystery in the ledger.
- The financial ledger is a **register over** the source records, and its
  code is `TXN-` — the customer ledger's `CTX-` is a different series.
"""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select
from tests.finance_fixtures import (
    owner_id,
    payment_method_ids,
    seed_cash_register,
    today,
)

from app.database.session import AsyncSessionLocal
from app.models.cash_movements import CashMovement
from app.models.expenses import Expense
from app.models.financial_transactions import FinancialTransaction
from app.models.income_entries import IncomeEntry


def _headers(headers: dict[str, str], key: str | None = None) -> dict[str, str]:
    """The write headers, with an idempotency key."""
    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = key or str(uuid.uuid4())
    return request_headers


# --- register sessions --------------------------------------------------------


@pytest.mark.asyncio
async def test_a_session_opens_with_an_opening_float(owner_client) -> None:
    """Opening a session writes the float as a cash movement."""
    client, headers = owner_client
    register_id = await seed_cash_register()

    response = await client.post(
        "/api/v1/cash-register-sessions",
        json={"cash_register_id": str(register_id), "opening_float": "500.00"},
        headers=headers,
    )

    assert response.status_code == 201, response.text
    data = response.json()["data"]

    assert data["status"] == "open"
    assert data["opening_float"] == "500.00"
    # The float is a cash movement, so the drawer **already holds** it.
    # `expected_cash` is computed from the movements, not stored.
    assert data["expected_cash"] == "500.00"
    assert data["variance_amount"] == "0.00"

    async with AsyncSessionLocal() as session:
        movements = (
            (
                await session.execute(
                    select(CashMovement).where(
                        CashMovement.cash_register_session_id == uuid.UUID(data["id"])
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(movements) == 1
        assert movements[0].movement_type == "opening_float"
        assert movements[0].amount == 500


@pytest.mark.asyncio
async def test_a_second_open_session_is_refused(owner_client) -> None:
    """**One open session per register** (DEC-15)."""
    client, headers = owner_client
    register_id = await seed_cash_register()

    body = {"cash_register_id": str(register_id), "opening_float": "500.00"}
    first = await client.post(
        "/api/v1/cash-register-sessions", json=body, headers=headers
    )
    assert first.status_code == 201, first.text

    second = await client.post(
        "/api/v1/cash-register-sessions", json=body, headers=headers
    )

    assert second.status_code == 409
    assert second.json()["error"]["code"] == "register.session_already_open"


@pytest.mark.asyncio
async def test_the_close_computes_the_expected_cash_and_the_variance(
    owner_client,
) -> None:
    """The server computes the variance; the client only counts.

    The manual example: a drawer opened with a float of `500.00`, one
    cash expense of `120.00` taken out of it, and the cashier counting
    `370.00` at the end. The drawer **should** hold `500.00 - 120.00 =
    380.00`. The cashier counted `370.00`, so the drawer is **short by
    10.00** — a negative variance.
    """
    client, headers = owner_client
    register_id = await seed_cash_register()
    methods = await payment_method_ids()

    opened = await client.post(
        "/api/v1/cash-register-sessions",
        json={"cash_register_id": str(register_id), "opening_float": "500.00"},
        headers=headers,
    )
    assert opened.status_code == 201, opened.text
    session_id = opened.json()["data"]["id"]

    expense = await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            "category": "supplies",
            "description": "Cleaning supplies",
            "payment_method_id": str(methods["cash"]),
            "amount": "120.00",
            "cash_register_session_id": session_id,
        },
        headers=_headers(headers),
    )
    assert expense.status_code == 201, expense.text

    closed = await client.post(
        f"/api/v1/cash-register-sessions/{session_id}/close",
        json={"closing_counted": "370.00"},
        headers=headers,
    )

    assert closed.status_code == 200, closed.text
    data = closed.json()["data"]

    assert data["status"] == "closed"
    assert data["expected_cash"] == "380.00"
    assert data["closing_counted"] == "370.00"
    assert data["variance_amount"] == "-10.00"


@pytest.mark.asyncio
async def test_a_surplus_variance_is_positive(owner_client) -> None:
    """A surplus is positive; a short is negative."""
    client, headers = owner_client
    register_id = await seed_cash_register()

    opened = await client.post(
        "/api/v1/cash-register-sessions",
        json={"cash_register_id": str(register_id), "opening_float": "500.00"},
        headers=headers,
    )
    session_id = opened.json()["data"]["id"]

    closed = await client.post(
        f"/api/v1/cash-register-sessions/{session_id}/close",
        json={"closing_counted": "525.50"},
        headers=headers,
    )

    assert closed.status_code == 200, closed.text
    assert closed.json()["data"]["variance_amount"] == "25.50"


@pytest.mark.asyncio
async def test_a_closed_session_cannot_be_closed_again(owner_client) -> None:
    """Closing twice is `409 register.session_already_closed`."""
    client, headers = owner_client
    register_id = await seed_cash_register()

    opened = await client.post(
        "/api/v1/cash-register-sessions",
        json={"cash_register_id": str(register_id), "opening_float": "100.00"},
        headers=headers,
    )
    session_id = opened.json()["data"]["id"]

    first = await client.post(
        f"/api/v1/cash-register-sessions/{session_id}/close",
        json={"closing_counted": "100.00"},
        headers=headers,
    )
    assert first.status_code == 200, first.text

    second = await client.post(
        f"/api/v1/cash-register-sessions/{session_id}/close",
        json={"closing_counted": "100.00"},
        headers=headers,
    )

    assert second.status_code == 409
    assert second.json()["error"]["code"] == "register.session_already_closed"


@pytest.mark.asyncio
async def test_a_session_is_reviewed_after_it_is_closed(owner_client) -> None:
    """A `reviewed` state follows `closed`."""
    client, headers = owner_client
    register_id = await seed_cash_register()

    opened = await client.post(
        "/api/v1/cash-register-sessions",
        json={"cash_register_id": str(register_id), "opening_float": "100.00"},
        headers=headers,
    )
    session_id = opened.json()["data"]["id"]

    closed = await client.post(
        f"/api/v1/cash-register-sessions/{session_id}/close",
        json={"closing_counted": "95.00", "variance_note": "Five short"},
        headers=headers,
    )
    assert closed.status_code == 200, closed.text

    reviewed = await client.post(
        f"/api/v1/cash-register-sessions/{session_id}/review",
        json={"note": "Counted again with the supervisor"},
        headers=headers,
    )

    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["data"]["status"] == "reviewed"


@pytest.mark.asyncio
async def test_an_open_session_cannot_be_reviewed(owner_client) -> None:
    """There is no variance to review while the drawer is still open."""
    client, headers = owner_client
    register_id = await seed_cash_register()

    opened = await client.post(
        "/api/v1/cash-register-sessions",
        json={"cash_register_id": str(register_id), "opening_float": "100.00"},
        headers=headers,
    )
    session_id = opened.json()["data"]["id"]

    reviewed = await client.post(
        f"/api/v1/cash-register-sessions/{session_id}/review",
        json={},
        headers=headers,
    )

    assert reviewed.status_code == 422
    assert reviewed.json()["error"]["code"] == "register.session_not_open"


# --- expenses -----------------------------------------------------------------


@pytest.mark.asyncio
async def test_an_expense_is_recorded_with_a_number_and_a_ledger_row(
    owner_client,
) -> None:
    """An expense gets a server-minted number and a ledger row."""
    client, headers = owner_client
    methods = await payment_method_ids()

    response = await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            "category": "rent",
            "description": "Shop rent for the month",
            "payment_method_id": str(methods["mobile_banking"]),
            "amount": "15000.00",
            "vendor_name": "The Landlord",
        },
        headers=_headers(headers),
    )

    assert response.status_code == 201, response.text
    data = response.json()["data"]

    assert data["expense_number"].startswith("EXP-")
    assert data["category"] == "rent"
    assert data["amount"] == "15000.00"
    assert data["status"] == "posted"

    async with AsyncSessionLocal() as session:
        ledger = (
            (
                await session.execute(
                    select(FinancialTransaction).where(
                        FinancialTransaction.source_type == "expense",
                        FinancialTransaction.source_id == uuid.UUID(data["id"]),
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(ledger) == 1
        assert ledger[0].transaction_code.startswith("TXN-")
        assert ledger[0].direction == "out"
        assert ledger[0].amount == 15000


@pytest.mark.asyncio
async def test_a_cash_expense_needs_an_open_drawer(owner_client) -> None:
    """Cash that left the shop must be recorded against a drawer."""
    client, headers = owner_client
    methods = await payment_method_ids()

    response = await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            "category": "transport",
            "description": "Delivery rickshaw fare",
            "payment_method_id": str(methods["cash"]),
            "amount": "80.00",
        },
        headers=_headers(headers),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "sale.register_session_required"


@pytest.mark.asyncio
async def test_a_cash_expense_writes_a_cash_movement(owner_client) -> None:
    """A cash expense also moves the drawer."""
    client, headers = owner_client
    register_id = await seed_cash_register()
    methods = await payment_method_ids()

    opened = await client.post(
        "/api/v1/cash-register-sessions",
        json={"cash_register_id": str(register_id), "opening_float": "500.00"},
        headers=headers,
    )
    session_id = opened.json()["data"]["id"]

    response = await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            "category": "transport",
            "description": "Delivery rickshaw fare",
            "payment_method_id": str(methods["cash"]),
            "amount": "80.00",
            "cash_register_session_id": session_id,
        },
        headers=_headers(headers),
    )
    assert response.status_code == 201, response.text

    async with AsyncSessionLocal() as session:
        movements = (
            (
                await session.execute(
                    select(CashMovement).where(
                        CashMovement.cash_register_session_id == uuid.UUID(session_id),
                        CashMovement.movement_type == "expense",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(movements) == 1
        assert movements[0].amount == -80


@pytest.mark.asyncio
async def test_an_unknown_expense_category_is_refused(owner_client) -> None:
    """The category vocabulary is closed."""
    client, headers = owner_client
    methods = await payment_method_ids()

    response = await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            # `insurance` is not in the vocabulary — the frontend's old
            # placeholder used it, and the server refuses it.
            "category": "insurance",
            "description": "Fire insurance",
            "payment_method_id": str(methods["mobile_banking"]),
            "amount": "5000.00",
        },
        headers=_headers(headers),
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_a_retried_expense_is_not_recorded_twice(owner_client) -> None:
    """`Idempotency-Key` makes a retry return the original expense."""
    client, headers = owner_client
    methods = await payment_method_ids()

    body = {
        "expense_date": today().isoformat(),
        "category": "utilities",
        "description": "Electricity bill",
        "payment_method_id": str(methods["mobile_banking"]),
        "amount": "1250.00",
    }
    key = str(uuid.uuid4())

    first = await client.post(
        "/api/v1/expenses", json=body, headers=_headers(headers, key)
    )
    assert first.status_code == 201, first.text

    second = await client.post(
        "/api/v1/expenses", json=body, headers=_headers(headers, key)
    )
    assert second.status_code == 200, second.text
    assert second.json()["data"]["id"] == first.json()["data"]["id"]

    async with AsyncSessionLocal() as session:
        # Counted by the key, not globally: the API writes commit for
        # real, so other tests' expenses are in the table too.
        total = (
            await session.execute(
                select(func.count(Expense.id)).where(Expense.idempotency_key == key)
            )
        ).scalar_one()
        assert total == 1


@pytest.mark.asyncio
async def test_a_posted_expenses_amount_cannot_be_edited(owner_client) -> None:
    """Money that has been recorded is corrected by cancelling."""
    client, headers = owner_client
    methods = await payment_method_ids()

    created = await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            "category": "salary",
            "description": "Assistant's salary",
            "payment_method_id": str(methods["mobile_banking"]),
            "amount": "9000.00",
        },
        headers=_headers(headers),
    )
    assert created.status_code == 201, created.text
    expense_id = created.json()["data"]["id"]

    patched = await client.patch(
        f"/api/v1/expenses/{expense_id}",
        json={"amount": "12000.00"},
        headers=headers,
    )

    assert patched.status_code == 422

    async with AsyncSessionLocal() as session:
        expense = (
            await session.execute(
                select(Expense).where(Expense.id == uuid.UUID(expense_id))
            )
        ).scalar_one()
        assert expense.amount == 9000


@pytest.mark.asyncio
async def test_cancelling_an_expense_keeps_the_row_and_reverses_it(
    owner_client,
) -> None:
    """A cancellation is visible in the ledger, not a deletion."""
    client, headers = owner_client
    register_id = await seed_cash_register()
    methods = await payment_method_ids()

    opened = await client.post(
        "/api/v1/cash-register-sessions",
        json={"cash_register_id": str(register_id), "opening_float": "500.00"},
        headers=headers,
    )
    session_id = opened.json()["data"]["id"]

    created = await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            "category": "maintenance",
            "description": "Fridge repair",
            "payment_method_id": str(methods["cash"]),
            "amount": "200.00",
            "cash_register_session_id": session_id,
        },
        headers=_headers(headers),
    )
    assert created.status_code == 201, created.text
    expense_id = created.json()["data"]["id"]

    cancelled = await client.post(
        f"/api/v1/expenses/{expense_id}/cancel",
        json={"reason": "Billed to the landlord instead"},
        headers=headers,
    )

    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["data"]["status"] == "cancelled"

    async with AsyncSessionLocal() as session:
        expense = (
            await session.execute(
                select(Expense).where(Expense.id == uuid.UUID(expense_id))
            )
        ).scalar_one()
        assert expense is not None
        assert expense.status == "cancelled"

        # The drawer's movements now net to zero: the expense and its
        # reversal.
        movements = (
            (
                await session.execute(
                    select(CashMovement).where(
                        CashMovement.cash_register_session_id == uuid.UUID(session_id)
                    )
                )
            )
            .scalars()
            .all()
        )
        total = sum(m.amount for m in movements)
        assert total == 500


# --- income -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_an_income_entry_is_recorded_with_a_number(owner_client) -> None:
    """An income entry gets a server-minted number."""
    client, headers = owner_client

    response = await client.post(
        "/api/v1/income",
        json={
            "income_date": today().isoformat(),
            "source": "services",
            "description": "Blood pressure check",
            "amount": "200.00",
        },
        headers=_headers(headers),
    )

    assert response.status_code == 201, response.text
    data = response.json()["data"]

    assert data["income_number"].startswith("INC-")
    assert data["source"] == "services"
    assert data["amount"] == "200.00"


@pytest.mark.asyncio
async def test_an_unknown_income_source_is_refused(owner_client) -> None:
    """The source vocabulary is closed."""
    client, headers = owner_client

    response = await client.post(
        "/api/v1/income",
        json={
            "income_date": today().isoformat(),
            "source": "grant",
            "description": "A government grant",
            "amount": "50000.00",
        },
        headers=_headers(headers),
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_a_retried_income_entry_is_not_recorded_twice(owner_client) -> None:
    """`Idempotency-Key` makes a retry return the original entry."""
    client, headers = owner_client

    body = {
        "income_date": today().isoformat(),
        "source": "refunds",
        "description": "Refund from a supplier",
        "amount": "450.00",
    }
    key = str(uuid.uuid4())

    first = await client.post(
        "/api/v1/income", json=body, headers=_headers(headers, key)
    )
    assert first.status_code == 201, first.text

    second = await client.post(
        "/api/v1/income", json=body, headers=_headers(headers, key)
    )
    assert second.status_code == 200, second.text

    async with AsyncSessionLocal() as session:
        # Counted by the key, not globally: the API writes commit for
        # real, so other tests' entries are in the table too.
        total = (
            await session.execute(
                select(func.count(IncomeEntry.id)).where(
                    IncomeEntry.idempotency_key == key
                )
            )
        ).scalar_one()
        assert total == 1


@pytest.mark.asyncio
async def test_a_cash_income_entry_writes_a_deposit_movement(owner_client) -> None:
    """Cash that arrives is in the drawer."""
    client, headers = owner_client
    register_id = await seed_cash_register()
    methods = await payment_method_ids()

    opened = await client.post(
        "/api/v1/cash-register-sessions",
        json={"cash_register_id": str(register_id), "opening_float": "100.00"},
        headers=headers,
    )
    session_id = opened.json()["data"]["id"]

    response = await client.post(
        "/api/v1/income",
        json={
            "income_date": today().isoformat(),
            "source": "other",
            "description": "Owner cash injection",
            "amount": "250.00",
            "payment_method_id": str(methods["cash"]),
            "cash_register_session_id": session_id,
        },
        headers=_headers(headers),
    )
    assert response.status_code == 201, response.text

    async with AsyncSessionLocal() as session:
        movements = (
            (
                await session.execute(
                    select(CashMovement).where(
                        CashMovement.cash_register_session_id == uuid.UUID(session_id),
                        CashMovement.movement_type == "deposit",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(movements) == 1
        assert movements[0].amount == 250


# --- the financial ledger -----------------------------------------------------


@pytest.mark.asyncio
async def test_the_ledger_is_a_register_over_the_source_records(
    owner_client,
) -> None:
    """Every ledger row points back at the document that carries the money."""
    client, headers = owner_client
    methods = await payment_method_ids()

    created = await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            "category": "other",
            "description": "A small expense",
            "payment_method_id": str(methods["mobile_banking"]),
            "amount": "60.00",
        },
        headers=_headers(headers),
    )
    assert created.status_code == 201, created.text
    expense_id = created.json()["data"]["id"]

    response = await client.get(
        "/api/v1/transactions",
        params={"source_type": "expense"},
    )

    assert response.status_code == 200, response.text
    rows = response.json()["data"]
    # Scoped to this expense's own id: the API writes commit for real, so
    # other tests' ledger rows are in the table too.
    rows = [row for row in rows if row["source_id"] == expense_id]
    assert len(rows) == 1

    row = rows[0]
    assert row["source_type"] == "expense"
    assert row["source_id"] == expense_id
    assert row["transaction_code"].startswith("TXN-")
    assert row["direction"] == "out"
    assert row["amount"] == "60.00"


@pytest.mark.asyncio
async def test_the_ledger_code_is_txn_not_ctx(owner_client) -> None:
    """The financial ledger uses `TXN-`; the customer ledger uses `CTX-`."""
    client, headers = owner_client

    await client.post(
        "/api/v1/income",
        json={
            "income_date": today().isoformat(),
            "source": "other",
            "description": "Something",
            "amount": "10.00",
        },
        headers=_headers(headers),
    )

    response = await client.get("/api/v1/transactions")

    assert response.status_code == 200, response.text
    for row in response.json()["data"]:
        assert row["transaction_code"].startswith("TXN-")
        assert not row["transaction_code"].startswith("CTX-")


@pytest.mark.asyncio
async def test_the_ledger_records_the_expense_and_its_reversal(
    owner_client,
) -> None:
    """A cancellation writes a reversing ledger row."""
    client, headers = owner_client
    methods = await payment_method_ids()

    created = await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            "category": "other",
            "description": "A mistake",
            "payment_method_id": str(methods["mobile_banking"]),
            "amount": "30.00",
        },
        headers=_headers(headers),
    )
    expense_id = created.json()["data"]["id"]

    await client.post(
        f"/api/v1/expenses/{expense_id}/cancel",
        json={"reason": "Wrong expense"},
        headers=headers,
    )

    response = await client.get(
        "/api/v1/transactions", params={"source_type": "expense"}
    )

    rows = response.json()["data"]
    # Scoped to this expense's own id: the API writes commit for real, so
    # other tests' ledger rows are in the table too.
    rows = [row for row in rows if row["source_id"] == expense_id]
    # The original `out` row and the reversing `in` row.
    assert len(rows) == 2
    directions = sorted(row["direction"] for row in rows)
    assert directions == ["in", "out"]


@pytest.mark.asyncio
async def test_the_ledger_cannot_be_written_through_the_api(owner_client) -> None:
    """The ledger is written by the system, never by the client."""
    client, headers = owner_client

    response = await client.post(
        "/api/v1/transactions",
        json={
            "transaction_type": "adjustment",
            "direction": "in",
            "amount": "1000.00",
            "source_type": "expense",
            "source_id": str(uuid.uuid4()),
        },
        headers=headers,
    )

    assert response.status_code == 405


# --- listing and filtering ----------------------------------------------------


@pytest.mark.asyncio
async def test_expenses_can_be_filtered_by_category_and_window(
    owner_client,
) -> None:
    """The expense list filters by category and by business date."""
    client, headers = owner_client
    methods = await payment_method_ids()

    await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            "category": "maintenance",
            "description": "Monthly equipment maintenance",
            "payment_method_id": str(methods["mobile_banking"]),
            "amount": "1000.00",
        },
        headers=_headers(headers),
    )
    await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": (today() - timedelta(days=40)).isoformat(),
            "category": "utilities",
            "description": "Old electricity bill",
            "payment_method_id": str(methods["mobile_banking"]),
            "amount": "500.00",
        },
        headers=_headers(headers),
    )

    # The counts are scoped to this test's own two rows: the API writes
    # commit for real, so other tests' expenses are in the table too.
    by_category = await client.get(
        "/api/v1/expenses", params={"category": "maintenance"}
    )
    assert by_category.status_code == 200, by_category.text
    assert "Monthly equipment maintenance" in [
        row["description"] for row in by_category.json()["data"]
    ]

    in_window = await client.get(
        "/api/v1/expenses",
        params={
            "date_from": (today() - timedelta(days=5)).isoformat(),
            "date_to": today().isoformat(),
        },
    )
    assert in_window.status_code == 200, in_window.text
    # The old bill is outside the window; the maintenance is inside it.
    descriptions = [row["description"] for row in in_window.json()["data"]]
    assert "Monthly equipment maintenance" in descriptions
    assert "Old electricity bill" not in descriptions


@pytest.mark.asyncio
async def test_the_cash_movement_list_separates_expense_from_withdrawal(
    owner_client,
) -> None:
    """`expense` and `withdrawal` are different acts (F-66)."""
    client, headers = owner_client
    register_id = await seed_cash_register()
    methods = await payment_method_ids()

    opened = await client.post(
        "/api/v1/cash-register-sessions",
        json={"cash_register_id": str(register_id), "opening_float": "500.00"},
        headers=headers,
    )
    session_id = opened.json()["data"]["id"]

    await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            "category": "supplies",
            "description": "Supplies",
            "payment_method_id": str(methods["cash"]),
            "amount": "50.00",
            "cash_register_session_id": session_id,
        },
        headers=_headers(headers),
    )

    expenses = await client.get(
        "/api/v1/cash-movements", params={"movement_type": "expense"}
    )
    withdrawals = await client.get(
        "/api/v1/cash-movements", params={"movement_type": "withdrawal"}
    )

    assert expenses.status_code == 200, expenses.text
    # Scoped to this test's own drawer: the API writes commit for real, so
    # other tests' movements are in the table too.
    own = [
        row
        for row in expenses.json()["data"]
        if row["cash_register_session_id"] == session_id
    ]
    assert len(own) == 1
    assert own[0]["movement_type"] == "expense"
    assert own[0]["amount"] == "-50.00"
    assert withdrawals.status_code == 200, withdrawals.text
    assert [
        row
        for row in withdrawals.json()["data"]
        if row["cash_register_session_id"] == session_id
    ] == []


@pytest.mark.asyncio
async def test_a_write_without_an_idempotency_key_is_refused(owner_client) -> None:
    """A missing key is a validation failure, not a silent write."""
    client, headers = owner_client
    methods = await payment_method_ids()

    response = await client.post(
        "/api/v1/expenses",
        json={
            "expense_date": today().isoformat(),
            "category": "other",
            "description": "No key",
            "payment_method_id": str(methods["mobile_banking"]),
            "amount": "10.00",
        },
        headers=headers,
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_the_owner_can_read_the_ledger(owner_client) -> None:
    """The owner holds every permission, so the ledger is readable."""
    client, _headers = owner_client

    response = await client.get("/api/v1/transactions")

    assert response.status_code == 200, response.text
    assert "data" in response.json()
    assert "meta" in response.json()
    _ = await owner_id()
