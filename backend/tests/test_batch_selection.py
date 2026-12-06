"""The FEFO batch selection — which batch a line is sold from.

FEFO is the default (spec §5.3): adding a medicine selects the
**earliest-expiry** sellable batch with stock available. If the requested
quantity exceeds that batch, the line is **split across batches**, in
expiry order, so the shelf that expires first is sold first.

Three batches are **never sold and never offered**: expired, quarantined
and recalled. That is not a policy the UI enforces — it is the selection
query itself, so there is no path by which one of them reaches a cart.

A **manual override** is permitted only for the roles that hold the
override permission (DEC-5), it needs a written reason, and it is
audited. The override selects between **sellable** batches only: an
expired, quarantined or recalled batch is not overridable by anyone.
"""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select
from tests.pos_fixtures import (
    default_location_id,
    seed_batch,
    seed_medicine,
    seed_stock,
)

from app.database.session import AsyncSessionLocal
from app.models.locations import Location
from app.services import batch_selection_service


async def _location_id() -> uuid.UUID:
    return uuid.UUID(await default_location_id())


def _codes(selection) -> list[str]:
    """The problem codes on a selection."""
    return [problem["code"] for problem in selection.problems]


# --- the sellable list --------------------------------------------------------


@pytest.mark.asyncio
async def test_the_sellable_batches_are_in_expiry_order() -> None:
    """The batch picker shows the shelf that expires first at the top."""
    medicine_id = await seed_medicine()
    late = await seed_batch(medicine_id, expiry_in_days=300)
    early = await seed_batch(medicine_id, expiry_in_days=30)
    middle = await seed_batch(medicine_id, expiry_in_days=120)

    for batch_id in (late, early, middle):
        await seed_stock(batch_id, on_hand="100")

    async with AsyncSessionLocal() as session:
        options = await batch_selection_service.list_sellable_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
        )

    assert [option.batch_id for option in options] == [
        uuid.UUID(early),
        uuid.UUID(middle),
        uuid.UUID(late),
    ]

    # Only the first is the server's choice.
    assert [option.is_fefo for option in options] == [True, False, False]


@pytest.mark.asyncio
async def test_an_expired_batch_is_never_offered() -> None:
    """An expired batch cannot be picked, even by accident."""
    medicine_id = await seed_medicine()
    expired = await seed_batch(medicine_id, expiry_in_days=-1)
    await seed_stock(expired, on_hand="100")

    async with AsyncSessionLocal() as session:
        options = await batch_selection_service.list_sellable_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
        )

    assert options == []


@pytest.mark.asyncio
async def test_a_quarantined_or_recalled_batch_is_never_offered() -> None:
    """Neither is a batch that is on hold or recalled."""
    medicine_id = await seed_medicine()
    quarantined = await seed_batch(medicine_id, status="quarantined")
    recalled = await seed_batch(medicine_id, status="recalled")
    await seed_stock(quarantined, on_hand="100")
    await seed_stock(recalled, on_hand="100")

    async with AsyncSessionLocal() as session:
        options = await batch_selection_service.list_sellable_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
        )

    assert options == []


@pytest.mark.asyncio
async def test_a_batch_with_no_stock_is_not_offered() -> None:
    """A batch that is on the shelf but empty is not a choice."""
    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="0")

    async with AsyncSessionLocal() as session:
        options = await batch_selection_service.list_sellable_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
        )

    assert options == []


@pytest.mark.asyncio
async def test_the_reserved_quantity_is_honoured() -> None:
    """The available figure is on-hand minus reserved (F-32).

    The POS must honour the reserved column, or the Phase 5 offline
    allowance means nothing.
    """
    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100", reserved="40")

    async with AsyncSessionLocal() as session:
        options = await batch_selection_service.list_sellable_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
        )

    assert len(options) == 1
    assert options[0].quantity_available == Decimal("60.000")
    assert options[0].quantity_on_hand == Decimal("100.000")


# --- the selection ------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_earliest_expiry_batch_is_chosen() -> None:
    """FEFO picks the batch that expires first."""
    medicine_id = await seed_medicine()
    late = await seed_batch(medicine_id, expiry_in_days=300)
    early = await seed_batch(medicine_id, expiry_in_days=30)
    await seed_stock(late, on_hand="100")
    await seed_stock(early, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
        )

    assert selection.is_satisfied
    assert len(selection.allocations) == 1
    assert selection.allocations[0].batch_id == uuid.UUID(early)
    assert selection.allocations[0].quantity == Decimal("10.000")
    assert selection.suggested_batch_id == uuid.UUID(early)
    assert selection.suggested_batch_reason == batch_selection_service.REASON_FEFO


@pytest.mark.asyncio
async def test_a_line_is_split_across_batches_in_expiry_order() -> None:
    """More than the first batch holds is split, earliest expiry first.

    The shelf that expires first is sold first — that is the whole point
    of FEFO.
    """
    medicine_id = await seed_medicine()
    early = await seed_batch(medicine_id, expiry_in_days=30)
    late = await seed_batch(medicine_id, expiry_in_days=300)
    await seed_stock(early, on_hand="5")
    await seed_stock(late, on_hand="20")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
        )

    assert selection.is_satisfied
    assert len(selection.allocations) == 2

    first, second = selection.allocations
    assert first.batch_id == uuid.UUID(early)
    assert first.quantity == Decimal("5.000")
    assert second.batch_id == uuid.UUID(late)
    assert second.quantity == Decimal("5.000")


@pytest.mark.asyncio
async def test_a_line_spanning_three_batches_is_split_three_ways() -> None:
    """The split runs across as many batches as it needs."""
    medicine_id = await seed_medicine()
    first = await seed_batch(medicine_id, expiry_in_days=30)
    second = await seed_batch(medicine_id, expiry_in_days=60)
    third = await seed_batch(medicine_id, expiry_in_days=90)
    for batch_id in (first, second, third):
        await seed_stock(batch_id, on_hand="4")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
        )

    assert selection.is_satisfied
    assert [a.batch_id for a in selection.allocations] == [
        uuid.UUID(first),
        uuid.UUID(second),
        uuid.UUID(third),
    ]
    assert [a.quantity for a in selection.allocations] == [
        Decimal("4.000"),
        Decimal("4.000"),
        Decimal("2.000"),
    ]


@pytest.mark.asyncio
async def test_a_line_larger_than_the_shelf_is_a_shortage() -> None:
    """The quantity that cannot be filled is reported as a shortage."""
    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="5")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
        )

    assert not selection.is_satisfied
    assert "stock.insufficient" in _codes(selection)
    assert selection.available_quantity == Decimal("5.000")


@pytest.mark.asyncio
async def test_no_stock_at_all_is_a_shortage() -> None:
    """An empty shelf is a shortage, not a crash."""
    medicine_id = await seed_medicine()

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
        )

    assert not selection.is_satisfied
    assert _codes(selection) == ["stock.insufficient"]
    assert selection.allocations == []


# --- the named batch ----------------------------------------------------------


@pytest.mark.asyncio
async def test_a_named_sellable_batch_is_used() -> None:
    """The client may name a batch, and the server checks it."""
    medicine_id = await seed_medicine()
    early = await seed_batch(medicine_id, expiry_in_days=30)
    late = await seed_batch(medicine_id, expiry_in_days=300)
    await seed_stock(early, on_hand="100")
    await seed_stock(late, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
            requested_batch_id=uuid.UUID(early),
            may_override=True,
            override_reason="The later batch is reserved for a prescription",
        )

    assert selection.is_satisfied
    assert len(selection.allocations) == 1
    assert selection.allocations[0].batch_id == uuid.UUID(early)


@pytest.mark.asyncio
async def test_an_expired_named_batch_is_refused_and_never_overridable() -> None:
    """An expired batch is refused, and no permission lifts that refusal.

    The refusal is `batch.override_not_allowed`, not a permission error:
    the batch is not sellable by anyone, so there is nothing to override
    (DEC-5).
    """
    medicine_id = await seed_medicine()
    expired = await seed_batch(medicine_id, expiry_in_days=-1)
    await seed_stock(expired, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
            requested_batch_id=uuid.UUID(expired),
            may_override=True,
            override_reason="A reason is supplied and it still does not matter",
        )

    assert _codes(selection) == ["batch.override_not_allowed"]
    assert selection.allocations == []


@pytest.mark.asyncio
async def test_a_recalled_named_batch_is_refused() -> None:
    """A recalled batch is not sellable by anyone, at any price."""
    medicine_id = await seed_medicine()
    recalled = await seed_batch(medicine_id, status="recalled")
    await seed_stock(recalled, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
            requested_batch_id=uuid.UUID(recalled),
            may_override=True,
            override_reason="A reason is supplied and it still does not matter",
        )

    assert _codes(selection) == ["batch.override_not_allowed"]


@pytest.mark.asyncio
async def test_a_quarantined_named_batch_is_refused() -> None:
    """A batch on hold is not sellable."""
    medicine_id = await seed_medicine()
    quarantined = await seed_batch(medicine_id, status="quarantined")
    await seed_stock(quarantined, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
            requested_batch_id=uuid.UUID(quarantined),
            may_override=True,
            override_reason="A reason is supplied and it still does not matter",
        )

    assert _codes(selection) == ["batch.override_not_allowed"]


@pytest.mark.asyncio
async def test_a_batch_of_another_medicine_is_refused() -> None:
    """A batch may not be sold as if it were another medicine."""
    medicine_id = await seed_medicine()
    other_medicine_id = await seed_medicine()
    other_batch = await seed_batch(other_medicine_id)
    await seed_stock(other_batch, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
            requested_batch_id=uuid.UUID(other_batch),
            may_override=True,
            override_reason="A reason is supplied and it still does not matter",
        )

    assert _codes(selection) == ["batch.not_sellable"]


@pytest.mark.asyncio
async def test_an_unknown_batch_is_refused() -> None:
    """A batch that does not exist is not a batch."""
    medicine_id = await seed_medicine()

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
            requested_batch_id=uuid.uuid4(),
        )

    assert _codes(selection) == ["batch.not_found"]


@pytest.mark.asyncio
async def test_a_named_batch_whose_stock_is_gone_is_a_shortage() -> None:
    """The shelf is empty: that is a shortage, not a location mismatch.

    The two call for different things from the cashier — one means "try
    another batch", the other means "the batch is not here" — so they
    must not be conflated. This is the path two terminals racing for
    the last unit take.
    """
    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="0")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
            requested_batch_id=uuid.UUID(batch_id),
        )

    assert _codes(selection) == ["stock.insufficient"]
    assert selection.available_quantity == Decimal("0.000")


# --- the override -------------------------------------------------------------


@pytest.mark.asyncio
async def test_an_override_without_the_permission_is_refused() -> None:
    """Choosing a later-expiry batch needs the override permission."""
    medicine_id = await seed_medicine()
    fefo = await seed_batch(medicine_id, expiry_in_days=30)
    chosen = await seed_batch(medicine_id, expiry_in_days=300)
    await seed_stock(fefo, on_hand="100")
    await seed_stock(chosen, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
            requested_batch_id=uuid.UUID(chosen),
            may_override=False,
            override_reason="The earlier batch is on hold",
        )

    assert _codes(selection) == ["batch.override_denied"]
    assert selection.allocations == []


@pytest.mark.asyncio
async def test_an_override_without_a_reason_is_refused() -> None:
    """The permission is not enough — the reason is what is audited."""
    medicine_id = await seed_medicine()
    fefo = await seed_batch(medicine_id, expiry_in_days=30)
    chosen = await seed_batch(medicine_id, expiry_in_days=300)
    await seed_stock(fefo, on_hand="100")
    await seed_stock(chosen, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
            requested_batch_id=uuid.UUID(chosen),
            may_override=True,
            override_reason="   ",
        )

    assert _codes(selection) == ["batch.override_reason_required"]


@pytest.mark.asyncio
async def test_an_override_records_the_batch_it_skipped() -> None:
    """The audit needs the skipped batch, not just the chosen one."""
    medicine_id = await seed_medicine()
    fefo = await seed_batch(medicine_id, expiry_in_days=30)
    chosen = await seed_batch(medicine_id, expiry_in_days=300)
    await seed_stock(fefo, on_hand="100")
    await seed_stock(chosen, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
            requested_batch_id=uuid.UUID(chosen),
            may_override=True,
            override_reason="The earlier batch is on hold",
        )

    assert selection.is_satisfied
    assert selection.allocations[0].batch_id == uuid.UUID(chosen)
    assert selection.skipped_batch_id == uuid.UUID(fefo)
    assert selection.suggested_batch_reason == batch_selection_service.REASON_OVERRIDE


@pytest.mark.asyncio
async def test_choosing_the_fefo_batch_is_not_an_override() -> None:
    """Naming the batch the server would pick needs no reason.

    The override is the *departure* from FEFO. Agreeing with FEFO is
    not a departure, and a cashier who taps the suggested batch must not
    be asked for a reason.
    """
    medicine_id = await seed_medicine()
    fefo = await seed_batch(medicine_id, expiry_in_days=30)
    await seed_stock(fefo, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
            requested_batch_id=uuid.UUID(fefo),
            may_override=False,
            override_reason=None,
        )

    assert selection.is_satisfied
    assert selection.allocations[0].batch_id == uuid.UUID(fefo)
    assert selection.skipped_batch_id is None


# --- the business date --------------------------------------------------------


@pytest.mark.asyncio
async def test_a_batch_expiring_today_is_already_expired() -> None:
    """A batch expires **on** its expiry date, not at the end of it.

    The contract is explicit: "a batch is sellable only when status =
    'active' and expiry_date > today (Asia/Dhaka)". So a batch whose
    expiry date is today is already off the shelf — the shelf it sits on
    is closed for the rest of the day.
    """
    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id, expiry_in_days=0)
    await seed_stock(batch_id, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
        )

    assert not selection.is_satisfied
    assert _codes(selection) == ["stock.insufficient"]


@pytest.mark.asyncio
async def test_a_batch_expiring_tomorrow_is_still_sellable() -> None:
    """One day of shelf life left is still shelf life."""
    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id, expiry_in_days=1)
    await seed_stock(batch_id, on_hand="100")

    async with AsyncSessionLocal() as session:
        selection = await batch_selection_service.select_batches(
            session,
            medicine_id=uuid.UUID(medicine_id),
            location_id=await _location_id(),
            requested_quantity=Decimal("10.000"),
        )

    assert selection.is_satisfied
    assert len(selection.allocations) == 1


# --- the stock row ------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_stock_level_can_be_locked_for_update() -> None:
    """The row lock is what stops two terminals selling the last unit."""
    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="7")

    async with AsyncSessionLocal() as session:
        level = await batch_selection_service.batch_stock_level(
            session,
            batch_id=uuid.UUID(batch_id),
            location_id=await _location_id(),
            for_update=True,
        )

    assert level is not None
    assert level.quantity_available == Decimal("7.000")


@pytest.mark.asyncio
async def test_the_stock_level_of_a_batch_elsewhere_is_none() -> None:
    """A batch that is not stocked here has no row here."""
    medicine_id = await seed_medicine()
    batch_id = await seed_batch(medicine_id)

    async with AsyncSessionLocal() as session:
        level = await batch_selection_service.batch_stock_level(
            session,
            batch_id=uuid.UUID(batch_id),
            location_id=await _location_id(),
        )

    assert level is None


@pytest.mark.asyncio
async def test_the_default_location_is_the_one_the_pos_sells_from() -> None:
    """DEC-11: the location comes from the session, not from a request.

    The default location is the one with `is_default` set, and it is the
    one every sale is posted against unless the client names the same
    one.
    """
    async with AsyncSessionLocal() as session:
        location_id = await batch_selection_service.default_location_id(session)

        default = (
            await session.execute(select(Location).where(Location.is_default.is_(True)))
        ).scalar_one()

    assert location_id is not None
    assert location_id == default.id
