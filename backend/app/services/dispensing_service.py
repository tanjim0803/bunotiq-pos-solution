"""The dispensing service — a dispense is always a sale.

**The whole point of this module is that there is exactly one way to take
goods off the shelf.** A dispense does not have its own stock logic, its
own pricing logic and its own numbering; it **builds a sale request
server-side** and hands it to `sale_service.post_sale()`, which is the one
place where stock is locked, priced, moved and audited.

That is not a convenience. It is the reason a dispense cannot leave the
shelf without an invoice, cannot price a pack differently from the till,
and cannot skip the tax rule.

One transaction writes all of it:

```text
resolve the prescription, assert it is dispensable
build a SaleCreateRequest from the prescription's lines
call sale_service.post_sale()      ← the sale, its items, the payments,
                                     the movements, the levels, the ledger,
                                     the cash drawer and the audit row
write the dispensings row            ← linked to the sale
write one dispensing_item per sale_item
accumulate prescription_items.dispensed_quantity
recompute the line and header statuses
COMMIT
```

**No client price, discount or total is read.** The dispense is priced
from the batch's `selling_price` and the customer's group discount, exactly
as a till sale is.

**A partial dispense is first-class** (ACC-12): a line dispensed 10 of 20
keeps `dispensed_quantity = 10.000`, the header becomes
`partially_dispensed`, and only the 10 that left the shelf is deducted.

**A line split across two batches** produces two `sale_items` and two
`dispensing_items`, each with its own `batch_id` — the existing FEFO
splitter already produces one allocation per batch, so the mapping is
one-to-one.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.dispensing_items import DispensingItem
from app.models.dispensings import Dispensing
from app.models.prescription_items import PrescriptionItem
from app.models.sale_items import SaleItem
from app.models.sales import Sale
from app.schemas.sales import (
    SaleCreateRequest,
    SaleItemInput,
    SalePaymentInput,
)
from app.services import (
    audit_service,
    prescription_service,
    pricing_service,
    sale_service,
)

#: The audit entity type.
ENTITY_TYPE = "dispensing"


def _sale_key(idempotency_key: str) -> str:
    """The sale's idempotency key for a dispensing key.

    A dispensing key and a sale key live in different namespaces, so the
    dispensing's is prefixed. Without the prefix a dispensing key could
    collide with a till sale's key on the same unique index.
    """
    return f"dispensing:{idempotency_key}"


@dataclass(frozen=True)
class DispenseLineInput:
    """One line of a dispensing request, as the server receives it.

    The **quantity** is optional — omitting it means "dispense whatever is
    still owed on this line", which is the common case for a partial
    dispense.
    """

    prescription_item_id: uuid.UUID
    quantity: Any = None


async def _get_dispensing(
    session: AsyncSession, dispensing_id: uuid.UUID
) -> Dispensing:
    """One dispensing, or `404`."""
    row = (
        await session.execute(select(Dispensing).where(Dispensing.id == dispensing_id))
    ).scalar_one_or_none()
    if row is None:
        raise ApiError(
            "prescription.not_found",
            "That dispensing does not exist.",
            params={"dispensing_id": str(dispensing_id)},
        )
    return row


async def get_dispensing(session: AsyncSession, dispensing_id: uuid.UUID) -> Dispensing:
    """One dispensing."""
    return await _get_dispensing(session, dispensing_id)


async def list_dispensings(
    session: AsyncSession, prescription_id: uuid.UUID
) -> list[dict[str, Any]]:
    """The dispensings made against a prescription, newest first."""
    rows = (
        (
            await session.execute(
                select(Dispensing)
                .where(Dispensing.prescription_id == prescription_id)
                .order_by(Dispensing.dispensed_at.desc(), Dispensing.id)
            )
        )
        .scalars()
        .all()
    )
    return [await dispensing_payload(session, row) for row in rows]


async def dispensing_payload(
    session: AsyncSession, dispensing: Dispensing
) -> dict[str, Any]:
    """One dispensing, as the API returns it.

    The dispensing has **no number of its own** — the `dispensings` table
    carries no number column. The sale it settled has the number, and it
    is shown as `sale_number`. A dispensing without a number of its own is
    honest: it is not a separate document, it is a sale that happened to
    be against a prescription.
    """
    from app.models.customers import Customer
    from app.models.medicines import Medicine
    from app.models.prescriptions import Prescription
    from app.models.sales import Sale

    prescription = (
        await session.execute(
            select(Prescription).where(Prescription.id == dispensing.prescription_id)
        )
    ).scalar_one_or_none()

    sale = (
        await session.execute(select(Sale).where(Sale.id == dispensing.sale_id))
    ).scalar_one_or_none()

    customer_name: str | None = None
    if sale is not None and sale.customer_id is not None:
        customer = (
            await session.execute(
                select(Customer).where(Customer.id == sale.customer_id)
            )
        ).scalar_one_or_none()
        if customer is not None:
            customer_name = customer.name

    items = (
        (
            await session.execute(
                select(DispensingItem)
                .where(DispensingItem.dispensing_id == dispensing.id)
                .order_by(DispensingItem.created_at, DispensingItem.id)
            )
        )
        .scalars()
        .all()
    )

    medicine_ids = [item.medicine_id for item in items]
    names: dict[uuid.UUID, str] = {}
    if medicine_ids:
        names = {
            row.id: row.name
            for row in (
                await session.execute(
                    select(Medicine).where(Medicine.id.in_(medicine_ids))
                )
            )
            .scalars()
            .all()
        }

    total = pricing_service.money(
        sum((item.line_total for item in items), Decimal("0.00"))
    )

    return {
        "id": dispensing.id,
        "dispensing_number": sale.sale_number if sale is not None else None,
        "prescription_id": dispensing.prescription_id,
        "prescription_number": (
            prescription.prescription_number if prescription is not None else None
        ),
        "sale_id": dispensing.sale_id,
        "sale_number": sale.sale_number if sale is not None else None,
        "customer_id": sale.customer_id if sale is not None else None,
        "customer_name": customer_name,
        "status": dispensing.status,
        "total_amount": pricing_service.money_str(total),
        "item_count": len(items),
        "dispensed_at": dispensing.dispensed_at.isoformat(),
        "dispensed_by": dispensing.dispensed_by,
        "created_at": dispensing.created_at.isoformat(),
        "notes": dispensing.note,
        "items": [
            {
                "id": item.id,
                "prescription_item_id": item.prescription_item_id,
                "medicine_id": item.medicine_id,
                "medicine_name": names.get(item.medicine_id, ""),
                "batch_id": item.batch_id,
                "sale_item_id": item.sale_item_id,
                "quantity": pricing_service.quantity_str(item.quantity),
                "unit_price": pricing_service.money_str(item.unit_price),
                "line_total": pricing_service.money_str(item.line_total),
            }
            for item in items
        ],
    }


async def _resolve_lines(
    session: AsyncSession,
    prescription_id: uuid.UUID,
    requested: list[DispenseLineInput],
) -> list[PrescriptionItem]:
    """The prescription lines the dispense covers, with the quantity checked.

    A line that is already fully dispensed, cancelled, or asked for more
    than it owes is refused here — **before** the sale is posted, so a
    refused dispense leaves no rows behind.
    """
    items = (
        (
            await session.execute(
                select(PrescriptionItem).where(
                    PrescriptionItem.prescription_id == prescription_id
                )
            )
        )
        .scalars()
        .all()
    )
    by_id = {item.id: item for item in items}

    resolved: list[PrescriptionItem] = []
    for line in requested:
        item = by_id.get(line.prescription_item_id)
        if item is None:
            raise ApiError(
                "prescription.not_found",
                "That line is not part of this prescription.",
                params={"prescription_item_id": str(line.prescription_item_id)},
            )

        if item.status == "cancelled":
            raise ApiError(
                "prescription.quantity_exceeded",
                "That line has been cancelled.",
                params={"prescription_item_id": str(item.id)},
            )

        owed = prescription_service.line_owed(item)
        if owed <= 0:
            raise ApiError(
                "prescription.quantity_exceeded",
                "That line has already been dispensed in full.",
                params={
                    "prescription_item_id": str(item.id),
                    "dispensed_quantity": pricing_service.quantity_str(
                        item.dispensed_quantity
                    ),
                    "quantity": pricing_service.quantity_str(item.quantity),
                },
            )

        if line.quantity is not None:
            asked = pricing_service.quantity(
                prescription_service._parse_quantity(line.quantity)
            )
            if asked <= 0:
                raise ApiError(
                    "validation.failed",
                    "The quantity must be greater than zero.",
                    params={"field": "quantity"},
                )
            if asked > owed:
                raise ApiError(
                    "prescription.quantity_exceeded",
                    "That is more than the line still owes.",
                    params={
                        "prescription_item_id": str(item.id),
                        "requested": pricing_service.quantity_str(asked),
                        "owed": pricing_service.quantity_str(owed),
                    },
                )

        resolved.append(item)

    if not resolved:
        raise ApiError(
            "validation.failed",
            "The dispense has no lines.",
            params={"field": "items"},
        )

    return resolved


async def create_dispensing(
    session: AsyncSession,
    *,
    prescription_id: uuid.UUID,
    dispensed_by: uuid.UUID,
    customer_id: uuid.UUID | None,
    payment_method_id: uuid.UUID | None,
    amount: Any,
    reference_number: str | None,
    notes: str | None,
    items: list[DispenseLineInput],
    idempotency_key: str | None = None,
) -> tuple[Dispensing, bool]:
    """Dispense against a prescription.

    Returns ``(dispensing, already_created)``. A repeat of the same
    `Idempotency-Key` returns the **original** dispensing with
    `already_created=True`, and the router answers `200` instead of `201`.
    """
    # A repeat of the same key returns the original — the sale it settled
    # and all.
    #
    # The `dispensings` table carries no idempotency key of its own (the
    # data dictionary gives it eight columns and none is one). The key
    # lives on the **sale**, which is the document the dispense really is,
    # so the replay is found through the sale.
    if idempotency_key:
        existing_sale = (
            await session.execute(
                select(Sale).where(Sale.idempotency_key == _sale_key(idempotency_key))
            )
        ).scalar_one_or_none()
        if existing_sale is not None:
            existing = (
                await session.execute(
                    select(Dispensing).where(Dispensing.sale_id == existing_sale.id)
                )
            ).scalar_one_or_none()
            if existing is not None:
                return existing, True

    prescription = await prescription_service.assert_dispensable(
        session, prescription_id
    )

    lines = await _resolve_lines(session, prescription.id, items)

    # The customer on the sale defaults to the prescription's customer. The
    # group is what decides the discount, so this matters: a dispense
    # without the customer's group would silently lose the discount the
    # customer is entitled to.
    effective_customer = customer_id or prescription.customer_id

    sale_request = SaleCreateRequest(
        customer_id=effective_customer,
        # The sale's own source vocabulary is `online` / `offline`. A
        # dispense is an **online** sale — the prescription path has no
        # offline queue, because a prescription is a clinical record that
        # the pharmacist holds.
        source="online",
        prescription_id=prescription.id,
        items=[
            SaleItemInput(
                medicine_id=line.medicine_id,
                quantity=pricing_service.quantity_str(
                    prescription_service.line_owed(line)
                    if requested.quantity is None
                    else prescription_service._parse_quantity(requested.quantity)
                ),
                unit_id=line.unit_id,
            )
            for line, requested in zip(lines, items, strict=True)
        ],
        payments=(
            [
                SalePaymentInput(
                    payment_method_id=payment_method_id,
                    amount=str(amount),
                    reference_number=reference_number,
                )
            ]
            if payment_method_id is not None
            else []
        ),
    )

    # The sale is the authority on price, discount, tax, stock and the
    # movement rows. The dispensing rows are written on top of it, in the
    # same transaction.
    sale, already_created = await sale_service.post_sale(
        session,
        sale_request,
        actor_id=dispensed_by,
        idempotency_key=(_sale_key(idempotency_key) if idempotency_key else None),
        # A dispense may be posted **unpaid** — a prescription on account, a
        # cash-on-delivery order. The till's "a sale must be tendered" rule
        # lives in the till router, not in the sale document, so this path
        # is allowed to carry no tender.
        may_be_unpaid=True,
    )

    if already_created:
        # The sale was already written by an earlier attempt. Find the
        # dispensing that settled it and return that.
        existing = (
            await session.execute(
                select(Dispensing).where(Dispensing.sale_id == sale.id)
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing, True

    sale_items = (
        (
            await session.execute(
                select(SaleItem)
                .where(SaleItem.sale_id == sale.id)
                .order_by(SaleItem.line_index, SaleItem.id)
            )
        )
        .scalars()
        .all()
    )

    dispensing = Dispensing(
        prescription_id=prescription.id,
        sale_id=sale.id,
        dispensed_by=dispensed_by,
        dispensed_at=datetime.now(UTC),
        status="completed",
        note=notes,
    )
    session.add(dispensing)
    await session.flush()

    # The sale items are matched back to the prescription lines **by
    # medicine, in order**. The FEFO splitter produces one sale item per
    # batch, so a line drawn from two batches produces two sale items and
    # two dispensing items — one-to-one.
    by_medicine: dict[uuid.UUID, list[PrescriptionItem]] = {}
    for line in lines:
        by_medicine.setdefault(line.medicine_id, []).append(line)

    consumed: dict[uuid.UUID, Decimal] = {}
    for sale_item in sale_items:
        candidates = by_medicine.get(sale_item.medicine_id)
        if not candidates:
            continue
        line = candidates[0]
        already = consumed.get(line.id, Decimal("0.000"))
        remaining = sale_item.quantity

        session.add(
            DispensingItem(
                dispensing_id=dispensing.id,
                prescription_item_id=line.id,
                medicine_id=sale_item.medicine_id,
                batch_id=sale_item.batch_id,
                sale_item_id=sale_item.id,
                quantity=sale_item.quantity,
                unit_id=sale_item.unit_id,
                unit_price=sale_item.unit_price,
                unit_cost_snapshot=sale_item.unit_cost_snapshot,
                tax_amount=sale_item.tax_amount,
                line_total=sale_item.line_total,
            )
        )
        consumed[line.id] = already + remaining

    await session.flush()

    # The dispensed quantities accumulate, so a partial dispense leaves the
    # remainder owed (ACC-12).
    for line in lines:
        line.dispensed_quantity = pricing_service.quantity(
            line.dispensed_quantity + consumed.get(line.id, Decimal("0.000"))
        )

    await prescription_service.recalculate_statuses(session, prescription)

    await audit_service.record_audit(
        session,
        action="dispensing.completed",
        entity_type=ENTITY_TYPE,
        entity_id=dispensing.id,
        actor_id=dispensed_by,
        after_data={
            "prescription_id": str(prescription.id),
            "prescription_number": prescription.prescription_number,
            "sale_id": str(sale.id),
            "sale_number": sale.sale_number,
            "item_count": len(sale_items),
            "status": prescription.status,
        },
    )

    return dispensing, False


__all__ = [
    "ENTITY_TYPE",
    "DispenseLineInput",
    "create_dispensing",
    "dispensing_payload",
    "get_dispensing",
    "list_dispensings",
]
