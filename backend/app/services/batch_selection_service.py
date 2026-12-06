"""FEFO batch selection — which batch a line is sold from.

**FEFO is the default** (spec §5.3): adding a medicine selects the
earliest-expiry sellable batch with stock available. If the requested
quantity exceeds that batch, the line is **split across batches**, ordered
by expiry ascending, so the shelf that expires first is sold first.

Three batches are **never sold and never offered**: expired, quarantined
and recalled. That is not a policy the UI enforces — it is the selection
query itself, so there is no path by which an expired batch reaches a
cart.

A **manual batch override** — the cashier picking a later-expiry batch
because the earlier one is on a recall notice, or because the customer
wants the newer stock — is permitted only for the roles that hold the
override permission (DEC-5). The override is **audited**: the actor, the
batch chosen, the batch skipped and the reason, written **inside the
checkout transaction**, so an override can never be separated from the sale
it justified.

The override selects between **sellable** batches only. Expired,
quarantined and recalled batches are not overridable by any role.
"""

import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.locations import Location
from app.models.medicine_batches import (
    STATUS_ACTIVE,
    UNSELLABLE_STATUSES,
    MedicineBatch,
)
from app.models.stock_levels import StockLevel

#: Why the server picked the batch it picked.
REASON_FEFO = "fefo"
REASON_CLIENT_SELECTED = "client_selected"
REASON_OVERRIDE = "override"


@dataclass
class BatchOption:
    """One sellable batch, with the quantity available in it.

    This is what the batch picker shows: the expiry date and the remaining
    quantity, expiry ascending, with the expired batches excluded (spec
    §5.3).
    """

    batch_id: uuid.UUID
    batch_number: str
    expiry_date: date
    status: str
    quantity_available: Decimal
    quantity_on_hand: Decimal
    selling_price: Decimal
    unit_cost: Decimal
    #: Whether this is the batch the server would pick.
    is_fefo: bool = False

    @property
    def is_expired(self) -> bool:
        """Whether the batch has passed its expiry date.

        Derived from the expiry date against the business date, never
        stored (spec §4).
        """
        return self.expiry_date < _business_today()


@dataclass
class BatchSelection:
    """The outcome of resolving a line's batch.

    `allocations` holds the split — one entry per batch the line draws
    from. A line that fits in one batch has one allocation.
    """

    allocations: list[BatchAllocation] = field(default_factory=list)
    #: The batch the server would pick, whether or not the client agreed.
    suggested_batch_id: uuid.UUID | None = None
    suggested_batch_reason: str | None = None
    #: The batch the client asked for, when it named one.
    requested_batch_id: uuid.UUID | None = None
    #: The batch that was skipped in favour of the chosen one, for the
    #: override audit row.
    skipped_batch_id: uuid.UUID | None = None
    #: The total quantity the line could actually be filled for.
    available_quantity: Decimal = Decimal("0.000")
    #: The problems found, as machine-readable codes.
    problems: list[dict[str, Any]] = field(default_factory=list)

    @property
    def is_satisfied(self) -> bool:
        """Whether the whole requested quantity could be allocated."""
        return not any(
            problem["code"] == "stock.insufficient" for problem in self.problems
        )


@dataclass
class BatchAllocation:
    """The part of a line that comes from one batch."""

    batch_id: uuid.UUID
    batch_number: str
    expiry_date: date
    quantity: Decimal
    selling_price: Decimal
    unit_cost: Decimal
    quantity_before: Decimal


def _business_today() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka).

    A business date is a calendar day in Dhaka, not in UTC — a batch that
    expires "today" must already read as expired for the cashier at 08:00
    local, when it is still yesterday in UTC (spec §4).
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


async def list_sellable_batches(
    session: AsyncSession,
    *,
    medicine_id: uuid.UUID,
    location_id: uuid.UUID,
) -> list[BatchOption]:
    """The sellable batches for a medicine at a location, expiry ascending.

    **Expired, quarantined and recalled batches are excluded.** They are
    never offered, so a cashier cannot pick one even by accident.

    The available figure is `quantity_available`, which is on-hand minus
    reserved — the reserved column the POS ignores today (F-32). The POS
    must honour it, or the Phase 5 offline allowance means nothing.
    """
    today = _business_today()

    rows = (
        await session.execute(
            select(MedicineBatch, StockLevel)
            .join(
                StockLevel,
                (StockLevel.batch_id == MedicineBatch.id)
                & (StockLevel.location_id == location_id),
            )
            .where(
                MedicineBatch.medicine_id == medicine_id,
                MedicineBatch.status == STATUS_ACTIVE,
                MedicineBatch.is_active.is_(True),
                MedicineBatch.expiry_date > today,
                StockLevel.quantity_available > 0,
            )
            .order_by(MedicineBatch.expiry_date, MedicineBatch.id)
        )
    ).all()

    options = [
        BatchOption(
            batch_id=batch.id,
            batch_number=batch.batch_number,
            expiry_date=batch.expiry_date,
            status=batch.status,
            quantity_available=level.quantity_available,
            quantity_on_hand=level.quantity_on_hand,
            selling_price=batch.selling_price,
            unit_cost=batch.unit_cost,
            is_fefo=index == 0,
        )
        for index, (batch, level) in enumerate(rows)
    ]
    return options


async def get_batch(
    session: AsyncSession,
    batch_id: uuid.UUID,
) -> MedicineBatch | None:
    """One batch, or None."""
    return (
        await session.execute(select(MedicineBatch).where(MedicineBatch.id == batch_id))
    ).scalar_one_or_none()


async def batch_stock_level(
    session: AsyncSession,
    *,
    batch_id: uuid.UUID,
    location_id: uuid.UUID,
    for_update: bool = False,
) -> StockLevel | None:
    """The stock row for a (batch, location) pair.

    With `for_update` the row is locked for the duration of the
    transaction. That lock is what stops two terminals selling the last
    unit: without it, both would read the same available quantity and both
    would proceed (spec §5.7).
    """
    statement = select(StockLevel).where(
        StockLevel.batch_id == batch_id,
        StockLevel.location_id == location_id,
    )
    if for_update:
        statement = statement.with_for_update()

    return (await session.execute(statement)).scalar_one_or_none()


def batch_sellable_problem(
    batch: MedicineBatch,
    *,
    business_date: date,
) -> dict[str, Any] | None:
    """The problem code for a batch that may not be sold, if any.

    The codes are the ones the error registry already defines, so the
    frontend renders them without a second vocabulary.
    """
    if batch.status == "recalled":
        return {
            "code": "batch.recalled",
            "params": {"batch_id": str(batch.id), "batch_number": batch.batch_number},
        }
    if batch.status == "quarantined":
        return {
            "code": "batch.quarantined",
            "params": {"batch_id": str(batch.id), "batch_number": batch.batch_number},
        }
    if batch.status in UNSELLABLE_STATUSES or batch.status != STATUS_ACTIVE:
        return {
            "code": "batch.not_sellable",
            "params": {"batch_id": str(batch.id), "status": batch.status},
        }
    if batch.expiry_date <= business_date:
        return {
            "code": "batch.expired",
            "params": {
                "batch_id": str(batch.id),
                "batch_number": batch.batch_number,
                "expiry_date": batch.expiry_date.isoformat(),
            },
        }
    return None


async def select_batches(
    session: AsyncSession,
    *,
    medicine_id: uuid.UUID,
    location_id: uuid.UUID,
    requested_quantity: Decimal,
    requested_batch_id: uuid.UUID | None = None,
    may_override: bool = False,
    override_reason: str | None = None,
    business_date: date | None = None,
) -> BatchSelection:
    """Resolve a line's batches.

    Three cases:

    - The client **named a batch**. It is checked for sellability. If it is
      sellable, it is used. If it is not, the problem is returned — and
      because an expired, quarantined or recalled batch is **never
      overridable** (DEC-5), no permission lifts that refusal.
    - The client named a batch that **is** sellable but is not the FEFO
      choice. That is an **override**. It needs the override permission
      and a reason, and it is audited. Without the permission the request
      is refused with `batch.override_denied`; with the permission but no
      reason it is refused with `batch.override_reason_required`.
    - The client named **no** batch. The FEFO batch is chosen, and the
      line is split across batches if the first one cannot hold it all.
    """
    today = business_date or _business_today()
    selection = BatchSelection(requested_batch_id=requested_batch_id)

    options = await list_sellable_batches(
        session, medicine_id=medicine_id, location_id=location_id
    )

    if requested_batch_id is None:
        # The client named no batch, so the FEFO batch is chosen and the
        # line is split across batches if the first one cannot hold it.
        if not options:
            selection.problems.append(
                {
                    "code": "stock.insufficient",
                    "params": {
                        "medicine_id": str(medicine_id),
                        "requested": f"{requested_quantity:.3f}",
                        "available": "0.000",
                    },
                }
            )
            return selection

        selection.suggested_batch_id = options[0].batch_id
        selection.suggested_batch_reason = REASON_FEFO
        _allocate_across(options, requested_quantity, selection)
        return selection

    # The client named a batch. It is checked **first**, even when there
    # is no sellable stock at all, so that the refusal says *why* — an
    # expired batch must not be reported as a shortage of stock.
    named = await get_batch(session, requested_batch_id)
    if named is None:
        selection.problems.append(
            {
                "code": "batch.not_found",
                "params": {"batch_id": str(requested_batch_id)},
            }
        )
        return selection

    if named.medicine_id != medicine_id:
        selection.problems.append(
            {
                "code": "batch.not_sellable",
                "params": {
                    "batch_id": str(named.id),
                    "params": "the batch belongs to another medicine",
                },
            }
        )
        return selection

    problem = batch_sellable_problem(named, business_date=today)
    if problem is not None:
        # Expired, quarantined and recalled batches are **never
        # overridable** — no role may sell them (DEC-5). The refusal is
        # `batch.override_not_allowed`, not a permission error.
        selection.problems.append(
            {
                "code": "batch.override_not_allowed",
                "params": {
                    "batch_id": str(named.id),
                    "batch_number": named.batch_number,
                    "reason_code": problem["code"],
                },
            }
        )
        return selection

    named_option = next(
        (option for option in options if option.batch_id == named.id), None
    )
    if named_option is None:
        # The batch is sellable but it is not among the **options**. That
        # has two causes, and they are different problems:
        #
        # - it is not stocked at this location at all, or
        # - it *is* stocked here but its stock is **gone**.
        #
        # `list_sellable_batches` only offers batches with stock, so the
        # second case cannot be told from the first by looking at the
        # options. The stock row is read directly to tell them apart —
        # a sale refused because the shelf is empty is a **shortage**,
        # not a mismatch, and the cashier must be told which.
        #
        # This is not a rare path: two terminals selling the last unit
        # race here, and the loser finds the batch it named has just
        # been emptied by the winner.
        level = await batch_stock_level(
            session, batch_id=named.id, location_id=location_id
        )
        if level is None:
            selection.problems.append(
                {
                    "code": "stock.location_mismatch",
                    "params": {"batch_id": str(named.id)},
                }
            )
            return selection

        selection.available_quantity = level.quantity_available
        selection.problems.append(
            {
                "code": "stock.insufficient",
                "params": {
                    "batch_id": str(named.id),
                    "requested": f"{requested_quantity:.3f}",
                    "available": f"{level.quantity_available:.3f}",
                },
            }
        )
        return selection

    if options:
        # The FEFO batch is always reported, whether or not the client
        # agreed with it — the cart shows both.
        selection.suggested_batch_id = options[0].batch_id
        selection.suggested_batch_reason = REASON_FEFO

    if options and named_option.batch_id != options[0].batch_id:
        # The client chose a later-expiry batch. That is an override.
        if not may_override:
            selection.problems.append(
                {
                    "code": "batch.override_denied",
                    "params": {
                        "batch_id": str(named.id),
                        "suggested_batch_id": str(options[0].batch_id),
                    },
                }
            )
            return selection
        if not override_reason or not override_reason.strip():
            selection.problems.append(
                {
                    "code": "batch.override_reason_required",
                    "params": {"batch_id": str(named.id)},
                }
            )
            return selection

        selection.skipped_batch_id = options[0].batch_id
        selection.suggested_batch_reason = REASON_OVERRIDE

    # From here the named batch is the one that is used.
    _allocate_across(
        [named_option] + [o for o in options if o.batch_id != named_option.batch_id],
        requested_quantity,
        selection,
    )
    return selection


def _allocate_across(
    options: list[BatchOption],
    requested_quantity: Decimal,
    selection: BatchSelection,
) -> None:
    """Fill the requested quantity from the batches, in expiry order.

    A line that needs more than the first batch holds is **split** across
    batches — the shelf that expires first is sold first.
    """
    remaining = requested_quantity
    total_available = Decimal("0.000")

    for option in options:
        if remaining <= 0:
            break
        total_available += option.quantity_available
        taken = min(remaining, option.quantity_available)
        if taken <= 0:
            continue
        selection.allocations.append(
            BatchAllocation(
                batch_id=option.batch_id,
                batch_number=option.batch_number,
                expiry_date=option.expiry_date,
                quantity=taken,
                selling_price=option.selling_price,
                unit_cost=option.unit_cost,
                quantity_before=option.quantity_available,
            )
        )
        remaining -= taken

    selection.available_quantity = total_available

    if remaining > 0:
        selection.problems.append(
            {
                "code": "stock.insufficient",
                "params": {
                    "requested": f"{requested_quantity:.3f}",
                    "available": f"{total_available:.3f}",
                },
            }
        )


async def default_location_id(session: AsyncSession) -> uuid.UUID | None:
    """The default location, which the POS sells from.

    DEC-11: the POS resolves the location from the session, not from a
    client field, so a client cannot sell stock from an arbitrary
    location.
    """
    location = (
        await session.execute(
            select(Location)
            .where(Location.is_active.is_(True))
            .order_by(Location.is_default.desc(), Location.name)
            .limit(1)
        )
    ).scalar_one_or_none()
    return location.id if location else None
