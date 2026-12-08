"""The stock adjustment — "the shelf does not hold what the system thinks".

An adjustment is the first of the **three stock writes**. It is created
**posted**: there is no draft adjustment, because an adjustment that has
not moved anything yet is a piece of paper, and a piece of paper is not a
stock event.

**The type decides the direction.** `addition` and `restock` increase the
quantity; `subtraction`, `expiry` and `damage` decrease it. The type is
`CHECK`-constrained in the database and checked again here, and the two
cannot drift because the vocabulary lives in one place
(`app.models.stock_adjustments`).

**The quantity on the wire is positive; the direction comes from the
type.** A client asking for a subtraction of 2 sends `quantity: 2.000`
and `adjustment_type: "subtraction"`. The signed delta the ledger carries
is computed here. This is deliberate: a client that sent `-2` would be
asking the server to work out whether a negative quantity means "remove
two" or "add minus two", and the answer would depend on the type — two
readings of one field, which is how a sign error becomes a stock error.

**`quantity_before` and `quantity_after` are recomputed server-side.**
They are the figures the locked `stock_levels` row held before and after,
and a client that sent its own would be asking the server to believe a
number it can check.

**A posted adjustment is never edited.** A mistake is a second, opposite
adjustment. The database refuses the edit (migration `0014`), and this
service never offers one.
"""

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.locations import Location
from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.stock_adjustment_items import StockAdjustmentItem
from app.models.stock_adjustments import (
    ADJUSTMENT_REASON_CODES,
    ADJUSTMENT_STATUS_DRAFT,
    ADJUSTMENT_STATUS_POSTED,
    ADJUSTMENT_TYPE_DECREASING,
    ADJUSTMENT_TYPE_INCREASING,
    ADJUSTMENT_TYPES,
    StockAdjustment,
)
from app.models.stock_movements import (
    MOVEMENT_ADJUSTMENT_ADDITION,
    MOVEMENT_ADJUSTMENT_DAMAGE,
    MOVEMENT_ADJUSTMENT_EXPIRY,
    MOVEMENT_ADJUSTMENT_RESTOCK,
    MOVEMENT_ADJUSTMENT_SUBTRACTION,
    REFERENCE_STOCK_ADJUSTMENT,
)
from app.services import (
    audit_service,
    number_sequence_service,
    pricing_service,
    stock_write_service,
)

#: The number sequence for `ADJ-{YYYY}-{NNNN}`.
SEQUENCE_KEY = "stock_adjustment"

#: Which movement type each adjustment type produces.
_MOVEMENT_TYPES = {
    "addition": MOVEMENT_ADJUSTMENT_ADDITION,
    "subtraction": MOVEMENT_ADJUSTMENT_SUBTRACTION,
    "expiry": MOVEMENT_ADJUSTMENT_EXPIRY,
    "damage": MOVEMENT_ADJUSTMENT_DAMAGE,
    "restock": MOVEMENT_ADJUSTMENT_RESTOCK,
}


@dataclass(frozen=True)
class AdjustmentItemInput:
    """One line of the adjustment, as the client sent it."""

    medicine_id: uuid.UUID
    batch_id: uuid.UUID
    #: The magnitude of the change. **Positive** — the direction comes
    #: from the adjustment's type.
    quantity: Decimal
    reason_note: str | None = None


@dataclass(frozen=True)
class AdjustmentCreateInput:
    """A whole adjustment, as the client sent it."""

    location_id: uuid.UUID
    adjustment_type: str
    reason_code: str
    reason_note: str | None
    business_date: date
    items: list[AdjustmentItemInput]


async def create_adjustment(
    session: AsyncSession,
    payload: AdjustmentCreateInput,
    *,
    created_by: uuid.UUID,
    idempotency_key: str,
) -> tuple[StockAdjustment, bool]:
    """Post an adjustment.

    Returns the adjustment and whether it already existed. A repeat of the
    same `Idempotency-Key` returns the **original** adjustment rather than
    posting a second one, and the caller answers `200` rather than `201`.
    """
    existing = await _find_by_idempotency_key(session, idempotency_key)
    if existing is not None:
        return existing, True

    _validate_type(payload.adjustment_type)
    _validate_reason_code(payload.reason_code)

    if not payload.items:
        raise ApiError(
            "validation.failed",
            "An adjustment needs at least one line.",
            params={"field": "items"},
        )

    await _require_location(session, payload.location_id)

    increasing = payload.adjustment_type in ADJUSTMENT_TYPE_INCREASING
    decreasing = payload.adjustment_type in ADJUSTMENT_TYPE_DECREASING
    if not (increasing or decreasing):
        raise ApiError(
            "validation.failed",
            "That adjustment type is not one the server knows.",
            params={"adjustment_type": payload.adjustment_type},
        )

    # The batches are read before the header is written, so a request
    # naming a batch that does not exist fails without leaving a header
    # behind.
    batches = await _load_batches(session, payload.items)
    await _load_medicines(session, payload.items)

    number = await number_sequence_service.next_number(session, SEQUENCE_KEY)

    adjustment = StockAdjustment(
        adjustment_number=number,
        location_id=payload.location_id,
        adjustment_type=payload.adjustment_type,
        reason_code=payload.reason_code,
        reason_note=payload.reason_note,
        status=ADJUSTMENT_STATUS_DRAFT,
        business_date=payload.business_date,
        total_quantity=pricing_service.quantity(None),
        total_value=pricing_service.money(None),
        idempotency_key=idempotency_key,
        created_by=created_by,
        approved_by=None,
    )
    session.add(adjustment)
    await session.flush()

    movement_type = _MOVEMENT_TYPES[payload.adjustment_type]
    sign = Decimal("1") if increasing else Decimal("-1")

    writes: list[stock_write_service.StockWrite] = []
    planned: list[tuple[AdjustmentItemInput, Decimal, Decimal]] = []

    for item in payload.items:
        batch = batches[item.batch_id]
        unit_cost = pricing_service.money(batch.unit_cost)
        delta = pricing_service.quantity(sign * item.quantity)

        writes.append(
            stock_write_service.StockWrite(
                batch_id=item.batch_id,
                location_id=payload.location_id,
                delta=delta,
                unit_cost=unit_cost,
                movement_type=movement_type,
                reference_type=REFERENCE_STOCK_ADJUSTMENT,
                reference_id=adjustment.id,
                reference_number=adjustment.adjustment_number,
                idempotency_key=f"adj:{adjustment.id}:{item.batch_id}",
                notes=item.reason_note or payload.reason_note,
            )
        )
        planned.append((item, unit_cost, delta))

    # The writes and their ledger rows land together, or not at all.
    results = await stock_write_service.apply_stock_writes(
        session,
        writes,
        actor_id=created_by,
    )

    by_pair = {
        (result.level.batch_id, result.level.location_id): result for result in results
    }

    total_quantity = pricing_service.quantity(None)
    total_value = pricing_service.money(None)

    for item, unit_cost, delta in planned:
        result = by_pair.get((item.batch_id, payload.location_id))
        quantity_before = (
            result.quantity_before if result else pricing_service.quantity(None)
        )
        quantity_after = (
            result.quantity_after if result else pricing_service.quantity(None)
        )
        line_value = pricing_service.money(abs(delta) * unit_cost)

        session.add(
            StockAdjustmentItem(
                stock_adjustment_id=adjustment.id,
                medicine_id=item.medicine_id,
                batch_id=item.batch_id,
                quantity=delta,
                quantity_before=quantity_before,
                quantity_after=quantity_after,
                unit_cost=unit_cost,
                total_value=line_value,
                reason_note=item.reason_note,
            )
        )

        total_quantity = pricing_service.quantity(total_quantity + delta)
        total_value = pricing_service.money(total_value + line_value)

    adjustment.total_quantity = total_quantity
    adjustment.total_value = total_value

    # The document is finished, so it is posted. The status is the last
    # thing that changes, because the trigger freezes the figures the
    # moment the row leaves `draft` — and the totals are only known once
    # the lines have been written.
    adjustment.status = ADJUSTMENT_STATUS_POSTED

    await session.flush()

    await audit_service.record_audit(
        session,
        action="stock_adjustment.posted",
        entity_type="stock_adjustment",
        entity_id=adjustment.id,
        actor_id=created_by,
        after_data={
            "adjustment_number": adjustment.adjustment_number,
            "adjustment_type": adjustment.adjustment_type,
            "reason_code": adjustment.reason_code,
            "location_id": str(adjustment.location_id),
            "total_quantity": pricing_service.quantity_str(total_quantity),
            "total_value": pricing_service.money_str(total_value),
            "line_count": len(payload.items),
        },
        reason=payload.reason_note,
    )

    await session.refresh(adjustment)
    return adjustment, False


async def get_adjustment(
    session: AsyncSession, adjustment_id: uuid.UUID
) -> StockAdjustment:
    """One adjustment, or a 404."""
    adjustment = (
        await session.execute(
            select(StockAdjustment).where(StockAdjustment.id == adjustment_id)
        )
    ).scalar_one_or_none()
    if adjustment is None:
        raise ApiError(
            "not_found",
            "The stock adjustment was not found.",
            params={"adjustment_id": str(adjustment_id)},
        )
    return adjustment


async def list_adjustments(
    session: AsyncSession,
    *,
    location_id: uuid.UUID | None = None,
    adjustment_type: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The adjustments, newest first."""
    statement = select(StockAdjustment)
    count_statement = select(func.count()).select_from(StockAdjustment)

    filters = []
    if location_id is not None:
        filters.append(StockAdjustment.location_id == location_id)
    if adjustment_type is not None:
        filters.append(StockAdjustment.adjustment_type == adjustment_type)
    if status is not None:
        filters.append(StockAdjustment.status == status)

    for condition in filters:
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    total = (await session.execute(count_statement)).scalar_one()

    statement = (
        statement.order_by(StockAdjustment.created_at.desc(), StockAdjustment.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await session.execute(statement)).scalars().all()

    return [await _summary(session, row) for row in rows], total


async def adjustment_detail(
    session: AsyncSession, adjustment: StockAdjustment
) -> dict[str, Any]:
    """The full adjustment, with its lines."""
    summary = await _summary(session, adjustment)

    items = (
        await session.execute(
            select(StockAdjustmentItem, Medicine)
            .join(Medicine, Medicine.id == StockAdjustmentItem.medicine_id)
            .where(StockAdjustmentItem.stock_adjustment_id == adjustment.id)
            .order_by(StockAdjustmentItem.created_at, StockAdjustmentItem.id)
        )
    ).all()

    summary["items"] = [
        {
            "medicine_id": str(item.medicine_id),
            "medicine_name": medicine.name,
            "batch_id": str(item.batch_id),
            "quantity": pricing_service.quantity_str(item.quantity),
            "quantity_before": pricing_service.quantity_str(item.quantity_before),
            "quantity_after": pricing_service.quantity_str(item.quantity_after),
            "unit_cost": pricing_service.money_str(item.unit_cost),
            "total_value": pricing_service.money_str(item.total_value),
            "reason_note": item.reason_note,
        }
        for item, medicine in items
    ]

    return summary


# --- helpers -------------------------------------------------------------


def _validate_type(adjustment_type: str) -> None:
    """Refuse a type the vocabulary does not carry."""
    if adjustment_type not in ADJUSTMENT_TYPES:
        raise ApiError(
            "validation.failed",
            "That adjustment type is not one the server knows.",
            params={
                "field": "adjustment_type",
                "allowed": ", ".join(ADJUSTMENT_TYPES),
            },
        )


def _validate_reason_code(reason_code: str) -> None:
    """Refuse a reason code the vocabulary does not carry."""
    if reason_code not in ADJUSTMENT_REASON_CODES:
        raise ApiError(
            "validation.failed",
            "That reason code is not one the server knows.",
            params={
                "field": "reason_code",
                "allowed": ", ".join(ADJUSTMENT_REASON_CODES),
            },
        )


async def _find_by_idempotency_key(
    session: AsyncSession, idempotency_key: str
) -> StockAdjustment | None:
    """The adjustment a previous attempt with this key already made."""
    return (
        await session.execute(
            select(StockAdjustment).where(
                StockAdjustment.idempotency_key == idempotency_key
            )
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
    session: AsyncSession, items: list[AdjustmentItemInput]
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


async def _load_medicines(
    session: AsyncSession, items: list[AdjustmentItemInput]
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


async def _summary(
    session: AsyncSession, adjustment: StockAdjustment
) -> dict[str, Any]:
    """The header's figures, as the API reports them."""
    location = (
        await session.execute(
            select(Location).where(Location.id == adjustment.location_id)
        )
    ).scalar_one_or_none()

    return {
        "id": str(adjustment.id),
        "adjustment_number": adjustment.adjustment_number,
        "status": adjustment.status,
        "adjustment_type": adjustment.adjustment_type,
        "reason_code": adjustment.reason_code,
        "reason_note": adjustment.reason_note,
        "location_id": str(adjustment.location_id),
        "location_name": location.name if location else None,
        "business_date": adjustment.business_date.isoformat(),
        "total_quantity": pricing_service.quantity_str(adjustment.total_quantity),
        "total_value": pricing_service.money_str(adjustment.total_value),
        "created_by": str(adjustment.created_by),
        "approved_by": (
            str(adjustment.approved_by) if adjustment.approved_by else None
        ),
        "created_at": adjustment.created_at.isoformat(),
    }
