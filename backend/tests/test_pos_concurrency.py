"""The concurrency rules — two terminals, one shelf.

The rule under test (spec §5.7):

> Two terminals selling the last unit of a batch must not both succeed.
> The stock row is locked `SELECT ... FOR UPDATE` for the duration of the
> checkout, so the second terminal **waits** for the first to commit and
> then reads the quantity the first one left — not the quantity it read
> before the first committed.

These tests drive `sale_service.post_sale` on **two real sessions** in
two real transactions, because that is the only way to exercise the lock.
Two HTTP calls through one `AsyncClient` would share a session and prove
nothing.

The lock is a real row lock, so the test asserts on the **outcome** —
one sale, one refusal, and the stock left at zero — rather than on the
timing. A test that asserted "the second call blocked for N
milliseconds" would pass on a slow machine and fail on a fast one; the
outcome is the thing that matters.
"""

import asyncio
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
    unit_ids,
)

from app.core.errors import ApiError
from app.database.session import AsyncSessionLocal
from app.models.sales import Sale
from app.models.stock_levels import StockLevel
from app.schemas.sales import SaleCreateRequest, SaleItemInput, SalePaymentInput
from app.services import sale_service


async def _sale_request(
    medicine_id: str,
    *,
    quantity: str,
    batch_id: str | None = None,
    cash: str,
    actor_id: uuid.UUID,
) -> SaleCreateRequest:
    """A checkout body, with a cash tender and an open register session."""
    units = await unit_ids()
    methods = await payment_method_ids()

    return SaleCreateRequest(
        cash_register_session_id=uuid.UUID(
            await open_register_session(staff_member_id=str(actor_id))
        ),
        items=[
            SaleItemInput(
                medicine_id=uuid.UUID(medicine_id),
                batch_id=uuid.UUID(batch_id) if batch_id else None,
                quantity=quantity,
                unit_id=uuid.UUID(units["BOX"]),
                discount_percent="0.0000",
            )
        ],
        payments=[
            SalePaymentInput(payment_method_id=uuid.UUID(methods["cash"]), amount=cash)
        ],
    )


async def _post(session, request: SaleCreateRequest, actor_id: uuid.UUID, key: str):
    """Post a sale in this session, committing it."""
    sale, _already = await sale_service.post_sale(
        session,
        request,
        actor_id=actor_id,
        may_override=True,
        idempotency_key=key,
    )
    await session.commit()
    return sale


async def _sale_count() -> int:
    async with AsyncSessionLocal() as session:
        return (await session.execute(select(func.count(Sale.id)))).scalar_one()


async def _available(batch_id: str) -> Decimal:
    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(StockLevel).where(StockLevel.batch_id == uuid.UUID(batch_id))
            )
        ).scalar_one()
        return row.quantity_available


@pytest.mark.asyncio
async def test_two_terminals_cannot_both_sell_the_last_unit(owner) -> None:
    """The second terminal waits for the lock, then finds the stock gone.

    This is the whole point of the `FOR UPDATE` lock: without it, both
    terminals read the same available quantity, both pass the check, and
    both write — leaving the shelf negative.
    """
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    # Exactly one unit on the shelf.
    await seed_stock(batch_id, on_hand="1.000")

    actor_id = owner["staff_member_id"]
    key_a = str(uuid.uuid4())
    key_b = str(uuid.uuid4())
    request_a = await _sale_request(
        medicine_id,
        quantity="1.000",
        batch_id=batch_id,
        cash="12.50",
        actor_id=actor_id,
    )
    request_b = await _sale_request(
        medicine_id,
        quantity="1.000",
        batch_id=batch_id,
        cash="12.50",
        actor_id=actor_id,
    )

    before = await _sale_count()

    async def terminal(request: SaleCreateRequest, key: str):
        """One terminal's checkout, in its own session and transaction."""
        async with AsyncSessionLocal() as session:
            return await _post(session, request, actor_id, key)

    # The two checkouts run **concurrently**: the second must block on the
    # row lock until the first has committed.
    results = await asyncio.gather(
        terminal(request_a, key_a), terminal(request_b, key_b), return_exceptions=True
    )

    succeeded = [r for r in results if not isinstance(r, BaseException)]
    refused = [r for r in results if isinstance(r, ApiError)]

    assert len(succeeded) == 1, f"exactly one terminal may succeed: {results}"
    assert len(refused) == 1, f"exactly one terminal must be refused: {results}"

    # The refusal is a shortage, not a crash.
    assert refused[0].code == "stock.insufficient", refused[0].code

    # One sale was written, and the shelf is empty — not negative.
    assert await _sale_count() == before + 1
    assert await _available(batch_id) == Decimal("0.000")


@pytest.mark.asyncio
async def test_a_terminal_that_waits_for_the_lock_sees_the_new_quantity(owner) -> None:
    """The waiting terminal reads the committed quantity, not its own snapshot.

    The second terminal's `SELECT ... FOR UPDATE` returns the row **after**
    the first transaction committed, so the quantity it checks is the one
    the first terminal left behind. A stale snapshot would let it through.
    """
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    # Three units, and two terminals each want two.
    await seed_stock(batch_id, on_hand="3.000")

    actor_id = owner["staff_member_id"]
    key_a = str(uuid.uuid4())
    key_b = str(uuid.uuid4())
    request_a = await _sale_request(
        medicine_id,
        quantity="2.000",
        batch_id=batch_id,
        cash="25.00",
        actor_id=actor_id,
    )
    request_b = await _sale_request(
        medicine_id,
        quantity="2.000",
        batch_id=batch_id,
        cash="25.00",
        actor_id=actor_id,
    )

    before = await _sale_count()

    async def terminal(request: SaleCreateRequest, key: str):
        async with AsyncSessionLocal() as session:
            return await _post(session, request, actor_id, key)

    results = await asyncio.gather(
        terminal(request_a, key_a), terminal(request_b, key_b), return_exceptions=True
    )

    succeeded = [r for r in results if not isinstance(r, BaseException)]
    refused = [r for r in results if isinstance(r, ApiError)]

    assert len(succeeded) == 1, f"exactly one terminal may succeed: {results}"
    assert len(refused) == 1, f"exactly one terminal must be refused: {results}"
    assert refused[0].code == "stock.insufficient"

    # One sale, and the one unit that was left.
    assert await _sale_count() == before + 1
    assert await _available(batch_id) == Decimal("1.000")


@pytest.mark.asyncio
async def test_two_terminals_can_both_sell_when_there_is_enough_stock(owner) -> None:
    """The lock serialises the checkouts; it does not refuse them.

    A lock that is too coarse would turn a busy till into a queue of
    failures. With stock to spare, both checkouts succeed — one after
    the other.
    """
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100.000")

    actor_id = owner["staff_member_id"]
    key_a = str(uuid.uuid4())
    key_b = str(uuid.uuid4())
    request_a = await _sale_request(
        medicine_id,
        quantity="10.000",
        batch_id=batch_id,
        cash="125.00",
        actor_id=actor_id,
    )
    request_b = await _sale_request(
        medicine_id,
        quantity="10.000",
        batch_id=batch_id,
        cash="125.00",
        actor_id=actor_id,
    )

    before = await _sale_count()

    async def terminal(request: SaleCreateRequest, key: str):
        async with AsyncSessionLocal() as session:
            return await _post(session, request, actor_id, key)

    results = await asyncio.gather(
        terminal(request_a, key_a), terminal(request_b, key_b), return_exceptions=True
    )

    failures = [r for r in results if isinstance(r, BaseException)]
    assert not failures, f"both terminals should succeed: {failures}"

    assert await _sale_count() == before + 2
    assert await _available(batch_id) == Decimal("80.000")


@pytest.mark.asyncio
async def test_two_terminals_selling_different_batches_do_not_block_each_other(
    owner,
) -> None:
    """The lock is per stock row, so unrelated sales do not serialise.

    Two terminals selling two different medicines are two different
    `stock_levels` rows. The lock is taken on the rows the sale touches,
    in a deterministic order, so the two checkouts never deadlock.
    """
    medicine_a = await seed_medicine(selling_price="12.50")
    medicine_b = await seed_medicine(selling_price="20.00")
    batch_a = await seed_batch(medicine_a)
    batch_b = await seed_batch(medicine_b)
    await seed_stock(batch_a, on_hand="100.000")
    await seed_stock(batch_b, on_hand="100.000")

    actor_id = owner["staff_member_id"]
    key_a = str(uuid.uuid4())
    key_b = str(uuid.uuid4())
    request_a = await _sale_request(
        medicine_a,
        quantity="10.000",
        batch_id=batch_a,
        cash="125.00",
        actor_id=actor_id,
    )
    request_b = await _sale_request(
        medicine_b,
        quantity="10.000",
        batch_id=batch_b,
        cash="200.00",
        actor_id=actor_id,
    )

    before = await _sale_count()

    async def terminal(request: SaleCreateRequest, key: str):
        async with AsyncSessionLocal() as session:
            return await _post(session, request, actor_id, key)

    results = await asyncio.gather(
        terminal(request_a, key_a), terminal(request_b, key_b), return_exceptions=True
    )

    failures = [r for r in results if isinstance(r, BaseException)]
    assert not failures, f"both terminals should succeed: {failures}"

    assert await _sale_count() == before + 2
    assert await _available(batch_a) == Decimal("90.000")
    assert await _available(batch_b) == Decimal("90.000")


@pytest.mark.asyncio
async def test_a_refused_concurrent_checkout_writes_nothing(owner) -> None:
    """The losing terminal rolls back completely.

    A refusal must leave no partial sale behind — no sale row, no line,
    no movement — because the whole checkout is one transaction
    (spec §5.7).
    """
    from app.models.sale_items import SaleItem
    from app.models.stock_movements import StockMovement

    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="1.000")

    actor_id = owner["staff_member_id"]
    key_a = str(uuid.uuid4())
    key_b = str(uuid.uuid4())
    request_a = await _sale_request(
        medicine_id,
        quantity="1.000",
        batch_id=batch_id,
        cash="12.50",
        actor_id=actor_id,
    )
    request_b = await _sale_request(
        medicine_id,
        quantity="1.000",
        batch_id=batch_id,
        cash="12.50",
        actor_id=actor_id,
    )

    async def _count(table) -> int:
        async with AsyncSessionLocal() as session:
            return (await session.execute(select(func.count()))).scalar_one()

    async def _rows(model) -> int:
        async with AsyncSessionLocal() as session:
            return (await session.execute(select(func.count(model.id)))).scalar_one()

    items_before = await _rows(SaleItem)
    movements_before = await _rows(StockMovement)

    async def terminal(request: SaleCreateRequest, key: str):
        async with AsyncSessionLocal() as session:
            return await _post(session, request, actor_id, key)

    results = await asyncio.gather(
        terminal(request_a, key_a), terminal(request_b, key_b), return_exceptions=True
    )

    refused = [r for r in results if isinstance(r, ApiError)]
    assert len(refused) == 1

    # The refused terminal wrote one sale's worth of rows at most — and
    # because it rolled back, it wrote **none**.
    assert await _rows(SaleItem) == items_before + 1
    assert await _rows(StockMovement) == movements_before + 1
