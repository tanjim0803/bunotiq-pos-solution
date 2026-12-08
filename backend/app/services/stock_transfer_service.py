"""The stock transfer — one document saying a quantity left and arrived.

A transfer is the second of the **three stock writes**, and it is the only
one that is **two-phase**, because a transfer is not instantaneous in a
pharmacy: the goods leave the source shelf, they are on a trolley, and
then they are on the other shelf.

- `POST /stock-transfers` creates the document in `draft` and **checks
  the source can cover it**, without moving anything.
- `POST /stock-transfers/{id}/dispatch` writes the `transfer_out`
  movement at the source. The quantity leaves the source's on-hand and
  sits in transit.
- `POST /stock-transfers/{id}/receive` writes the `transfer_in` movement
  at the destination.

**The two movements are equal and opposite**, so the total across the two
locations is conserved. The transfer document is the single thing that
says so, and the two rows in the ledger are its proof.

**Dispatch and receipt are separately idempotent.** A retry of the
dispatch returns the transfer that was already dispatched; it does not
take the stock out twice. The two phases have their own keys, derived
from the transfer's own, because the ledger's `idempotency_key` is a
single column and the two phases must not collide.

**A transfer to the same location is refused.** The database says so too
(`CHECK (from_location_id <> to_location_id)`), because a transfer that
goes nowhere is not a transfer.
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
from app.models.stock_movements import (
    MOVEMENT_TRANSFER_IN,
    MOVEMENT_TRANSFER_OUT,
    REFERENCE_STOCK_TRANSFER,
)
from app.models.stock_transfer_items import StockTransferItem
from app.models.stock_transfers import (
    TRANSFER_STATUS_DISPATCHED,
    TRANSFER_STATUS_DRAFT,
    TRANSFER_STATUS_IN_TRANSIT,
    TRANSFER_STATUS_RECEIVED,
    StockTransfer,
)
from app.models.units import Unit
from app.services import (
    audit_service,
    number_sequence_service,
    pricing_service,
    stock_write_service,
)

#: The number sequence for `TRF-{YYYY}-{NNNN}`.
SEQUENCE_KEY = "stock_transfer"


@dataclass(frozen=True)
class TransferItemInput:
    """One line of the transfer, as the client sent it."""

    medicine_id: uuid.UUID
    batch_id: uuid.UUID
    quantity: Decimal
    unit_id: uuid.UUID


@dataclass(frozen=True)
class TransferCreateInput:
    """A whole transfer, as the client sent it."""

    from_location_id: uuid.UUID
    to_location_id: uuid.UUID
    transfer_date: date
    items: list[TransferItemInput]
    notes: str | None = None


async def create_transfer(
    session: AsyncSession,
    payload: TransferCreateInput,
    *,
    created_by: uuid.UUID,
    idempotency_key: str,
) -> tuple[StockTransfer, bool]:
    """Create a transfer in `draft`.

    Nothing moves yet. The document records what is to be moved, and the
    source is checked so that a transfer that could never be dispatched
    is refused while it is still cheap to refuse.
    """
    existing = await _find_by_idempotency_key(session, idempotency_key)
    if existing is not None:
        return existing, True

    if payload.from_location_id == payload.to_location_id:
        raise ApiError(
            "stock.location_mismatch",
            "A transfer must have two different locations.",
            params={
                "from_location_id": str(payload.from_location_id),
                "to_location_id": str(payload.to_location_id),
            },
        )

    if not payload.items:
        raise ApiError(
            "validation.failed",
            "A transfer needs at least one line.",
            params={"field": "items"},
        )

    await _require_location(session, payload.from_location_id)
    await _require_location(session, payload.to_location_id)

    batches = await _load_batches(session, payload.items)
    await _load_medicines(session, payload.items)
    await _load_units(session, payload.items)

    # The source must be able to cover the transfer. This is a **read**
    # here — the lock is taken when the transfer is dispatched, because
    # that is when the stock actually leaves.
    for item in payload.items:
        available = await _source_available(
            session, batch_id=item.batch_id, location_id=payload.from_location_id
        )
        if available < pricing_service.quantity(item.quantity):
            raise ApiError(
                "stock.insufficient",
                "There is not enough stock at the source location for that transfer.",
                params={
                    "batch_id": str(item.batch_id),
                    "location_id": str(payload.from_location_id),
                    "available": pricing_service.quantity_str(available),
                    "requested": pricing_service.quantity_str(item.quantity),
                },
            )

    number = await number_sequence_service.next_number(session, SEQUENCE_KEY)

    transfer = StockTransfer(
        transfer_number=number,
        from_location_id=payload.from_location_id,
        to_location_id=payload.to_location_id,
        status=TRANSFER_STATUS_DRAFT,
        transfer_date=payload.transfer_date,
        total_quantity=pricing_service.quantity(None),
        total_value=pricing_service.money(None),
        notes=payload.notes,
        idempotency_key=idempotency_key,
        created_by=created_by,
    )
    session.add(transfer)
    await session.flush()

    total_quantity = pricing_service.quantity(None)
    total_value = pricing_service.money(None)

    for item in payload.items:
        batch = batches[item.batch_id]
        unit_cost = pricing_service.money(batch.unit_cost)
        quantity = pricing_service.quantity(item.quantity)
        line_total = pricing_service.money(quantity * unit_cost)

        session.add(
            StockTransferItem(
                stock_transfer_id=transfer.id,
                medicine_id=item.medicine_id,
                batch_id=item.batch_id,
                quantity=quantity,
                quantity_received=pricing_service.quantity(None),
                unit_id=item.unit_id,
                unit_cost=unit_cost,
                line_total=line_total,
            )
        )

        total_quantity = pricing_service.quantity(total_quantity + quantity)
        total_value = pricing_service.money(total_value + line_total)

    transfer.total_quantity = total_quantity
    transfer.total_value = total_value

    await session.flush()

    await audit_service.record_audit(
        session,
        action="stock_transfer.created",
        entity_type="stock_transfer",
        entity_id=transfer.id,
        actor_id=created_by,
        after_data={
            "transfer_number": transfer.transfer_number,
            "from_location_id": str(transfer.from_location_id),
            "to_location_id": str(transfer.to_location_id),
            "total_quantity": pricing_service.quantity_str(total_quantity),
            "total_value": pricing_service.money_str(total_value),
            "line_count": len(payload.items),
        },
        reason=payload.notes,
    )

    await session.refresh(transfer)
    return transfer, False


async def dispatch_transfer(
    session: AsyncSession,
    transfer_id: uuid.UUID,
    *,
    actor_id: uuid.UUID,
    idempotency_key: str,
) -> tuple[StockTransfer, bool]:
    """Dispatch a transfer: the quantity leaves the source.

    The `transfer_out` movements are written and the source's on-hand
    drops. The quantity is now in transit — it is on a trolley, not on
    either shelf — and the `transfer_in` movement is written when the
    transfer is received.

    **A retry is a retry; a second dispatch is a mistake.** The two are
    told apart by the `Idempotency-Key`: a repeat of the key that
    dispatched this transfer returns the transfer that was already
    dispatched, and a **different** key is refused with
    `stock_transfer.not_dispatchable`. The key the dispatch was made with
    is recorded on the ledger row, which is where the comparison reads it
    from.
    """
    transfer = await get_transfer(session, transfer_id)

    if transfer.status in (TRANSFER_STATUS_DISPATCHED, TRANSFER_STATUS_IN_TRANSIT):
        if await _phase_key_matches(
            session,
            transfer_id=transfer.id,
            phase="out",
            idempotency_key=idempotency_key,
        ):
            return transfer, True
        raise ApiError(
            "stock_transfer.not_dispatchable",
            "That transfer has already been dispatched.",
            params={
                "transfer_number": transfer.transfer_number,
                "status": transfer.status,
            },
        )
    if transfer.status != TRANSFER_STATUS_DRAFT:
        raise ApiError(
            "stock_transfer.not_dispatchable",
            "That transfer cannot be dispatched from its current state.",
            params={
                "transfer_number": transfer.transfer_number,
                "status": transfer.status,
            },
        )

    items = await _load_items(session, transfer)
    batches = await _load_batches_for_items(session, items)

    writes: list[stock_write_service.StockWrite] = []
    for item in items:
        batch = batches[item.batch_id]
        writes.append(
            stock_write_service.StockWrite(
                batch_id=item.batch_id,
                location_id=transfer.from_location_id,
                delta=pricing_service.quantity(-item.quantity),
                unit_cost=pricing_service.money(batch.unit_cost),
                movement_type=MOVEMENT_TRANSFER_OUT,
                reference_type=REFERENCE_STOCK_TRANSFER,
                reference_id=transfer.id,
                reference_number=transfer.transfer_number,
                idempotency_key=f"trf:{transfer.id}:out:{idempotency_key}",
                notes=transfer.notes,
            )
        )

    await stock_write_service.apply_stock_writes(session, writes, actor_id=actor_id)

    transfer.status = TRANSFER_STATUS_DISPATCHED
    transfer.dispatched_at = _now()
    await session.flush()

    await audit_service.record_audit(
        session,
        action="stock_transfer.dispatched",
        entity_type="stock_transfer",
        entity_id=transfer.id,
        actor_id=actor_id,
        before_data={"status": TRANSFER_STATUS_DRAFT},
        after_data={"status": transfer.status},
    )

    await session.refresh(transfer)
    return transfer, False


async def receive_transfer(
    session: AsyncSession,
    transfer_id: uuid.UUID,
    *,
    actor_id: uuid.UUID,
    idempotency_key: str,
) -> tuple[StockTransfer, bool]:
    """Receive a transfer: the quantity arrives at the destination.

    The `transfer_in` movements are written and the destination's on-hand
    rises by the same amount the source lost, so the total across the two
    locations is unchanged.
    """
    transfer = await get_transfer(session, transfer_id)

    if transfer.status == TRANSFER_STATUS_RECEIVED:
        if await _phase_key_matches(
            session,
            transfer_id=transfer.id,
            phase="in",
            idempotency_key=idempotency_key,
        ):
            return transfer, True
        raise ApiError(
            "stock_transfer.not_receivable",
            "That transfer has already been received.",
            params={
                "transfer_number": transfer.transfer_number,
                "status": transfer.status,
            },
        )
    if transfer.status not in (
        TRANSFER_STATUS_DISPATCHED,
        TRANSFER_STATUS_IN_TRANSIT,
    ):
        raise ApiError(
            "stock_transfer.not_receivable",
            "That transfer cannot be received from its current state.",
            params={
                "transfer_number": transfer.transfer_number,
                "status": transfer.status,
            },
        )

    items = await _load_items(session, transfer)
    batches = await _load_batches_for_items(session, items)

    writes: list[stock_write_service.StockWrite] = []
    for item in items:
        batch = batches[item.batch_id]
        writes.append(
            stock_write_service.StockWrite(
                batch_id=item.batch_id,
                location_id=transfer.to_location_id,
                delta=pricing_service.quantity(item.quantity),
                unit_cost=pricing_service.money(batch.unit_cost),
                movement_type=MOVEMENT_TRANSFER_IN,
                reference_type=REFERENCE_STOCK_TRANSFER,
                reference_id=transfer.id,
                reference_number=transfer.transfer_number,
                idempotency_key=f"trf:{transfer.id}:in:{idempotency_key}",
                notes=transfer.notes,
            )
        )

    await stock_write_service.apply_stock_writes(session, writes, actor_id=actor_id)

    # The receipt figure is written **before** the header moves, and the
    # flush is explicit. The line guard freezes a line once its parent
    # document has left `draft`, and the parent is still `dispatched`
    # here — so the write is allowed, and the flush puts it in the
    # database before the status flips and freezes it.
    for item in items:
        item.quantity_received = pricing_service.quantity(item.quantity)
    await session.flush()

    previous_status = transfer.status

    transfer.status = TRANSFER_STATUS_RECEIVED
    transfer.received_at = _now()
    await session.flush()

    await audit_service.record_audit(
        session,
        action="stock_transfer.received",
        entity_type="stock_transfer",
        entity_id=transfer.id,
        actor_id=actor_id,
        before_data={"status": previous_status},
        after_data={"status": transfer.status},
    )

    await session.refresh(transfer)
    return transfer, False


async def get_transfer(session: AsyncSession, transfer_id: uuid.UUID) -> StockTransfer:
    """One transfer, or a 404."""
    transfer = (
        await session.execute(
            select(StockTransfer).where(StockTransfer.id == transfer_id)
        )
    ).scalar_one_or_none()
    if transfer is None:
        raise ApiError(
            "stock_transfer.not_found",
            "The stock transfer was not found.",
            params={"transfer_id": str(transfer_id)},
        )
    return transfer


async def list_transfers(
    session: AsyncSession,
    *,
    from_location_id: uuid.UUID | None = None,
    to_location_id: uuid.UUID | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The transfers, newest first."""
    statement = select(StockTransfer)
    count_statement = select(func.count()).select_from(StockTransfer)

    filters = []
    if from_location_id is not None:
        filters.append(StockTransfer.from_location_id == from_location_id)
    if to_location_id is not None:
        filters.append(StockTransfer.to_location_id == to_location_id)
    if status is not None:
        filters.append(StockTransfer.status == status)

    for condition in filters:
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    total = (await session.execute(count_statement)).scalar_one()

    statement = (
        statement.order_by(StockTransfer.created_at.desc(), StockTransfer.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await session.execute(statement)).scalars().all()

    return [await _summary(session, row) for row in rows], total


async def transfer_detail(
    session: AsyncSession, transfer: StockTransfer
) -> dict[str, Any]:
    """The full transfer, with its lines."""
    summary = await _summary(session, transfer)

    items = await _load_items(session, transfer)
    medicines = await _load_medicines_for_items(session, items)

    summary["items"] = [
        {
            "medicine_id": str(item.medicine_id),
            "medicine_name": medicines[item.medicine_id].name
            if item.medicine_id in medicines
            else None,
            "batch_id": str(item.batch_id),
            "quantity": pricing_service.quantity_str(item.quantity),
            "quantity_received": pricing_service.quantity_str(item.quantity_received),
            "unit_id": str(item.unit_id),
            "unit_cost": pricing_service.money_str(item.unit_cost),
            "line_total": pricing_service.money_str(item.line_total),
        }
        for item in items
    ]

    return summary


# --- helpers -------------------------------------------------------------


def _now() -> Any:
    """The current instant, in UTC."""
    from datetime import UTC, datetime

    return datetime.now(UTC)


async def _find_by_idempotency_key(
    session: AsyncSession, idempotency_key: str
) -> StockTransfer | None:
    """The transfer a previous attempt with this key already made."""
    return (
        await session.execute(
            select(StockTransfer).where(
                StockTransfer.idempotency_key == idempotency_key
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


async def _phase_key_matches(
    session: AsyncSession,
    *,
    transfer_id: uuid.UUID,
    phase: str,
    idempotency_key: str,
) -> bool:
    """Whether this phase was already done with this very key.

    A transfer has two phases, and each is separately idempotent. The
    ledger's `idempotency_key` on the movement row carries the caller's
    key, so the question "was this the same request?" is answered by
    reading it back.

    The answer decides what a second call means. The **same** key is a
    retry, and the caller gets the document that already exists. A
    **different** key is a new request, and a new request against a
    document that has already moved is a mistake, not a retry.
    """
    from app.models.stock_movements import StockMovement

    prefix = f"trf:{transfer_id}:{phase}:{idempotency_key}"
    row = (
        await session.execute(
            select(StockMovement.id)
            .where(
                StockMovement.reference_id == transfer_id,
                StockMovement.idempotency_key.like(f"{prefix}%"),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    return row is not None


async def _source_available(
    session: AsyncSession, *, batch_id: uuid.UUID, location_id: uuid.UUID
) -> Decimal:
    """What the source location holds of a batch."""
    from app.models.stock_levels import StockLevel

    level = (
        await session.execute(
            select(StockLevel).where(
                StockLevel.batch_id == batch_id,
                StockLevel.location_id == location_id,
            )
        )
    ).scalar_one_or_none()
    if level is None:
        return pricing_service.quantity(None)
    return pricing_service.quantity(level.quantity_on_hand)


async def _load_batches(
    session: AsyncSession, items: list[TransferItemInput]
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
    session: AsyncSession, items: list[StockTransferItem]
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
    session: AsyncSession, items: list[TransferItemInput]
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
    session: AsyncSession, items: list[StockTransferItem]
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


async def _load_units(
    session: AsyncSession, items: list[TransferItemInput]
) -> dict[uuid.UUID, Unit]:
    """The units the lines name, or a 404 for the ones that do not exist."""
    wanted = {item.unit_id for item in items}
    rows = (
        (await session.execute(select(Unit).where(Unit.id.in_(wanted)))).scalars().all()
    )
    found = {row.id: row for row in rows}

    missing = wanted - set(found)
    if missing:
        raise ApiError(
            "not_found",
            "One of the units was not found.",
            params={"unit_id": str(sorted(str(value) for value in missing)[0])},
        )
    return found


async def _load_items(
    session: AsyncSession, transfer: StockTransfer
) -> list[StockTransferItem]:
    """The transfer's lines, in the order they were written."""
    rows = (
        (
            await session.execute(
                select(StockTransferItem)
                .where(StockTransferItem.stock_transfer_id == transfer.id)
                .order_by(StockTransferItem.created_at, StockTransferItem.id)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def _summary(session: AsyncSession, transfer: StockTransfer) -> dict[str, Any]:
    """The header's figures, as the API reports them."""
    source = (
        await session.execute(
            select(Location).where(Location.id == transfer.from_location_id)
        )
    ).scalar_one_or_none()
    destination = (
        await session.execute(
            select(Location).where(Location.id == transfer.to_location_id)
        )
    ).scalar_one_or_none()

    return {
        "id": str(transfer.id),
        "transfer_number": transfer.transfer_number,
        "status": transfer.status,
        "from_location_id": str(transfer.from_location_id),
        "from_location_name": source.name if source else None,
        "to_location_id": str(transfer.to_location_id),
        "to_location_name": destination.name if destination else None,
        "transfer_date": transfer.transfer_date.isoformat(),
        "dispatched_at": (
            transfer.dispatched_at.isoformat() if transfer.dispatched_at else None
        ),
        "received_at": (
            transfer.received_at.isoformat() if transfer.received_at else None
        ),
        "total_quantity": pricing_service.quantity_str(transfer.total_quantity),
        "total_value": pricing_service.money_str(transfer.total_value),
        "notes": transfer.notes,
        "created_by": str(transfer.created_by),
        "created_at": transfer.created_at.isoformat(),
    }
