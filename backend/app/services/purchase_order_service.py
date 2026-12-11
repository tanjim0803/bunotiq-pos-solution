"""The purchase order — the order placed with a supplier.

The lifecycle is:

```
draft ──submit──> pending_approval ──approve──> approved ──(GRN posted)──> in_transit
                                                                  └─(all received)──> received
any of the first four ──cancel──> cancelled
```

Four rules govern this module, and each of them exists because the
alternative loses money:

- **The total is computed, never accepted.** A client-sent
  `total_amount` is ignored; the server prices every line from its own
  arithmetic. A field the client cannot send cannot be tampered with.

- **A PO is editable only while it is a draft.** A submitted order is a
  promise to the supplier, and a line of an approved PO is a promise the
  goods receipt will be checked against.

- **`received_quantity` is derived, never accepted.** It is recomputed
  from the posted goods receipts, because a receipt is what moves stock.

- **The tax is resolved from `tax_rules`,** never hardcoded — and a
  purchase line resolves the `purchase` rule, not the `sales` one.

The `in_transit` and `received` states are **derived** from the posted
goods receipts, never hand-set: `in_transit` is a physical state, and
the only event that proves goods moved is a receipt being posted.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.medicines import Medicine
from app.models.purchase_order_items import PurchaseOrderItem
from app.models.purchase_orders import (
    PO_STATUS_APPROVED,
    PO_STATUS_CANCELLED,
    PO_STATUS_DRAFT,
    PO_STATUS_IN_TRANSIT,
    PO_STATUS_PENDING_APPROVAL,
    PO_STATUS_RECEIVED,
    PurchaseOrder,
)
from app.models.units import Unit
from app.services import number_sequence_service, pricing_service, supplier_service

#: The number sequence for `PO-{YYYY}-{NNNN}`.
PURCHASE_ORDER_SEQUENCE_KEY = "purchase_order"


def business_date() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka).

    A business date is a Dhaka calendar day, not a UTC one — the pharmacy
    opens at 00:00 local time, so the UTC day and the Dhaka day are not
    the same day.
    """
    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


def now() -> datetime:
    """The current instant, in UTC."""
    return datetime.now(UTC)


@dataclass(frozen=True)
class LineInput:
    """One line of a purchase order, as the client sent it.

    A typed structure rather than a bag of `Any`, so the money and the
    identifiers cannot be confused for one another at the call site.
    """

    medicine_id: uuid.UUID
    quantity: Any
    unit_price: Any
    unit_id: uuid.UUID | None = None
    notes: str | None = None


def _parse_decimal(value: Any, field: str) -> Decimal:
    """A decimal from a request field.

    The wire format is a **string**, because JSON numbers are floats and a
    float is never money.
    """
    if value is None:
        return pricing_service.money(None)
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ApiError(
            "validation.failed",
            f"The {field} is not a valid number.",
            params={"field": field},
        ) from exc


def _parse_quantity(value: Any, field: str) -> int:
    """A quantity from a request field.

    A quantity is a **whole number of units** and must be **positive**: a
    purchase order line for zero units is a data-entry error, not an
    order, and a fractional unit is not a quantity this system records.
    """
    parsed = _parse_decimal(value, field)
    quantity = pricing_service.quantity(parsed)
    if quantity <= 0:
        raise ApiError(
            "validation.failed",
            f"The {field} must be greater than zero.",
            params={"field": field},
        )
    return quantity


def _parse_money(value: Any, field: str) -> Decimal:
    """A money amount from a request field."""
    parsed = _parse_decimal(value, field)
    if parsed < 0:
        raise ApiError(
            "validation.failed",
            f"The {field} cannot be negative.",
            params={"field": field},
        )
    return pricing_service.money(parsed)


# --- helpers -----------------------------------------------------------------


async def _get_order(
    session: AsyncSession,
    order_id: uuid.UUID,
    *,
    for_update: bool = False,
) -> PurchaseOrder:
    """One purchase order, or `404 purchase.not_found`.

    `for_update` takes a row lock, which is what makes the posting
    transaction safe against two terminals receiving against the same
    order at the same moment.
    """
    query = select(PurchaseOrder).where(PurchaseOrder.id == order_id)
    if for_update:
        query = query.with_for_update()

    order = (await session.execute(query)).scalar_one_or_none()
    if order is None:
        raise ApiError(
            "purchase.not_found",
            "That purchase order does not exist.",
            params={"purchase_order_id": str(order_id)},
        )
    return order


async def _get_medicine(session: AsyncSession, medicine_id: uuid.UUID) -> Medicine:
    """One medicine, or `404 medicine.not_found`."""
    medicine = (
        await session.execute(select(Medicine).where(Medicine.id == medicine_id))
    ).scalar_one_or_none()
    if medicine is None:
        raise ApiError(
            "medicine.not_found",
            "That medicine does not exist.",
            params={"medicine_id": str(medicine_id)},
        )
    if not medicine.is_active:
        raise ApiError(
            "medicine.inactive",
            "That medicine is not active.",
            params={"medicine_id": str(medicine_id)},
        )
    return medicine


async def _get_unit(session: AsyncSession, unit_id: uuid.UUID) -> Unit:
    """One unit, or `404 unit_conversion.missing`."""
    unit = (
        await session.execute(select(Unit).where(Unit.id == unit_id))
    ).scalar_one_or_none()
    if unit is None:
        raise ApiError(
            "unit_conversion.missing",
            "That unit does not exist.",
            params={"unit_id": str(unit_id)},
        )
    return unit


async def _default_location_id(session: AsyncSession) -> uuid.UUID:
    """The location purchases are received into.

    A purchase order names the location it is for, so the goods receipt
    that lands against it has somewhere to go. The first active location
    is the shop's own counter; a shop with no location cannot receive
    anything, so this is an error rather than a default.
    """
    from app.models.locations import Location

    location_id = (
        await session.execute(
            select(Location.id)
            .where(Location.is_active.is_(True))
            .order_by(Location.created_at, Location.id)
            .limit(1)
        )
    ).scalar_one_or_none()
    if location_id is None:
        raise ApiError(
            "validation.failed",
            "There is no active location to receive goods into.",
            params={"field": "location_id"},
        )
    return location_id


async def _price_items(
    session: AsyncSession,
    items: list[LineInput],
    *,
    business_date: date,
) -> list[dict[str, Any]]:
    """Price the lines of a purchase order, server-side.

    The client's price is never read as the *amount*; it is read as the
    **cost** the pharmacy is being quoted, and the tax is added on top by
    the server. The line total is `quantity x unit_cost`, plus the tax
    the `purchase` rule resolves to.

    The `tax_rules` table is empty (DEC-7), so the resolved tax is zero —
    a valid tested configuration, not an error state.
    """
    priced: list[dict[str, Any]] = []

    for sort_order, item in enumerate(items):
        medicine = await _get_medicine(session, item.medicine_id)

        unit_id = item.unit_id if item.unit_id is not None else medicine.base_unit_id
        await _get_unit(session, unit_id)

        quantity = _parse_quantity(item.quantity, "quantity")
        unit_cost = _parse_money(item.unit_price, "unit_price")

        tax = await pricing_service.resolve_tax(
            session,
            medicine,
            business_date,
            tax_type=pricing_service.TAX_TYPE_PURCHASE,
        )

        gross = pricing_service.money(quantity * unit_cost)
        tax_amount, _base = pricing_service.line_tax_amount(
            gross_amount=gross,
            discount_amount=pricing_service.money(None),
            tax=tax,
        )

        priced.append(
            {
                "medicine_id": medicine.id,
                "medicine_name": medicine.name,
                "quantity": quantity,
                "unit_id": unit_id,
                "unit_cost": unit_cost,
                "discount_percent": pricing_service.percent(None),
                "tax_rate": tax.rate,
                "tax_amount": tax_amount,
                "line_total": pricing_service.money(gross + tax_amount),
                "notes": item.notes,
                "sort_order": sort_order,
            }
        )

    return priced


def _sum_totals(
    priced: list[dict[str, Any]],
) -> tuple[Decimal, Decimal, Decimal]:
    """The order's subtotal, tax total and total.

    Computed from the priced lines, never from anything the client sent.
    """
    subtotal = pricing_service.money(
        sum((item["line_total"] - item["tax_amount"] for item in priced), Decimal("0"))
    )
    tax_total = pricing_service.money(
        sum((item["tax_amount"] for item in priced), Decimal("0"))
    )
    total = pricing_service.money(subtotal + tax_total)
    return subtotal, tax_total, total


# --- the order ---------------------------------------------------------------


async def list_purchase_orders(
    session: AsyncSession,
    *,
    supplier_id: uuid.UUID | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The purchase orders, newest first."""
    query = select(PurchaseOrder)

    if supplier_id is not None:
        query = query.where(PurchaseOrder.supplier_id == supplier_id)
    if status:
        query = query.where(PurchaseOrder.status == status)

    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )

    result = await session.execute(
        query.order_by(PurchaseOrder.created_at.desc(), PurchaseOrder.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    orders = list(result.scalars().all())

    payloads = []
    for order in orders:
        payloads.append(
            await _order_payload(session, order, supplier_name=None, item_count=None)
        )
    return payloads, int(total or 0)


async def _order_payload(
    session: AsyncSession,
    order: PurchaseOrder,
    *,
    supplier_name: str | None,
    item_count: int | None,
) -> dict[str, Any]:
    """One purchase order, as the API returns it."""
    if supplier_name is None:
        supplier = await supplier_service.get_supplier(session, order.supplier_id)
        supplier_name = supplier.name

    if item_count is None:
        item_count = int(
            await session.scalar(
                select(func.count())
                .select_from(PurchaseOrderItem)
                .where(PurchaseOrderItem.purchase_order_id == order.id)
            )
            or 0
        )

    return {
        "id": order.id,
        "po_number": order.po_number,
        "supplier_id": order.supplier_id,
        "supplier_name": supplier_name,
        "status": order.status,
        "expected_delivery_date": order.expected_delivery_date,
        "subtotal": pricing_service.money_str(order.subtotal),
        "tax_total": pricing_service.money_str(order.tax_total),
        "total_amount": pricing_service.money_str(order.total_amount),
        "item_count": item_count,
        "created_by": order.created_by,
        "approved_by": order.approved_by,
        "approved_at": order.approved_at.isoformat() if order.approved_at else None,
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
    }


async def get_purchase_order(
    session: AsyncSession, order_id: uuid.UUID
) -> PurchaseOrder:
    """One purchase order, or `404 purchase.not_found`."""
    return await _get_order(session, order_id)


async def order_detail_payload(
    session: AsyncSession, order: PurchaseOrder
) -> dict[str, Any]:
    """One purchase order, in full, with its lines."""
    payload = await _order_payload(session, order, supplier_name=None, item_count=None)

    items = list(
        (
            await session.execute(
                select(PurchaseOrderItem)
                .where(PurchaseOrderItem.purchase_order_id == order.id)
                .order_by(PurchaseOrderItem.sort_order, PurchaseOrderItem.id)
            )
        )
        .scalars()
        .all()
    )

    names = await _medicine_names(session, [item.medicine_id for item in items])

    payload.update(
        {
            "notes": order.notes,
            "items": [
                {
                    "id": item.id,
                    "medicine_id": item.medicine_id,
                    "medicine_name": names.get(item.medicine_id, ""),
                    "quantity": pricing_service.quantity_str(item.quantity),
                    "received_quantity": pricing_service.quantity_str(
                        item.received_quantity
                    ),
                    "unit_price": pricing_service.money_str(item.unit_cost),
                    "tax_amount": pricing_service.money_str(item.tax_amount),
                    "line_total": pricing_service.money_str(item.line_total),
                    "unit_id": item.unit_id,
                    "notes": item.notes,
                }
                for item in items
            ],
        }
    )
    return payload


async def _medicine_names(
    session: AsyncSession, medicine_ids: list[uuid.UUID]
) -> dict[uuid.UUID, str]:
    """The names of a page of medicines, in **one** query.

    A query per line would make the purchase-order list scale with the
    number of lines rather than the number of orders.
    """
    if not medicine_ids:
        return {}

    result = await session.execute(
        select(Medicine.id, Medicine.name).where(Medicine.id.in_(medicine_ids))
    )
    return {row[0]: row[1] for row in result.all()}


async def create_purchase_order(
    session: AsyncSession,
    *,
    supplier_id: uuid.UUID,
    expected_delivery_date: date | None,
    notes: str | None,
    items: list[LineInput],
    created_by: uuid.UUID,
    order_date: date | None = None,
) -> PurchaseOrder:
    """Create a purchase order.

    The number is minted from the `purchase_order` sequence inside this
    transaction, so a rolled-back order does not burn a number.
    """
    supplier = await supplier_service.get_active_supplier(session, supplier_id)

    business_date_value = order_date or business_date()
    priced = await _price_items(session, items, business_date=business_date_value)
    subtotal, tax_total, total = _sum_totals(priced)

    po_number = await number_sequence_service.next_number(
        session, PURCHASE_ORDER_SEQUENCE_KEY
    )

    order = PurchaseOrder(
        po_number=po_number,
        supplier_id=supplier.id,
        location_id=await _default_location_id(session),
        status=PO_STATUS_DRAFT,
        order_date=business_date_value,
        expected_delivery_date=expected_delivery_date,
        subtotal=subtotal,
        tax_total=tax_total,
        total_amount=total,
        notes=notes,
        created_by=created_by,
    )
    session.add(order)
    await session.flush()
    await session.refresh(order)

    for line in priced:
        session.add(
            PurchaseOrderItem(
                purchase_order_id=order.id,
                medicine_id=line["medicine_id"],
                quantity=line["quantity"],
                unit_id=line["unit_id"],
                unit_cost=line["unit_cost"],
                discount_percent=line["discount_percent"],
                tax_rate=line["tax_rate"],
                tax_amount=line["tax_amount"],
                line_total=line["line_total"],
                received_quantity=pricing_service.quantity(None),
                notes=line["notes"],
                sort_order=line["sort_order"],
            )
        )

    await session.flush()
    return order


async def update_purchase_order(
    session: AsyncSession,
    order: PurchaseOrder,
    *,
    expected_delivery_date: date | None,
    notes: str | None,
    items: list[LineInput] | None,
) -> PurchaseOrder:
    """Change a purchase order.

    Legal **only** while the order is a draft. Once it has been
    submitted it is a promise to the supplier, and once approved the
    goods receipt will be checked against it.
    """
    if order.status != PO_STATUS_DRAFT:
        raise ApiError(
            "validation.failed",
            "Only a draft purchase order can be changed.",
            params={
                "field": "status",
                "current_status": order.status,
                "attempted_status": PO_STATUS_DRAFT,
            },
        )

    if expected_delivery_date is not None:
        order.expected_delivery_date = expected_delivery_date
    if notes is not None:
        order.notes = notes

    if items is not None:
        priced = await _price_items(session, items, business_date=order.order_date)
        subtotal, tax_total, total = _sum_totals(priced)
        order.subtotal = subtotal
        order.tax_total = tax_total
        order.total_amount = total

        # The lines are **replaced**, not merged. A draft has received
        # nothing, so nothing can be lost by replacing them.
        existing = list(
            (
                await session.execute(
                    select(PurchaseOrderItem).where(
                        PurchaseOrderItem.purchase_order_id == order.id
                    )
                )
            )
            .scalars()
            .all()
        )
        for item in existing:
            await session.delete(item)
        await session.flush()

        for line in priced:
            session.add(
                PurchaseOrderItem(
                    purchase_order_id=order.id,
                    medicine_id=line["medicine_id"],
                    quantity=line["quantity"],
                    unit_id=line["unit_id"],
                    unit_cost=line["unit_cost"],
                    discount_percent=line["discount_percent"],
                    tax_rate=line["tax_rate"],
                    tax_amount=line["tax_amount"],
                    line_total=line["line_total"],
                    received_quantity=pricing_service.quantity(None),
                    notes=line["notes"],
                    sort_order=line["sort_order"],
                )
            )

    await session.flush()
    await session.refresh(order)
    return order


async def submit_purchase_order(
    session: AsyncSession, order: PurchaseOrder
) -> PurchaseOrder:
    """Move a draft to `pending_approval`.

    A second submit is refused: the order is already out of the owner's
    hands.
    """
    if order.status != PO_STATUS_DRAFT:
        raise ApiError(
            "validation.failed",
            "Only a draft purchase order can be submitted.",
            params={
                "field": "status",
                "current_status": order.status,
                "attempted_status": PO_STATUS_PENDING_APPROVAL,
            },
        )

    order.status = PO_STATUS_PENDING_APPROVAL
    await session.flush()
    await session.refresh(order)
    return order


async def approve_purchase_order(
    session: AsyncSession,
    order: PurchaseOrder,
    *,
    approved_by: uuid.UUID,
) -> PurchaseOrder:
    """Move a pending order to `approved`.

    Approval is the point at which the order becomes a commitment, so it
    records who approved it and when. The caller writes the audit row.
    """
    if order.status != PO_STATUS_PENDING_APPROVAL:
        raise ApiError(
            "validation.failed",
            "Only a pending purchase order can be approved.",
            params={
                "field": "status",
                "current_status": order.status,
                "attempted_status": PO_STATUS_APPROVED,
            },
        )

    order.status = PO_STATUS_APPROVED
    order.approved_by = approved_by
    order.approved_at = now()
    await session.flush()
    await session.refresh(order)
    return order


async def cancel_purchase_order(
    session: AsyncSession,
    order: PurchaseOrder,
    *,
    cancelled_by: uuid.UUID,
) -> PurchaseOrder:
    """Cancel a purchase order.

    A cancelled order is terminal — a good received against it would be
    goods nobody asked for.
    """
    if order.status not in (
        PO_STATUS_DRAFT,
        PO_STATUS_PENDING_APPROVAL,
        PO_STATUS_APPROVED,
        PO_STATUS_IN_TRANSIT,
    ):
        raise ApiError(
            "validation.failed",
            "That purchase order cannot be cancelled.",
            params={
                "field": "status",
                "current_status": order.status,
                "attempted_status": PO_STATUS_CANCELLED,
            },
        )

    order.status = PO_STATUS_CANCELLED
    await session.flush()
    await session.refresh(order)
    return order


async def recompute_received_status(session: AsyncSession, order: PurchaseOrder) -> str:
    """The order's status after a goods receipt was posted.

    `in_transit` is a **physical** state — the only event that proves
    goods moved is a receipt being posted — and `received` is the state
    every line has reached its ordered quantity.
    """
    items = list(
        (
            await session.execute(
                select(PurchaseOrderItem).where(
                    PurchaseOrderItem.purchase_order_id == order.id
                )
            )
        )
        .scalars()
        .all()
    )

    fully_received = all(item.received_quantity >= item.quantity for item in items)

    if fully_received:
        order.status = PO_STATUS_RECEIVED
    elif order.status in (PO_STATUS_APPROVED, PO_STATUS_IN_TRANSIT):
        order.status = PO_STATUS_IN_TRANSIT

    await session.flush()
    await session.refresh(order)
    return order.status
