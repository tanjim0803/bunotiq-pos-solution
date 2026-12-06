"""The purchase return — goods going back to the supplier.

**Credit is not issued until the return is approved.** A credit note is a
promise by the supplier to refund the pharmacy; it is not money until
someone with the authority to accept the return has accepted it. So
`credit_note_number` and `credit_issued_at` stay null while the return is
`pending`, and are written only on approval.

`reason_code` is one of **five** controlled values — `expired`,
`damaged`, `wrong_item`, `quality_issue`, `over_stock`. A controlled list
in the schema, not free text, because the reason drives what the supplier
is told and which dispositions the lines may take.

Each line's `disposition` says what happens to the stock:

| Value | Effect |
|---|---|
| `supplier` | Goes back to the supplier. No stock movement. |
| `restock` | Returns to sellable stock. A `purchase_return` movement with a **positive** delta. |
| `quarantine` | Held but not sellable. The batch's `status` becomes `quarantined`. |
| `dispose` | Destroyed. No stock movement. |

`restock_quantity` is **per item** (DEC-18) and may be less than
`quantity`: part of a returned line may go back on the shelf while the
rest goes back to the supplier.

Approving a return moves the return from `pending` to `completed` in one
transaction — the restock and the credit happen **together**. Rejecting
it writes no movement and no credit.
"""

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.medicine_batches import (
    STATUS_QUARANTINED,
    MedicineBatch,
)
from app.models.purchase_return_items import (
    DISPOSITION_DISPOSE,
    DISPOSITION_QUARANTINE,
    DISPOSITION_RESTOCK,
    DISPOSITION_SUPPLIER,
    PurchaseReturnItem,
)
from app.models.purchase_returns import (
    RETURN_REASON_CODES,
    RETURN_STATUS_COMPLETED,
    RETURN_STATUS_PENDING,
    RETURN_STATUS_REJECTED,
    PurchaseReturn,
)
from app.models.purchases import PURCHASE_STATUS_DRAFT, Purchase
from app.models.stock_movements import (
    MOVEMENT_PURCHASE_RETURN,
    REFERENCE_PURCHASE_RETURN,
    StockMovement,
)
from app.services import (
    batch_selection_service,
    number_sequence_service,
    pricing_service,
    purchase_order_service,
    supplier_service,
)

#: The number sequence for `PR-{YYYY}-{NNNN}`.
PURCHASE_RETURN_SEQUENCE_KEY = "purchase_return"


@dataclass(frozen=True)
class LineInput:
    """One line of a purchase return, as the client sent it."""

    medicine_id: uuid.UUID
    batch_id: uuid.UUID
    quantity: Any
    unit_price: Any
    unit_id: uuid.UUID | None = None
    disposition: str = DISPOSITION_SUPPLIER
    restock_quantity: Any = None
    purchase_item_id: uuid.UUID | None = None
    notes: str | None = None


# --- helpers -----------------------------------------------------------------


async def _get_return(
    session: AsyncSession,
    return_id: uuid.UUID,
    *,
    for_update: bool = False,
) -> PurchaseReturn:
    """One purchase return, or `404 purchase.not_found`."""
    query = select(PurchaseReturn).where(PurchaseReturn.id == return_id)
    if for_update:
        query = query.with_for_update()

    row = (await session.execute(query)).scalar_one_or_none()
    if row is None:
        raise ApiError(
            "purchase.not_found",
            "That purchase return does not exist.",
            params={"purchase_return_id": str(return_id)},
        )
    return row


def _check_reason_code(reason_code: str) -> None:
    """The reason must be one of the five controlled values."""
    if reason_code not in RETURN_REASON_CODES:
        raise ApiError(
            "validation.failed",
            "That is not a valid reason for a purchase return.",
            params={
                "field": "reason_code",
                "reason_code": reason_code,
                "allowed": list(RETURN_REASON_CODES),
            },
        )


def _check_disposition(disposition: str) -> None:
    """The disposition must be one of the four controlled values."""
    allowed = (
        DISPOSITION_SUPPLIER,
        DISPOSITION_RESTOCK,
        DISPOSITION_QUARANTINE,
        DISPOSITION_DISPOSE,
    )
    if disposition not in allowed:
        raise ApiError(
            "validation.failed",
            "That is not a valid disposition for a purchase return line.",
            params={
                "field": "disposition",
                "disposition": disposition,
                "allowed": list(allowed),
            },
        )


# --- the return --------------------------------------------------------------


async def list_purchase_returns(
    session: AsyncSession,
    *,
    purchase_id: uuid.UUID | None = None,
    supplier_id: uuid.UUID | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The purchase returns, newest first."""
    query = select(PurchaseReturn)

    if purchase_id is not None:
        query = query.where(PurchaseReturn.purchase_id == purchase_id)
    if supplier_id is not None:
        query = query.where(PurchaseReturn.supplier_id == supplier_id)
    if status:
        query = query.where(PurchaseReturn.status == status)

    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )

    result = await session.execute(
        query.order_by(PurchaseReturn.created_at.desc(), PurchaseReturn.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    returns = list(result.scalars().all())

    payloads = [
        await _return_payload(session, row, supplier_name=None, item_count=None)
        for row in returns
    ]
    return payloads, int(total or 0)


async def _return_payload(
    session: AsyncSession,
    row: PurchaseReturn,
    *,
    supplier_name: str | None,
    item_count: int | None,
) -> dict[str, Any]:
    """One purchase return, as the API returns it."""
    if supplier_name is None:
        supplier = await supplier_service.get_supplier(session, row.supplier_id)
        supplier_name = supplier.name

    if item_count is None:
        item_count = int(
            await session.scalar(
                select(func.count())
                .select_from(PurchaseReturnItem)
                .where(PurchaseReturnItem.purchase_return_id == row.id)
            )
            or 0
        )

    purchase_number = await session.scalar(
        select(Purchase.purchase_number).where(Purchase.id == row.purchase_id)
    )

    return {
        "id": row.id,
        "return_number": row.return_number,
        "purchase_id": row.purchase_id,
        "purchase_number": purchase_number,
        "supplier_id": row.supplier_id,
        "supplier_name": supplier_name,
        "status": row.status,
        "reason_code": row.reason_code,
        "total_amount": pricing_service.money_str(row.total_amount),
        "item_count": item_count,
        "credit_issued_at": (
            row.credit_issued_at.isoformat() if row.credit_issued_at else None
        ),
        "approved_by": row.approved_by,
        "approved_at": row.approved_at.isoformat() if row.approved_at else None,
        "created_by": row.created_by,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }


async def get_purchase_return(
    session: AsyncSession, return_id: uuid.UUID
) -> PurchaseReturn:
    """One purchase return, or `404 purchase.not_found`."""
    return await _get_return(session, return_id)


async def return_detail_payload(
    session: AsyncSession, row: PurchaseReturn
) -> dict[str, Any]:
    """One purchase return, in full, with its lines."""
    payload = await _return_payload(session, row, supplier_name=None, item_count=None)

    items = list(
        (
            await session.execute(
                select(PurchaseReturnItem)
                .where(PurchaseReturnItem.purchase_return_id == row.id)
                .order_by(PurchaseReturnItem.created_at, PurchaseReturnItem.id)
            )
        )
        .scalars()
        .all()
    )

    names = await purchase_order_service._medicine_names(
        session, [item.medicine_id for item in items]
    )

    payload.update(
        {
            "return_date": row.return_date,
            "notes": row.reason_note,
            "rejection_reason": row.reason_note
            if row.status == RETURN_STATUS_REJECTED
            else None,
            "items": [
                {
                    "id": item.id,
                    "medicine_id": item.medicine_id,
                    "medicine_name": names.get(item.medicine_id, ""),
                    "quantity": pricing_service.quantity_str(item.quantity),
                    "unit_price": pricing_service.money_str(item.unit_cost),
                    "line_total": pricing_service.money_str(item.line_total),
                    "disposition": item.disposition,
                    "restock_quantity": pricing_service.quantity_str(
                        item.restock_quantity
                    ),
                    "batch_id": item.batch_id,
                    "unit_id": item.unit_id,
                    "notes": None,
                }
                for item in items
            ],
        }
    )
    return payload


async def find_return_by_idempotency_key(
    session: AsyncSession, idempotency_key: str
) -> PurchaseReturn | None:
    """The purchase return an earlier attempt already wrote, if any."""
    return (
        await session.execute(
            select(PurchaseReturn).where(
                PurchaseReturn.idempotency_key == idempotency_key
            )
        )
    ).scalar_one_or_none()


async def create_purchase_return(
    session: AsyncSession,
    *,
    purchase_id: uuid.UUID,
    supplier_id: uuid.UUID,
    reason_code: str,
    return_date: date | None,
    reason_note: str | None,
    items: list[LineInput],
    created_by: uuid.UUID,
    idempotency_key: str | None = None,
) -> tuple[PurchaseReturn, bool]:
    """Create a **pending** purchase return.

    Returns the return and whether it was **already created** — a repeat
    of the same idempotency key returns the original return rather than
    writing a second one.

    Nothing is credited and no stock moves. The return is a request; the
    approval is what makes it real.
    """
    if idempotency_key is not None:
        existing = await find_return_by_idempotency_key(session, idempotency_key)
        if existing is not None:
            return existing, True

    _check_reason_code(reason_code)

    purchase = (
        await session.execute(select(Purchase).where(Purchase.id == purchase_id))
    ).scalar_one_or_none()
    if purchase is None:
        raise ApiError(
            "purchase.not_found",
            "That purchase does not exist.",
            params={"purchase_id": str(purchase_id)},
        )
    if purchase.status == PURCHASE_STATUS_DRAFT:
        raise ApiError(
            "purchase.not_posted",
            "That purchase has not been posted yet.",
            params={"purchase_id": str(purchase_id)},
        )
    if purchase.supplier_id != supplier_id:
        raise ApiError(
            "validation.failed",
            "That purchase belongs to a different supplier.",
            params={"field": "supplier_id"},
        )

    prepared = await _prepare_lines(session, items)

    return_number = await number_sequence_service.next_number(
        session, PURCHASE_RETURN_SEQUENCE_KEY
    )

    row = PurchaseReturn(
        return_number=return_number,
        purchase_id=purchase.id,
        supplier_id=supplier_id,
        status=RETURN_STATUS_PENDING,
        return_date=return_date or purchase_order_service.business_date(),
        reason_code=reason_code,
        reason_note=reason_note,
        total_amount=pricing_service.money(
            sum((line["line_total"] for line in prepared), Decimal("0"))
        ),
        idempotency_key=idempotency_key,
        created_by=created_by,
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)

    for line in prepared:
        session.add(
            PurchaseReturnItem(
                purchase_return_id=row.id,
                purchase_item_id=line["purchase_item_id"],
                medicine_id=line["medicine_id"],
                batch_id=line["batch_id"],
                quantity=line["quantity"],
                unit_id=line["unit_id"],
                unit_cost=line["unit_cost"],
                line_total=line["line_total"],
                restock_quantity=line["restock_quantity"],
                disposition=line["disposition"],
            )
        )

    await session.flush()
    return row, False


async def _prepare_lines(
    session: AsyncSession,
    items: list[LineInput],
) -> list[dict[str, Any]]:
    """Price and validate the lines of a purchase return."""
    prepared: list[dict[str, Any]] = []

    for item in items:
        _check_disposition(item.disposition)

        medicine = await purchase_order_service._get_medicine(session, item.medicine_id)

        batch = (
            await session.execute(
                select(MedicineBatch).where(MedicineBatch.id == item.batch_id)
            )
        ).scalar_one_or_none()
        if batch is None:
            raise ApiError(
                "batch.not_found",
                "That batch does not exist.",
                params={"batch_id": str(item.batch_id)},
            )
        if batch.medicine_id != medicine.id:
            raise ApiError(
                "validation.failed",
                "That batch does not belong to this medicine.",
                params={"field": "batch_id"},
            )

        unit_id = item.unit_id if item.unit_id is not None else medicine.base_unit_id
        await purchase_order_service._get_unit(session, unit_id)

        quantity = purchase_order_service._parse_quantity(item.quantity, "quantity")
        unit_cost = purchase_order_service._parse_money(item.unit_price, "unit_price")

        restock = pricing_service.quantity(
            purchase_order_service._parse_money(
                item.restock_quantity or "0", "restock_quantity"
            )
        )
        if restock < 0:
            raise ApiError(
                "validation.failed",
                "The restock_quantity cannot be negative.",
                params={"field": "restock_quantity"},
            )
        if restock > quantity:
            raise ApiError(
                "validation.failed",
                "The restock_quantity cannot exceed the quantity.",
                params={"field": "restock_quantity"},
            )
        if restock > 0 and item.disposition != DISPOSITION_RESTOCK:
            raise ApiError(
                "validation.failed",
                "A restock_quantity is only allowed on a restock line.",
                params={"field": "restock_quantity"},
            )

        prepared.append(
            {
                "medicine_id": medicine.id,
                "purchase_item_id": item.purchase_item_id,
                "batch_id": item.batch_id,
                "quantity": quantity,
                "unit_id": unit_id,
                "unit_cost": unit_cost,
                "line_total": pricing_service.money(unit_cost * quantity),
                "restock_quantity": restock,
                "disposition": item.disposition,
            }
        )

    return prepared


async def approve_purchase_return(
    session: AsyncSession,
    row: PurchaseReturn,
    *,
    approved_by: uuid.UUID,
    credit_note_number: str | None = None,
) -> PurchaseReturn:
    """Approve a pending purchase return — restock and credit together.

    One transaction:

    1. The return is locked and must still be `pending`.
    2. Each restockable line locks its stock level, writes the movement
       and updates the level's on-hand, available, version and last
       movement.
    3. Each quarantined line marks its batch `quarantined` — held, but
       not sellable.
    4. The credit is issued: `credit_note_number` and `credit_issued_at`.
    5. The return becomes `completed`.

    The `supplier` and `dispose` dispositions write **no** movement —
    those packs leave the building, and the ledger records the return
    itself.
    """
    row = await _get_return(session, row.id, for_update=True)

    if row.status != RETURN_STATUS_PENDING:
        raise ApiError(
            "validation.failed",
            "Only a pending purchase return can be approved.",
            params={
                "field": "status",
                "current_status": row.status,
                "attempted_status": RETURN_STATUS_COMPLETED,
            },
        )

    purchase = (
        await session.execute(select(Purchase).where(Purchase.id == row.purchase_id))
    ).scalar_one()
    location_id = purchase.location_id

    items = list(
        (
            await session.execute(
                select(PurchaseReturnItem)
                .where(PurchaseReturnItem.purchase_return_id == row.id)
                .order_by(PurchaseReturnItem.created_at, PurchaseReturnItem.id)
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )

    for item in items:
        if item.disposition == DISPOSITION_RESTOCK and item.restock_quantity > 0:
            await _restock(
                session,
                row=row,
                item=item,
                location_id=location_id,
                actor_id=approved_by,
            )
        elif item.disposition == DISPOSITION_QUARANTINE:
            batch = (
                await session.execute(
                    select(MedicineBatch)
                    .where(MedicineBatch.id == item.batch_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if batch is not None:
                batch.status = STATUS_QUARANTINED
                await session.flush()
                await session.refresh(batch)

    row.status = RETURN_STATUS_COMPLETED
    row.approved_by = approved_by
    row.approved_at = purchase_order_service.now()
    row.credit_issued_at = purchase_order_service.now()
    if credit_note_number:
        row.credit_note_number = credit_note_number

    await session.flush()
    await session.refresh(row)
    return row


async def _restock(
    session: AsyncSession,
    *,
    row: PurchaseReturn,
    item: PurchaseReturnItem,
    location_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> StockMovement:
    """Put a returned item back on the shelf.

    A stock movement is written **only** for an item approved as
    restockable. The delta is **positive** — the goods came back.
    """
    level = await batch_selection_service.batch_stock_level(
        session,
        batch_id=item.batch_id,
        location_id=location_id,
        for_update=True,
    )
    if level is None:
        raise ApiError(
            "stock.location_mismatch",
            "This batch is not stocked at this location.",
            params={"batch_id": str(item.batch_id)},
        )

    quantity_before = level.quantity_available
    quantity_after = pricing_service.quantity(quantity_before + item.restock_quantity)

    movement = StockMovement(
        movement_type=MOVEMENT_PURCHASE_RETURN,
        batch_id=item.batch_id,
        location_id=location_id,
        quantity_delta=pricing_service.quantity(item.restock_quantity),
        quantity_before=quantity_before,
        quantity_after=quantity_after,
        unit_cost_snapshot=pricing_service.money(item.unit_cost),
        reference_type=REFERENCE_PURCHASE_RETURN,
        reference_id=row.id,
        reference_number=row.return_number,
        occurred_at=purchase_order_service.now(),
        actor_id=actor_id,
        idempotency_key=f"purchase-return:{row.id}:{item.id}",
        notes=f"Purchase return {item.disposition}",
    )
    session.add(movement)
    await session.flush()

    level.quantity_on_hand = pricing_service.quantity(
        level.quantity_on_hand + item.restock_quantity
    )
    level.quantity_available = quantity_after
    level.version = level.version + 1
    level.last_movement_id = movement.id

    return movement


async def reject_purchase_return(
    session: AsyncSession,
    row: PurchaseReturn,
    *,
    rejected_by: uuid.UUID,
    rejection_reason: str | None = None,
) -> PurchaseReturn:
    """Reject a pending purchase return.

    No movement is written and **no credit is issued** — the supplier
    has not agreed to refund anything. The rejection is recorded, so the
    decision is auditable.
    """
    row = await _get_return(session, row.id, for_update=True)

    if row.status != RETURN_STATUS_PENDING:
        raise ApiError(
            "validation.failed",
            "Only a pending purchase return can be rejected.",
            params={
                "field": "status",
                "current_status": row.status,
                "attempted_status": RETURN_STATUS_REJECTED,
            },
        )

    row.status = RETURN_STATUS_REJECTED
    row.approved_by = rejected_by
    row.approved_at = purchase_order_service.now()
    # The credit is **not** issued — `credit_issued_at` stays null.
    if rejection_reason:
        row.reason_note = rejection_reason

    await session.flush()
    await session.refresh(row)
    return row


__all__ = [
    "PURCHASE_RETURN_SEQUENCE_KEY",
    "LineInput",
    "approve_purchase_return",
    "create_purchase_return",
    "find_return_by_idempotency_key",
    "get_purchase_return",
    "list_purchase_returns",
    "reject_purchase_return",
    "return_detail_payload",
]
