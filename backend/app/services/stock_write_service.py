"""The one writer for the three stock writes.

The adjustments, the transfers and the counts all do the same thing at the
bottom: they change a quantity on a shelf and they append a row to the
append-only `stock_movements` ledger saying so. If each of them did that
its own way, the three would drift, and the drift would show up as a
ledger that does not reconcile against the projection.

So there is **one** writer, here, and the three services call it.

**The rules it holds.**

- **One transaction.** The level's new quantity and the ledger row are
  written together. Either both land or neither does. A half-applied
  adjustment is a stock figure nobody can defend.

- **The rows are locked `FOR UPDATE`, in a deterministic order.** Two
  documents touching the same batch must not deadlock, and they must not
  both read the same "before" quantity. The lock is taken in ascending
  `(batch_id, location_id)` order, so every writer queues behind the rows
  in the same sequence.

- **The ledger's arithmetic holds by construction.** `quantity_after` is
  computed as `quantity_before + quantity_delta` and all three are
  quantised to `NUMERIC(14,3)` before they are written, so the table's
  `CHECK (quantity_after = quantity_before + quantity_delta)` can never
  fire because of a rounding artefact.

- **A zero delta writes no row.** The ledger's `CHECK (quantity_delta <> 0)`
  says a movement that changes nothing is not a movement, and a count line
  that was counted correctly produces no row.

- **On-hand is the figure that moves.** `quantity_reserved` belongs to
  sales in flight and is not the adjustment's business; the writer changes
  `quantity_on_hand` and `quantity_available` together, and leaves the
  reservation alone.

**Which figure the negative-stock check applies to.** The physical one.
`quantity_on_hand` is what the shelf holds, `quantity_available` is what
is left to sell after the reservations, and an adjustment is a statement
about the shelf. The refusal therefore turns on `quantity_on_hand` — the
same figure the `stock_levels` `CHECK (quantity_on_hand >= 0)` guards.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.stock_levels import StockLevel
from app.models.stock_movements import StockMovement
from app.services import pricing_service


@dataclass(frozen=True)
class StockWrite:
    """One line's worth of change, before it is written.

    `delta` is **signed**: positive increases the quantity, negative
    decreases it. `unit_cost` is the batch's cost, snapshotted onto the
    movement so the ledger can value the change without joining back to
    the batch.
    """

    #: The batch whose stock changes.
    batch_id: uuid.UUID

    #: The location whose stock changes.
    location_id: uuid.UUID

    #: The signed change.
    delta: Decimal

    #: The cost per unit, snapshotted onto the movement.
    unit_cost: Decimal

    #: The movement type this change is recorded as.
    movement_type: str

    #: What document caused the movement.
    reference_type: str

    #: The document's id.
    reference_id: uuid.UUID

    #: The document's human-readable number.
    reference_number: str

    #: The per-line idempotency key, so a retried write cannot post the
    #: movement twice.
    idempotency_key: str

    #: An optional note on the movement.
    notes: str | None = None


@dataclass(frozen=True)
class StockWriteResult:
    """What a write did to one line.

    `quantity_before` and `quantity_after` are the figures the movement
    row carries, and the same figures the document's line carries.
    """

    #: The stock level row, already updated.
    level: StockLevel

    #: What the level held before.
    quantity_before: Decimal

    #: What the level holds after.
    quantity_after: Decimal

    #: The signed change that was applied.
    delta: Decimal

    #: The movement that was appended.
    movement: StockMovement


async def lock_levels(
    session: AsyncSession,
    pairs: list[tuple[uuid.UUID, uuid.UUID]],
) -> dict[tuple[uuid.UUID, uuid.UUID], StockLevel]:
    """Lock the `stock_levels` rows for the given (batch, location) pairs.

    **The order is the point.** The pairs are sorted by `(batch_id,
    location_id)` before the `SELECT ... FOR UPDATE`, so two documents
    touching overlapping batches always take the same locks in the same
    sequence and cannot deadlock.

    A pair with no row is **not** an error here — a transfer's
    destination may hold nothing of that batch yet, and an addition to a
    batch the location has never held creates the row. The caller decides
    which of the two it means.
    """
    if not pairs:
        return {}

    ordered = sorted(set(pairs))
    batch_ids = {batch_id for batch_id, _ in ordered}
    location_ids = {location_id for _, location_id in ordered}

    statement = (
        select(StockLevel)
        .where(
            StockLevel.batch_id.in_(batch_ids),
            StockLevel.location_id.in_(location_ids),
        )
        .order_by(StockLevel.batch_id, StockLevel.location_id)
        .with_for_update()
    )
    rows = (await session.execute(statement)).scalars().all()

    return {(row.batch_id, row.location_id): row for row in rows}


async def apply_stock_writes(
    session: AsyncSession,
    writes: list[StockWrite],
    *,
    actor_id: uuid.UUID | None = None,
    device_id: uuid.UUID | None = None,
    occurred_at: datetime | None = None,
) -> list[StockWriteResult]:
    """Apply the writes and append their ledger rows, in one transaction.

    The caller owns the transaction boundary (the router commits); this
    function flushes and never commits, like every other service in this
    codebase.

    **A write that would drive the stock negative is refused** with
    `stock.negative_blocked`, and the refusal names the batch, the
    location and the two figures, so the operator knows which shelf is
    short. The `stock_levels` `CHECK (quantity_on_hand >= 0)` would catch
    it too, but a `CHECK` failure is a 500 and a refusal that says what
    happened is a 422 the operator can read.

    A write that would take the **available** figure below zero — because
    the shelf holds enough but the reservations have already eaten it —
    is refused with `stock.insufficient`, which is the code the POS
    already uses for "not enough sellable quantity".

    **A zero delta is skipped.** Nothing changed, so there is nothing to
    record and nothing to lock.
    """
    if not writes:
        return []

    pairs = [(write.batch_id, write.location_id) for write in writes]
    locked = await lock_levels(session, pairs)

    moment = occurred_at or datetime.now(UTC)

    results: list[StockWriteResult] = []

    for write in writes:
        delta = pricing_service.quantity(write.delta)
        if delta == 0:
            # The ledger refuses a zero-delta movement, and rightly so:
            # nothing changed. A count line that was counted correctly
            # lands here.
            continue

        key = (write.batch_id, write.location_id)
        level = locked.get(key)

        if level is None:
            # There is no row for this (batch, location) pair, so the shelf
            # holds nothing of that batch. An increase creates the row; a
            # decrease is refused.
            if delta < 0:
                raise ApiError(
                    "stock.insufficient",
                    "There is no stock of that batch at that location.",
                    params={
                        "batch_id": str(write.batch_id),
                        "location_id": str(write.location_id),
                        "available": "0.000",
                        "requested": pricing_service.quantity_str(-delta),
                    },
                )
            level = StockLevel(
                batch_id=write.batch_id,
                location_id=write.location_id,
                quantity_on_hand=pricing_service.quantity(None),
                quantity_reserved=pricing_service.quantity(None),
                quantity_available=pricing_service.quantity(None),
                version=1,
            )
            session.add(level)
            await session.flush()
            locked[key] = level

        quantity_before = pricing_service.quantity(level.quantity_on_hand)
        quantity_after = pricing_service.quantity(quantity_before + delta)

        if quantity_after < 0:
            raise ApiError(
                "stock.negative_blocked",
                "That adjustment would take the stock below zero.",
                params={
                    "batch_id": str(write.batch_id),
                    "location_id": str(write.location_id),
                    "quantity_before": pricing_service.quantity_str(quantity_before),
                    "quantity_delta": pricing_service.quantity_str(delta),
                },
            )

        reserved = pricing_service.quantity(level.quantity_reserved)
        if quantity_after - reserved < 0:
            raise ApiError(
                "stock.insufficient",
                "There is not enough sellable stock of that batch at that location.",
                params={
                    "batch_id": str(write.batch_id),
                    "location_id": str(write.location_id),
                    "available": pricing_service.quantity_str(
                        quantity_after - reserved
                    ),
                    "requested": pricing_service.quantity_str(-delta),
                },
            )

        movement = StockMovement(
            movement_type=write.movement_type,
            batch_id=write.batch_id,
            location_id=write.location_id,
            quantity_delta=delta,
            quantity_before=quantity_before,
            quantity_after=quantity_after,
            unit_cost_snapshot=pricing_service.money(write.unit_cost),
            reference_type=write.reference_type,
            reference_id=write.reference_id,
            reference_number=write.reference_number,
            occurred_at=moment,
            actor_id=actor_id,
            device_id=device_id,
            idempotency_key=write.idempotency_key,
            notes=write.notes,
        )
        session.add(movement)
        await session.flush()

        level.quantity_on_hand = quantity_after
        level.quantity_available = pricing_service.quantity(quantity_after - reserved)
        level.version = level.version + 1
        level.last_movement_id = movement.id

        results.append(
            StockWriteResult(
                level=level,
                quantity_before=quantity_before,
                quantity_after=quantity_after,
                delta=delta,
                movement=movement,
            )
        )

    return results
