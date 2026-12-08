"""The stock count — what the shelf actually holds.

A count is the third of the **three stock writes**, and the only one that
begins in `draft`: the operator opens a count, walks the shelves, enters
what they find, and only then posts it.

**The snapshot rule.** When a count is posted, the quantity the system
believed the shelf held is written into the item row
(`expected_quantity`) and the variance is the difference between that
snapshot and what was counted. It is **not** recomputed later against a
live quantity — a shelf that has since been sold from must not silently
rewrite what the count found. The count answers the question "what did we
believe, and what was actually there?", and both halves of that question
have to come from the same moment.

**"Not counted" is not "counted as zero".** A line whose
`counted_quantity` is null was never reached; it leaves the shelf's stock
alone. A line counted as zero takes the stock off the shelf. The
distinction is the difference between a stocktake and a write-off, so the
`NULL` is preserved all the way through and a line that was not counted
produces no movement at all.

**A line that was counted correctly produces no movement.** The ledger
refuses a zero-delta movement (`CHECK (quantity_delta <> 0)`), and rightly
so: nothing changed, so there is nothing to record.

**A posted count is never edited.** A mistake is a correcting count. The
database refuses the edit (migration `0014`).
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.locations import Location
from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.stock_count_items import StockCountItem
from app.models.stock_counts import (
    COUNT_STATUS_COUNTING,
    COUNT_STATUS_DRAFT,
    COUNT_STATUS_POSTED,
    StockCount,
)
from app.models.stock_levels import StockLevel
from app.models.stock_movements import (
    MOVEMENT_STOCK_COUNT,
    REFERENCE_STOCK_COUNT,
)
from app.services import (
    audit_service,
    number_sequence_service,
    pricing_service,
    stock_write_service,
)

#: The number sequence for `CNT-{YYYY}-{NNNN}`.
SEQUENCE_KEY = "stock_count"


@dataclass(frozen=True)
class CountItemInput:
    """One line of the count, as the client sent it.

    `counted_quantity` is **optional on purpose**. A line the operator
    never reached carries `None`, and posting it leaves the shelf's stock
    alone. A line counted as zero carries `0`, and posting it takes the
    stock off the shelf.
    """

    medicine_id: uuid.UUID
    batch_id: uuid.UUID
    counted_quantity: Decimal | None = None
    note: str | None = None


@dataclass(frozen=True)
class CountCreateInput:
    """A whole count, as the client sent it."""

    location_id: uuid.UUID
    count_date: date
    items: list[CountItemInput]
    notes: str | None = None


async def create_count(
    session: AsyncSession,
    payload: CountCreateInput,
    *,
    counted_by: uuid.UUID,
) -> StockCount:
    """Open a count in `draft`.

    The lines are written with their counted quantities and **no**
    expected quantity: the system has not been asked to agree or disagree
    with the operator yet, and the snapshot is taken at posting.
    """
    await _require_location(session, payload.location_id)

    if not payload.items:
        raise ApiError(
            "validation.failed",
            "A stock count needs at least one line.",
            params={"field": "items"},
        )

    batches = await _load_batches(session, payload.items)
    await _load_medicines(session, payload.items)

    number = await number_sequence_service.next_number(session, SEQUENCE_KEY)

    count = StockCount(
        count_number=number,
        location_id=payload.location_id,
        status=COUNT_STATUS_DRAFT,
        count_date=payload.count_date,
        counted_by=counted_by,
        posted_by=None,
        posted_at=None,
        total_variance_quantity=pricing_service.quantity(None),
        total_variance_value=pricing_service.money(None),
        notes=payload.notes,
        idempotency_key=None,
    )
    session.add(count)
    await session.flush()

    for item in payload.items:
        session.add(
            StockCountItem(
                stock_count_id=count.id,
                medicine_id=item.medicine_id,
                batch_id=item.batch_id,
                expected_quantity=pricing_service.quantity(None),
                counted_quantity=(
                    pricing_service.quantity(item.counted_quantity)
                    if item.counted_quantity is not None
                    else None
                ),
                variance_quantity=pricing_service.quantity(None),
                unit_cost=pricing_service.money(batches[item.batch_id].unit_cost),
                variance_value=pricing_service.money(None),
                note=item.note,
            )
        )

    await session.flush()

    await audit_service.record_audit(
        session,
        action="stock_count.created",
        entity_type="stock_count",
        entity_id=count.id,
        actor_id=counted_by,
        after_data={
            "count_number": count.count_number,
            "location_id": str(count.location_id),
            "count_date": count.count_date.isoformat(),
            "line_count": len(payload.items),
        },
        reason=payload.notes,
    )

    await session.refresh(count)
    return count


async def post_count(
    session: AsyncSession,
    count_id: uuid.UUID,
    *,
    posted_by: uuid.UUID,
    idempotency_key: str,
) -> tuple[StockCount, bool]:
    """Post a count: snapshot, compare, and write the movements.

    For every line that was actually counted:

    1. the system's quantity is **snapshotted** into the line's
       `expected_quantity`, read from the locked `stock_levels` row;
    2. the variance is `counted - expected`;
    3. a `stock_count` movement writes the variance into the ledger and
       updates the level.

    A line that was **not counted** keeps its null and produces no
    movement. A line whose variance is **zero** produces no movement
    either — nothing changed, so there is nothing to record.

    Returns the count and whether it was already posted. A repeat of the
    same `Idempotency-Key` returns the **original** count rather than
    posting it twice.
    """
    count = await get_count(session, count_id)

    existing = await _find_by_idempotency_key(session, idempotency_key)
    if existing is not None and existing.id != count.id:
        return existing, True

    if count.status == COUNT_STATUS_POSTED:
        if count.idempotency_key == idempotency_key:
            # The same request, sent twice. The count is posted once.
            return count, True
        raise ApiError(
            "stock_count.already_posted",
            "That stock count has already been posted.",
            params={"count_number": count.count_number, "status": count.status},
        )
    if count.status != COUNT_STATUS_DRAFT and count.status != COUNT_STATUS_COUNTING:
        raise ApiError(
            "stock_count.not_postable",
            "That stock count cannot be posted from its current state.",
            params={"count_number": count.count_number, "status": count.status},
        )

    items = await _load_items(session, count)
    if not items:
        raise ApiError(
            "validation.failed",
            "A stock count needs at least one line.",
            params={"field": "items"},
        )

    not_counted = [item for item in items if item.counted_quantity is None]
    if not_counted:
        raise ApiError(
            "stock.count_not_counted",
            "Some of the lines were never counted. Remove them or count them.",
            params={
                "count_number": count.count_number,
                "not_counted": str(len(not_counted)),
            },
        )

    batches = await _load_batches_for_items(session, items)

    # The system's quantity is read **before** anything is written, and
    # it is what the variance is measured against.
    system_quantities = await _system_quantities(
        session,
        items,
        location_id=count.location_id,
    )

    writes: list[stock_write_service.StockWrite] = []
    planned: list[tuple[StockCountItem, Decimal, Decimal]] = []

    for item in items:
        expected = system_quantities.get(item.batch_id, pricing_service.quantity(None))
        counted = pricing_service.quantity(item.counted_quantity)
        variance = pricing_service.quantity(counted - expected)
        unit_cost = pricing_service.money(batches[item.batch_id].unit_cost)

        planned.append((item, expected, variance))

        if variance == 0:
            # Nothing changed. The ledger refuses a zero-delta movement
            # and rightly so.
            continue

        writes.append(
            stock_write_service.StockWrite(
                batch_id=item.batch_id,
                location_id=count.location_id,
                delta=variance,
                unit_cost=unit_cost,
                movement_type=MOVEMENT_STOCK_COUNT,
                reference_type=REFERENCE_STOCK_COUNT,
                reference_id=count.id,
                reference_number=count.count_number,
                idempotency_key=f"cnt:{count.id}:{idempotency_key}:{item.id}",
                notes=item.note,
            )
        )

    results = await stock_write_service.apply_stock_writes(
        session, writes, actor_id=posted_by
    )

    by_pair = {
        (result.level.batch_id, result.level.location_id): result for result in results
    }

    total_variance_quantity = pricing_service.quantity(None)
    total_variance_value = pricing_service.money(None)

    for item, expected, variance in planned:
        unit_cost = pricing_service.money(item.unit_cost)
        result = by_pair.get((item.batch_id, count.location_id))

        # The snapshot is what the level held **before** the posting.
        item.expected_quantity = result.quantity_before if result else expected
        item.variance_quantity = variance
        item.variance_value = pricing_service.money(variance * unit_cost)

        total_variance_quantity = pricing_service.quantity(
            total_variance_quantity + variance
        )
        total_variance_value = pricing_service.money(
            total_variance_value + item.variance_value
        )

    # The lines are flushed **before** the header moves. The line guard
    # freezes a line once its parent document has left `draft`, and the
    # parent is still a draft here — so the snapshot and the variance are
    # allowed in, and the flush puts them in the database before the
    # status flips and freezes them.
    await session.flush()

    previous_status = count.status

    count.status = COUNT_STATUS_POSTED
    count.posted_by = posted_by
    count.posted_at = datetime.now(UTC)
    count.idempotency_key = idempotency_key
    count.total_variance_quantity = total_variance_quantity
    count.total_variance_value = total_variance_value

    await session.flush()

    await audit_service.record_audit(
        session,
        action="stock_count.posted",
        entity_type="stock_count",
        entity_id=count.id,
        actor_id=posted_by,
        before_data={"status": previous_status},
        after_data={
            "status": COUNT_STATUS_POSTED,
            "total_variance_quantity": pricing_service.quantity_str(
                total_variance_quantity
            ),
            "total_variance_value": pricing_service.money_str(total_variance_value),
            "line_count": len(items),
        },
        reason=count.notes,
    )

    await session.refresh(count)
    return count, False


async def get_count(session: AsyncSession, count_id: uuid.UUID) -> StockCount:
    """One count, or a 404."""
    count = (
        await session.execute(select(StockCount).where(StockCount.id == count_id))
    ).scalar_one_or_none()
    if count is None:
        raise ApiError(
            "stock_count.not_found",
            "The stock count was not found.",
            params={"count_id": str(count_id)},
        )
    return count


async def list_counts(
    session: AsyncSession,
    *,
    location_id: uuid.UUID | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The counts, newest first."""
    statement = select(StockCount)
    count_statement = select(func.count()).select_from(StockCount)

    filters = []
    if location_id is not None:
        filters.append(StockCount.location_id == location_id)
    if status is not None:
        filters.append(StockCount.status == status)

    for condition in filters:
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    total = (await session.execute(count_statement)).scalar_one()

    statement = (
        statement.order_by(StockCount.created_at.desc(), StockCount.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await session.execute(statement)).scalars().all()

    return [await _summary(session, row) for row in rows], total


async def count_detail(session: AsyncSession, count: StockCount) -> dict[str, Any]:
    """The full count, with its lines."""
    summary = await _summary(session, count)

    items = await _load_items(session, count)
    medicines = await _load_medicines_for_items(session, items)

    summary["items"] = [
        {
            "medicine_id": str(item.medicine_id),
            "medicine_name": (
                medicines[item.medicine_id].name
                if item.medicine_id in medicines
                else None
            ),
            "batch_id": str(item.batch_id),
            "expected_quantity": pricing_service.quantity_str(item.expected_quantity),
            "counted_quantity": (
                pricing_service.quantity_str(item.counted_quantity)
                if item.counted_quantity is not None
                else None
            ),
            "variance_quantity": pricing_service.quantity_str(item.variance_quantity),
            "unit_cost": pricing_service.money_str(item.unit_cost),
            "variance_value": pricing_service.money_str(item.variance_value),
            "note": item.note,
        }
        for item in items
    ]

    return summary


# --- helpers -------------------------------------------------------------


async def _find_by_idempotency_key(
    session: AsyncSession, idempotency_key: str
) -> StockCount | None:
    """The count a previous attempt with this key already posted."""
    return (
        await session.execute(
            select(StockCount).where(StockCount.idempotency_key == idempotency_key)
        )
    ).scalar_one_or_none()


async def _require_location(session: AsyncSession, location_id: uuid.UUID) -> Location:
    """The location, or a 404."""
    location = (
        await session.execute(select(Location).where(Location.id == location_id))
    ).scalar_one_or_none()
    if location is None:
        raise ApiError(
            "not_found",
            "The stock location was not found.",
            params={"location_id": str(location_id)},
        )
    return location


async def _load_batches(
    session: AsyncSession, items: list[CountItemInput]
) -> dict[uuid.UUID, MedicineBatch]:
    """The batches the lines name, or a 404 for the ones that do not exist."""
    wanted = {item.batch_id for item in items}
    rows = (
        (
            await session.execute(
                select(MedicineBatch).where(MedicineBatch.id.in_(wanted))
            )
        )
        .scalars()
        .all()
    )
    found = {row.id: row for row in rows}

    missing = wanted - set(found)
    if missing:
        raise ApiError(
            "batch.not_found",
            "One of the batches was not found.",
            params={"batch_id": str(sorted(str(value) for value in missing)[0])},
        )
    return found


async def _load_batches_for_items(
    session: AsyncSession, items: list[StockCountItem]
) -> dict[uuid.UUID, MedicineBatch]:
    """The batches the stored lines name."""
    wanted = {item.batch_id for item in items}
    if not wanted:
        return {}
    rows = (
        (
            await session.execute(
                select(MedicineBatch).where(MedicineBatch.id.in_(wanted))
            )
        )
        .scalars()
        .all()
    )
    return {row.id: row for row in rows}


async def _load_medicines(
    session: AsyncSession, items: list[CountItemInput]
) -> dict[uuid.UUID, Medicine]:
    """The medicines the lines name, or a 404 for the ones that do not exist."""
    wanted = {item.medicine_id for item in items}
    rows = (
        (await session.execute(select(Medicine).where(Medicine.id.in_(wanted))))
        .scalars()
        .all()
    )
    found = {row.id: row for row in rows}

    missing = wanted - set(found)
    if missing:
        raise ApiError(
            "not_found",
            "One of the medicines was not found.",
            params={"medicine_id": str(sorted(str(value) for value in missing)[0])},
        )
    return found


async def _load_medicines_for_items(
    session: AsyncSession, items: list[StockCountItem]
) -> dict[uuid.UUID, Medicine]:
    """The medicines the stored lines name."""
    wanted = {item.medicine_id for item in items}
    if not wanted:
        return {}
    rows = (
        (await session.execute(select(Medicine).where(Medicine.id.in_(wanted))))
        .scalars()
        .all()
    )
    return {row.id: row for row in rows}


async def _load_items(session: AsyncSession, count: StockCount) -> list[StockCountItem]:
    """The count's lines, in the order they were written."""
    rows = (
        (
            await session.execute(
                select(StockCountItem)
                .where(StockCountItem.stock_count_id == count.id)
                .order_by(StockCountItem.created_at, StockCountItem.id)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def _system_quantities(
    session: AsyncSession,
    items: list[StockCountItem],
    *,
    location_id: uuid.UUID,
) -> dict[uuid.UUID, Decimal]:
    """What the system believed the shelf held, per batch.

    This is the **snapshot** the variance is measured against. It is read
    under `FOR UPDATE`, so the shelf cannot move between the reading and
    the posting.
    """
    wanted = {item.batch_id for item in items}
    if not wanted:
        return {}

    rows = (
        (
            await session.execute(
                select(StockLevel)
                .where(
                    StockLevel.batch_id.in_(wanted),
                    StockLevel.location_id == location_id,
                )
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    return {
        row.batch_id: pricing_service.quantity(row.quantity_on_hand) for row in rows
    }


async def _summary(session: AsyncSession, count: StockCount) -> dict[str, Any]:
    """The header's figures, as the API reports them."""
    location = (
        await session.execute(select(Location).where(Location.id == count.location_id))
    ).scalar_one_or_none()

    return {
        "id": str(count.id),
        "count_number": count.count_number,
        "status": count.status,
        "location_id": str(count.location_id),
        "location_name": location.name if location else None,
        "count_date": count.count_date.isoformat(),
        "counted_by": str(count.counted_by) if count.counted_by else None,
        "posted_by": str(count.posted_by) if count.posted_by else None,
        "posted_at": count.posted_at.isoformat() if count.posted_at else None,
        "total_variance_quantity": pricing_service.quantity_str(
            count.total_variance_quantity
        ),
        "total_variance_value": pricing_service.money_str(count.total_variance_value),
        "notes": count.notes,
        "created_at": count.created_at.isoformat(),
    }
