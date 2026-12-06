"""The purchase — a supplier invoice, and the money it owes.

A purchase carries **two independent status axes**, and the reason they
are two columns rather than one is F-45: *"partial payment with received
goods is a valid combination"*. A purchase may be fully paid and half
received, or half paid and fully received. Collapsing the two into one
status would make at least one of those states unrepresentable.

- **`payment_status`** is recomputed from `paid_amount` against
  `total_amount` on every write. It is never accepted from a client.
- **`goods_receipt_status`** is driven by the goods receipts posted
  against this purchase, and never by the purchase's own state.

The totals are **computed from the lines**, never taken from the
request. A client-sent `total_amount` or `paid_amount` is ignored.

Payment happens **at post time**: `POST /purchases/{id}/post` accepts an
optional `payments` array and writes the paid amount, the balance due
and the payment status in the posting transaction. Settling a balance
*after* posting is Phase 7 — it needs the finance ledger.
"""

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.purchase_items import PurchaseItem
from app.models.purchases import (
    GOODS_RECEIPT_STATUS_PENDING,
    PAYMENT_STATUS_PAID,
    PAYMENT_STATUS_PARTIAL,
    PAYMENT_STATUS_UNPAID,
    PURCHASE_STATUS_CANCELLED,
    PURCHASE_STATUS_DRAFT,
    PURCHASE_STATUS_PAID,
    PURCHASE_STATUS_PARTIALLY_PAID,
    PURCHASE_STATUS_POSTED,
    Purchase,
)
from app.services import (
    number_sequence_service,
    pricing_service,
    purchase_order_service,
    supplier_service,
)

#: The number sequence for `PUR-{YYYY}-{NNNN}`.
PURCHASE_SEQUENCE_KEY = "purchase"


@dataclass(frozen=True)
class LineInput:
    """One line of a purchase, as the client sent it."""

    medicine_id: uuid.UUID
    quantity: Any
    unit_price: Any
    unit_id: uuid.UUID | None = None
    batch_number: str | None = None
    expiry_date: date | None = None
    notes: str | None = None


@dataclass(frozen=True)
class PaymentInput:
    """One payment applied at post time."""

    payment_method_id: uuid.UUID
    amount: Any
    reference_number: str | None = None
    notes: str | None = None


# --- helpers -----------------------------------------------------------------


async def _get_purchase(
    session: AsyncSession,
    purchase_id: uuid.UUID,
    *,
    for_update: bool = False,
) -> Purchase:
    """One purchase, or `404 purchase.not_found`."""
    query = select(Purchase).where(Purchase.id == purchase_id)
    if for_update:
        query = query.with_for_update()

    purchase = (await session.execute(query)).scalar_one_or_none()
    if purchase is None:
        raise ApiError(
            "purchase.not_found",
            "That purchase does not exist.",
            params={"purchase_id": str(purchase_id)},
        )
    return purchase


def _payment_status(paid_amount: Decimal, total_amount: Decimal) -> str:
    """The purchase's payment status, derived from what was paid.

    The same derivation the sale uses, applied on **every** write — the
    status is never accepted from a client.
    """
    if paid_amount <= 0:
        return PAYMENT_STATUS_UNPAID
    if paid_amount < total_amount:
        return PAYMENT_STATUS_PARTIAL
    return PAYMENT_STATUS_PAID


def _purchase_status(payment_status: str) -> str:
    """The purchase's own status, derived from the payment axis.

    A purchase that is partly paid is `partially_paid`; one that is
    fully paid is `paid`. Both are terminal — a posted purchase is not
    edited, only settled.
    """
    if payment_status == PAYMENT_STATUS_PAID:
        return PURCHASE_STATUS_PAID
    if payment_status == PAYMENT_STATUS_PARTIAL:
        return PURCHASE_STATUS_PARTIALLY_PAID
    return PURCHASE_STATUS_POSTED


async def _price_items(
    session: AsyncSession,
    items: list[LineInput],
    *,
    business_date: date,
) -> list[dict[str, Any]]:
    """Price the lines of a purchase, server-side.

    The client's price is the **cost** the supplier is charging; the tax
    is added on top by the server, from the `purchase` tax rule.
    """
    priced: list[dict[str, Any]] = []

    for sort_order, item in enumerate(items):
        medicine = await purchase_order_service._get_medicine(session, item.medicine_id)

        unit_id = item.unit_id if item.unit_id is not None else medicine.base_unit_id
        await purchase_order_service._get_unit(session, unit_id)

        quantity = purchase_order_service._parse_quantity(item.quantity, "quantity")
        unit_cost = purchase_order_service._parse_money(item.unit_price, "unit_price")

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
                "batch_number": item.batch_number,
                "expiry_date": item.expiry_date,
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
    """The purchase's subtotal, tax total and total.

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


# --- the purchase ------------------------------------------------------------


async def list_purchases(
    session: AsyncSession,
    *,
    supplier_id: uuid.UUID | None = None,
    status: str | None = None,
    payment_status: str | None = None,
    goods_receipt_status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The purchases, newest first."""
    query = select(Purchase)

    if supplier_id is not None:
        query = query.where(Purchase.supplier_id == supplier_id)
    if status:
        query = query.where(Purchase.status == status)
    if payment_status:
        query = query.where(Purchase.payment_status == payment_status)
    if goods_receipt_status:
        query = query.where(Purchase.goods_receipt_status == goods_receipt_status)

    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )

    result = await session.execute(
        query.order_by(Purchase.created_at.desc(), Purchase.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    purchases = list(result.scalars().all())

    payloads = [
        await _purchase_payload(session, purchase, supplier_name=None, item_count=None)
        for purchase in purchases
    ]
    return payloads, int(total or 0)


async def _purchase_payload(
    session: AsyncSession,
    purchase: Purchase,
    *,
    supplier_name: str | None,
    item_count: int | None,
) -> dict[str, Any]:
    """One purchase, as the API returns it."""
    if supplier_name is None:
        supplier = await supplier_service.get_supplier(session, purchase.supplier_id)
        supplier_name = supplier.name

    if item_count is None:
        item_count = int(
            await session.scalar(
                select(func.count())
                .select_from(PurchaseItem)
                .where(PurchaseItem.purchase_id == purchase.id)
            )
            or 0
        )

    return {
        "id": purchase.id,
        "purchase_number": purchase.purchase_number,
        "supplier_id": purchase.supplier_id,
        "supplier_name": supplier_name,
        "purchase_order_id": purchase.purchase_order_id,
        "status": purchase.status,
        "purchase_date": purchase.purchase_date,
        "subtotal": pricing_service.money_str(purchase.subtotal),
        "discount_total": pricing_service.money_str(purchase.discount_total),
        "tax_total": pricing_service.money_str(purchase.tax_total),
        "total_amount": pricing_service.money_str(purchase.total_amount),
        "paid_amount": pricing_service.money_str(purchase.paid_amount),
        "balance_due": pricing_service.money_str(purchase.balance_due),
        "payment_status": purchase.payment_status,
        "goods_receipt_status": purchase.goods_receipt_status,
        "item_count": item_count,
        "posted_at": purchase.posted_at.isoformat() if purchase.posted_at else None,
        "posted_by": None,
        "created_by": purchase.created_by,
        "created_at": purchase.created_at.isoformat(),
        "updated_at": purchase.updated_at.isoformat(),
    }


async def get_purchase(session: AsyncSession, purchase_id: uuid.UUID) -> Purchase:
    """One purchase, or `404 purchase.not_found`."""
    return await _get_purchase(session, purchase_id)


async def purchase_detail_payload(
    session: AsyncSession, purchase: Purchase
) -> dict[str, Any]:
    """One purchase, in full, with its lines."""
    payload = await _purchase_payload(
        session, purchase, supplier_name=None, item_count=None
    )

    items = list(
        (
            await session.execute(
                select(PurchaseItem)
                .where(PurchaseItem.purchase_id == purchase.id)
                .order_by(PurchaseItem.sort_order, PurchaseItem.id)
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
            "notes": purchase.notes,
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
                    "batch_number": item.batch_number,
                    "expiry_date": item.expiry_date,
                    "notes": item.notes,
                }
                for item in items
            ],
        }
    )
    return payload


async def find_purchase_by_idempotency_key(
    session: AsyncSession, idempotency_key: str
) -> Purchase | None:
    """The purchase an earlier attempt already wrote, if any."""
    return (
        await session.execute(
            select(Purchase).where(Purchase.idempotency_key == idempotency_key)
        )
    ).scalar_one_or_none()


async def create_purchase(
    session: AsyncSession,
    *,
    supplier_id: uuid.UUID,
    purchase_order_id: uuid.UUID | None,
    purchase_date: date | None,
    notes: str | None,
    items: list[LineInput],
    created_by: uuid.UUID,
    idempotency_key: str | None = None,
) -> tuple[Purchase, bool]:
    """Create a draft purchase.

    Returns the purchase and whether it was **already created** — a
    repeat of the same idempotency key returns the original purchase
    rather than writing a second one.

    The number is minted inside this transaction, so a rolled-back
    purchase does not burn a number.
    """
    if idempotency_key is not None:
        existing = await find_purchase_by_idempotency_key(session, idempotency_key)
        if existing is not None:
            return existing, True

    supplier = await supplier_service.get_active_supplier(session, supplier_id)

    business_date_value = purchase_date or purchase_order_service.business_date()

    if purchase_order_id is not None:
        order = await purchase_order_service._get_order(session, purchase_order_id)
        if order.supplier_id != supplier.id:
            raise ApiError(
                "validation.failed",
                "That purchase order belongs to a different supplier.",
                params={"field": "purchase_order_id"},
            )

    priced = await _price_items(session, items, business_date=business_date_value)
    subtotal, tax_total, total = _sum_totals(priced)

    purchase_number = await number_sequence_service.next_number(
        session, PURCHASE_SEQUENCE_KEY
    )

    purchase = Purchase(
        purchase_number=purchase_number,
        supplier_id=supplier.id,
        purchase_order_id=purchase_order_id,
        location_id=await purchase_order_service._default_location_id(session),
        status=PURCHASE_STATUS_DRAFT,
        payment_status=PAYMENT_STATUS_UNPAID,
        goods_receipt_status=GOODS_RECEIPT_STATUS_PENDING,
        purchase_date=business_date_value,
        subtotal=subtotal,
        discount_total=pricing_service.money(None),
        tax_total=tax_total,
        total_amount=total,
        paid_amount=pricing_service.money(None),
        balance_due=total,
        notes=notes,
        idempotency_key=idempotency_key,
        created_by=created_by,
    )
    session.add(purchase)
    await session.flush()
    await session.refresh(purchase)

    for line in priced:
        session.add(
            PurchaseItem(
                purchase_id=purchase.id,
                medicine_id=line["medicine_id"],
                batch_number=line["batch_number"],
                expiry_date=line["expiry_date"],
                quantity=line["quantity"],
                unit_id=line["unit_id"],
                unit_cost=line["unit_cost"],
                selling_price=pricing_service.money(None),
                mrp=pricing_service.money(None),
                discount_percent=line["discount_percent"],
                discount_amount=pricing_service.money(None),
                tax_rate=line["tax_rate"],
                tax_amount=line["tax_amount"],
                line_total=line["line_total"],
                received_quantity=pricing_service.quantity(None),
                medicine_name_snapshot=line["medicine_name"],
                notes=line["notes"],
                sort_order=line["sort_order"],
            )
        )

    await session.flush()
    return purchase, False


async def update_purchase(
    session: AsyncSession,
    purchase: Purchase,
    *,
    purchase_date: date | None,
    notes: str | None,
    items: list[LineInput] | None,
) -> Purchase:
    """Change a purchase.

    Legal **only** while it is a draft. A posted purchase is an invoice
    the supplier has issued; the correction is a purchase return, not an
    edit.
    """
    if purchase.status != PURCHASE_STATUS_DRAFT:
        raise ApiError(
            "validation.failed",
            "Only a draft purchase can be changed.",
            params={
                "field": "status",
                "current_status": purchase.status,
                "attempted_status": PURCHASE_STATUS_DRAFT,
            },
        )

    if purchase_date is not None:
        purchase.purchase_date = purchase_date
    if notes is not None:
        purchase.notes = notes

    if items is not None:
        priced = await _price_items(
            session, items, business_date=purchase.purchase_date
        )
        subtotal, tax_total, total = _sum_totals(priced)
        purchase.subtotal = subtotal
        purchase.tax_total = tax_total
        purchase.total_amount = total
        purchase.balance_due = total

        # The lines are **replaced**, not merged. A draft has received
        # nothing, so nothing can be lost by replacing them.
        existing = list(
            (
                await session.execute(
                    select(PurchaseItem).where(PurchaseItem.purchase_id == purchase.id)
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
                PurchaseItem(
                    purchase_id=purchase.id,
                    medicine_id=line["medicine_id"],
                    batch_number=line["batch_number"],
                    expiry_date=line["expiry_date"],
                    quantity=line["quantity"],
                    unit_id=line["unit_id"],
                    unit_cost=line["unit_cost"],
                    selling_price=pricing_service.money(None),
                    mrp=pricing_service.money(None),
                    discount_percent=line["discount_percent"],
                    discount_amount=pricing_service.money(None),
                    tax_rate=line["tax_rate"],
                    tax_amount=line["tax_amount"],
                    line_total=line["line_total"],
                    received_quantity=pricing_service.quantity(None),
                    medicine_name_snapshot=line["medicine_name"],
                    notes=line["notes"],
                    sort_order=line["sort_order"],
                )
            )

    await session.flush()
    await session.refresh(purchase)
    return purchase


async def post_purchase(
    session: AsyncSession,
    purchase: Purchase,
    *,
    payments: list[PaymentInput],
) -> Purchase:
    """Post a purchase — freeze the money and apply the payments.

    The totals are recomputed from the lines, the payments are applied,
    and the two axes are set:

    - `payment_status` from `paid_amount` against `total_amount`.
    - `goods_receipt_status` **unchanged** — it is driven by the goods
      receipts, not by this write.

    A fully-paid, half-received purchase is `payment_status='paid'` and
    `goods_receipt_status='partial'`, and that combination must remain
    expressible (F-45).
    """
    purchase = await _get_purchase(session, purchase.id, for_update=True)

    if purchase.status != PURCHASE_STATUS_DRAFT:
        raise ApiError(
            "purchase.not_posted",
            "Only a draft purchase can be posted.",
            params={
                "purchase_id": str(purchase.id),
                "current_status": purchase.status,
            },
        )

    # The money is recomputed from the lines, so a purchase whose lines
    # were edited after drafting posts at the right figure.
    items = list(
        (
            await session.execute(
                select(PurchaseItem)
                .where(PurchaseItem.purchase_id == purchase.id)
                .order_by(PurchaseItem.sort_order, PurchaseItem.id)
            )
        )
        .scalars()
        .all()
    )

    if not items:
        raise ApiError(
            "validation.failed",
            "A purchase needs at least one line.",
            params={"field": "items"},
        )

    subtotal = pricing_service.money(
        sum((item.line_total - item.tax_amount for item in items), Decimal("0"))
    )
    tax_total = pricing_service.money(
        sum((item.tax_amount for item in items), Decimal("0"))
    )
    total = pricing_service.money(subtotal + tax_total)

    paid = pricing_service.money(None)
    for payment in payments:
        amount = purchase_order_service._parse_money(payment.amount, "amount")
        if amount <= 0:
            raise ApiError(
                "validation.failed",
                "A payment amount must be greater than zero.",
                params={"field": "amount"},
            )
        paid = pricing_service.money(paid + amount)

    if paid > total:
        raise ApiError(
            "validation.failed",
            "The payments cannot exceed the total amount.",
            params={
                "field": "payments",
                "paid_amount": pricing_service.money_str(paid),
                "total_amount": pricing_service.money_str(total),
            },
        )

    payment_status = _payment_status(paid, total)

    purchase.subtotal = subtotal
    purchase.tax_total = tax_total
    purchase.total_amount = total
    purchase.paid_amount = paid
    purchase.balance_due = pricing_service.money(total - paid)
    purchase.payment_status = payment_status
    purchase.status = _purchase_status(payment_status)
    purchase.posted_at = purchase_order_service.now()

    await session.flush()
    await session.refresh(purchase)
    return purchase


async def cancel_purchase(session: AsyncSession, purchase: Purchase) -> Purchase:
    """Cancel a purchase.

    Only a draft can be cancelled — a posted purchase is an invoice the
    supplier has issued, and the correction for that is a purchase
    return, not a cancellation.
    """
    if purchase.status != PURCHASE_STATUS_DRAFT:
        raise ApiError(
            "validation.failed",
            "Only a draft purchase can be cancelled.",
            params={
                "field": "status",
                "current_status": purchase.status,
                "attempted_status": PURCHASE_STATUS_CANCELLED,
            },
        )

    purchase.status = PURCHASE_STATUS_CANCELLED
    await session.flush()
    await session.refresh(purchase)
    return purchase


__all__ = [
    "PURCHASE_SEQUENCE_KEY",
    "LineInput",
    "PaymentInput",
    "cancel_purchase",
    "create_purchase",
    "find_purchase_by_idempotency_key",
    "get_purchase",
    "list_purchases",
    "post_purchase",
    "purchase_detail_payload",
    "update_purchase",
]
