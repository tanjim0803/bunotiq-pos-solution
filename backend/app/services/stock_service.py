"""The stock reads: the levels projection and the movement ledger.

Two views of the same stock, and they are deliberately different:

- `stock_levels` is the **projection** — what is on hand right now.
- `stock_movements` is the **ledger** — the append-only history of how it
  got that way.

The POS reads the projection; the Stock Levels page reads it too; the
history a pharmacist is asked about comes from the ledger. The ledger is
never edited — a mistake is a correcting movement, not an edit.
"""

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.locations import Location
from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.stock_levels import StockLevel
from app.models.stock_movements import StockMovement
from app.services import stock_status_service

#: The stock statuses a stock row can be filtered by (api-contracts §4.1).
#: The definitions live in `stock_status_service`, so the medicine list,
#: the stock list and the dashboard all read **one** "low stock".
STOCK_STATUS_IN_STOCK = stock_status_service.STOCK_STATUS_IN_STOCK
STOCK_STATUS_LOW = stock_status_service.STOCK_STATUS_LOW
STOCK_STATUS_OUT_OF_STOCK = stock_status_service.STOCK_STATUS_OUT_OF_STOCK


def _money_str(value: Decimal | None) -> str:
    """A `NUMERIC(14,2)` as the string the contract shows.

    Money travels as a string, never a float: `110.00` is not `110.0`, and
    a float would round the amount the customer pays.
    """
    if value is None:
        return "0.00"
    return f"{value:.2f}"


def _quantity_str(value: Decimal | None) -> str:
    """A `NUMERIC(14,3)` as the string the contract shows.

    Quantities are `NUMERIC(14,3)` — the shelf holds fractions of a unit.
    """
    if value is None:
        return "0.000"
    return f"{value:.3f}"


def _business_today() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka).

    A business date is a calendar day in Dhaka, not in UTC — a batch that
    expires "today" must already read as expired for the cashier at 08:00
    local, when it is still yesterday in UTC (spec §4).
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


async def list_stock_levels(
    session: AsyncSession,
    *,
    location_id: uuid.UUID | None = None,
    medicine_id: uuid.UUID | None = None,
    category_id: uuid.UUID | None = None,
    batch_status: str | None = None,
    stock_status: stock_status_service.StockStatus | None = None,
    expiry_before: date | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The stock levels, with the filters the contract names.

    On-hand, reserved and available are returned as **three distinct
    figures**. The reserved column the POS ignores today (F-32) is served
    here, so the frontend can show it and the POS can honour it.

    **The `low` filter reads differently from the medicine list's.** A row
    here is a (batch, location) pair, not a medicine, so "low" selects
    the **rows of a low medicine** rather than one line per medicine. The
    threshold is still the medicine's own `reorder_level`, compared with
    the medicine's total available summed over every batch — the same
    definition `stock_status_service` gives the medicine list and the
    dashboard. Two lists, one definition: the filter and the dashboard's
    `low_stock_count` cannot drift.
    """
    statement = (
        select(StockLevel, MedicineBatch, Medicine, Location)
        .join(MedicineBatch, StockLevel.batch_id == MedicineBatch.id)
        .join(Medicine, MedicineBatch.medicine_id == Medicine.id)
        .join(Location, StockLevel.location_id == Location.id)
    )

    if location_id is not None:
        statement = statement.where(StockLevel.location_id == location_id)
    if medicine_id is not None:
        statement = statement.where(MedicineBatch.medicine_id == medicine_id)
    if category_id is not None:
        statement = statement.where(Medicine.category_id == category_id)
    if batch_status is not None:
        statement = statement.where(MedicineBatch.status == batch_status)
    if expiry_before is not None:
        statement = statement.where(MedicineBatch.expiry_date <= expiry_before)

    if stock_status == STOCK_STATUS_IN_STOCK:
        statement = statement.where(StockLevel.quantity_available > 0)
    elif stock_status == STOCK_STATUS_OUT_OF_STOCK:
        statement = statement.where(StockLevel.quantity_available <= 0)
    elif stock_status == STOCK_STATUS_LOW:
        # The shared definition, applied to a list whose **grain is
        # different** from the medicine list's.
        #
        # The medicine list is one line per medicine, so "low" is a
        # verdict on the medicine. This list is one line per (batch,
        # location) — the shelf, not the summary — so "low" selects the
        # **rows of a low medicine**: a low medicine with two batches in
        # two locations gives two rows, because both shelves hold stock
        # of something that needs reordering.
        #
        # The rows with nothing on them are **not** returned. A row of
        # zero stock is an out-of-stock row, and `out_of_stock` already
        # answers for those; returning them here too would put the same
        # medicine in two filters and make the two disagree.
        statement = statement.where(
            Medicine.id.in_(stock_status_service.low_stock_medicine_ids()),
            StockLevel.quantity_available > 0,
        )

    statement = statement.order_by(
        Medicine.name, MedicineBatch.expiry_date, StockLevel.location_id
    )

    count_statement = (
        statement.with_only_columns(func.count().over().label("total"))
        .limit(None)
        .offset(None)
        .subquery()
    )
    total = await session.scalar(select(func.count()).select_from(count_statement))

    offset = (page - 1) * page_size
    result = await session.execute(statement.offset(offset).limit(page_size))

    today = _business_today()
    rows: list[dict[str, Any]] = []
    for level, batch, medicine, location in result.all():
        is_expired = batch.expiry_date < today
        rows.append(
            {
                "id": str(level.id),
                "batch": {
                    "id": str(batch.id),
                    "batch_number": batch.batch_number,
                    "expiry_date": batch.expiry_date.isoformat(),
                    "status": batch.status,
                    "is_expired": is_expired,
                    "selling_price": _money_str(batch.selling_price),
                    "unit_cost": _money_str(batch.unit_cost),
                },
                "medicine": {
                    "id": str(medicine.id),
                    "medicine_code": medicine.medicine_code,
                    "name": medicine.name,
                    "generic_name": medicine.generic_name,
                },
                "location": {
                    "id": str(location.id),
                    "code": location.code,
                    "name": location.name,
                },
                "quantity_on_hand": _quantity_str(level.quantity_on_hand),
                "quantity_reserved": _quantity_str(level.quantity_reserved),
                "quantity_available": _quantity_str(level.quantity_available),
                "last_counted_at": (
                    level.last_counted_at.isoformat() if level.last_counted_at else None
                ),
            }
        )

    return rows, int(total or 0)


async def list_batch_movements(
    session: AsyncSession,
    batch_id: uuid.UUID,
    *,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[dict[str, Any]], int]:
    """The ledger for one batch, newest first.

    The append-only history (api-contracts §4.2). Each movement carries
    the balance before and after, so the history reconstructs without
    reference to the projection.
    """
    statement = select(StockMovement).where(StockMovement.batch_id == batch_id)

    count_statement = (
        statement.with_only_columns(func.count().over().label("total"))
        .limit(None)
        .offset(None)
        .subquery()
    )
    total = await session.scalar(select(func.count()).select_from(count_statement))

    offset = (page - 1) * page_size
    result = await session.execute(
        statement.order_by(StockMovement.occurred_at.desc(), StockMovement.id)
        .offset(offset)
        .limit(page_size)
    )

    rows: list[dict[str, Any]] = []
    for movement in result.scalars().all():
        rows.append(
            {
                "id": str(movement.id),
                "movement_type": movement.movement_type,
                "batch_id": str(movement.batch_id),
                "location_id": str(movement.location_id),
                "quantity_delta": _quantity_str(movement.quantity_delta),
                "quantity_before": _quantity_str(movement.quantity_before),
                "quantity_after": _quantity_str(movement.quantity_after),
                "unit_cost_snapshot": _money_str(movement.unit_cost_snapshot),
                "reference_type": movement.reference_type,
                "reference_id": (
                    str(movement.reference_id) if movement.reference_id else None
                ),
                "reference_number": movement.reference_number,
                "occurred_at": movement.occurred_at.isoformat(),
                "actor_id": str(movement.actor_id) if movement.actor_id else None,
                "device_id": str(movement.device_id) if movement.device_id else None,
                "notes": movement.notes,
            }
        )

    return rows, int(total or 0)


async def batch_exists(session: AsyncSession, batch_id: uuid.UUID) -> bool:
    """Whether a batch exists."""
    result = await session.execute(
        select(MedicineBatch.id).where(MedicineBatch.id == batch_id)
    )
    return result.scalar_one_or_none() is not None


async def list_expiring_batches(
    session: AsyncSession,
    *,
    within_days: int = 90,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The batches that expire soon.

    The expiry report's read. Only the batches still marked `active` are
    returned — an expired batch has already been written off.
    """
    horizon = _business_today().replace() + _days(within_days)

    statement = (
        select(MedicineBatch, Medicine, StockLevel)
        .join(Medicine, MedicineBatch.medicine_id == Medicine.id)
        .outerjoin(StockLevel, StockLevel.batch_id == MedicineBatch.id)
        .where(
            MedicineBatch.status == "active",
            MedicineBatch.is_active.is_(True),
            MedicineBatch.expiry_date <= horizon,
            MedicineBatch.expiry_date >= _business_today(),
        )
        .order_by(MedicineBatch.expiry_date, Medicine.name)
    )

    count_statement = (
        statement.with_only_columns(func.count().over().label("total"))
        .limit(None)
        .offset(None)
        .subquery()
    )
    total = await session.scalar(select(func.count()).select_from(count_statement))

    offset = (page - 1) * page_size
    result = await session.execute(statement.offset(offset).limit(page_size))

    today = _business_today()
    rows: list[dict[str, Any]] = []
    for batch, medicine, level in result.all():
        rows.append(
            {
                "id": str(batch.id),
                "batch_number": batch.batch_number,
                "expiry_date": batch.expiry_date.isoformat(),
                "days_remaining": (batch.expiry_date - today).days,
                "medicine": {
                    "id": str(medicine.id),
                    "medicine_code": medicine.medicine_code,
                    "name": medicine.name,
                    "generic_name": medicine.generic_name,
                },
                "quantity_on_hand": _quantity_str(
                    level.quantity_on_hand if level is not None else None
                ),
                "quantity_available": _quantity_str(
                    level.quantity_available if level is not None else None
                ),
            }
        )

    return rows, int(total or 0)


def _days(count: int) -> Any:
    """A `timedelta` of `count` days."""
    from datetime import timedelta

    return timedelta(days=count)


async def list_locations(session: AsyncSession) -> list[dict[str, Any]]:
    """Every stock location."""
    result = await session.execute(
        select(Location)
        .where(Location.is_active.is_(True))
        .order_by(Location.is_default.desc(), Location.name)
    )
    return [
        {
            "id": str(location.id),
            "code": location.code,
            "name": location.name,
            "type": location.type,
            "is_default": location.is_default,
        }
        for location in result.scalars().all()
    ]
