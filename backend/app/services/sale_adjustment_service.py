"""The adjustments to a posted sale — payments, voids and returns.

A posted sale is **immutable**. Money is never edited and a line is never
re-priced. The three corrections the till needs are therefore not edits but
**new documents against the sale**:

- an **additional tender** (`POST /sales/{id}/payments`) — a card
  payment settling the balance left by a cash tender. The sale's
  `payment_status` is recomputed from the sum of the tenders on every
  write, never accepted from a client (data-dictionary §9.1).
- a **void** (`POST /sales/{id}/void`) — the sale is marked `voided` and
  the stock comes back as **reversing** `stock_movements` rows. The sale
  row's money is never edited.
- a **return** (`POST /sales/{id}/returns`) — the goods come back and the
  customer is refunded **from the original sale lines' snapshots**, never
  from today's price (ACC-7). Restock is approved **per item**, so an
  item that is not restocked changes the money but not the stock.

Every write is **one transaction**, and every one of them takes an
`Idempotency-Key` — a repeat returns the original result rather than
writing a second document.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.sale_items import SaleItem
from app.models.sale_payments import SalePayment
from app.models.sale_return_items import SaleReturnItem
from app.models.sale_returns import SaleReturn
from app.models.sales import (
    PAYMENT_STATUS_PAID,
    PAYMENT_STATUS_PARTIAL,
    PAYMENT_STATUS_REFUNDED,
    PAYMENT_STATUS_UNPAID,
    STATUS_PARTIALLY_RETURNED,
    STATUS_POSTED,
    STATUS_RETURNED,
    STATUS_VOIDED,
    Sale,
)
from app.models.stock_movements import (
    MOVEMENT_SALE,
    MOVEMENT_SALE_RETURN,
    REFERENCE_SALE,
    StockMovement,
)
from app.schemas.sales import SaleReturnCreateRequest
from app.services import (
    audit_service,
    batch_selection_service,
    number_sequence_service,
    pricing_service,
    sale_service,
)

#: The number sequence for a return (`RET-{YYYY}-{NNNN}`).
SALE_RETURN_SEQUENCE_KEY = "sales_return"

#: The audit actions written here.
AUDIT_ACTION_PAYMENT_RECORDED = "sale.payment.recorded"
AUDIT_ACTION_SALE_VOIDED = "sale.voided"
AUDIT_ACTION_SALE_RETURNED = "sale.returned"

#: The entity type the audit trail names.
ENTITY_TYPE_SALE = "sale"
ENTITY_TYPE_SALE_RETURN = "sale_return"


def _now() -> datetime:
    """The current UTC time."""
    return datetime.now(UTC)


def _business_today() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka)."""
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


async def _load_sale(session: AsyncSession, sale_id: uuid.UUID) -> Sale:
    """The sale, or a `sale.not_found`."""
    sale = await sale_service.get_sale(session, sale_id)
    if sale is None:
        raise ApiError(
            "sale.not_found",
            "The sale was not found.",
            params={"sale_id": str(sale_id)},
        )
    return sale


def _assert_not_voided(sale: Sale) -> None:
    """A voided sale takes no more money and no more goods.

    A void is the end of the sale's life: it has been unwound by reversing
    movements, and accepting a tender or a return against it would write
    a document against a sale that no longer describes anything real.
    """
    if sale.status == STATUS_VOIDED:
        raise ApiError(
            "sale.already_posted",
            "This sale was voided and cannot be changed.",
            params={"sale_id": str(sale.id), "status": sale.status},
        )


def _assert_posted(sale: Sale) -> None:
    """Only a posted sale may be adjusted.

    A `pending` sale has never been finalised, so there is nothing to
    correct — and a voided one has already been unwound.
    """
    if sale.status == STATUS_VOIDED:
        raise ApiError(
            "sale.already_posted",
            "This sale was voided and cannot be changed.",
            params={"sale_id": str(sale.id), "status": sale.status},
        )
    if sale.status != STATUS_POSTED and sale.status not in (
        STATUS_PARTIALLY_RETURNED,
        STATUS_RETURNED,
    ):
        raise ApiError(
            "sale.already_posted",
            "This sale has not been posted.",
            params={"sale_id": str(sale.id), "status": sale.status},
        )


async def _sum_payments(session: AsyncSession, sale_id: uuid.UUID) -> Decimal:
    """The total tendered against a sale.

    Only **captured** tenders count. A pending, failed or reversed tender
    is not money in the till, so it does not move the payment status.
    """
    total = (
        await session.execute(
            select(func.coalesce(func.sum(SalePayment.applied_amount), 0)).where(
                SalePayment.sale_id == sale_id,
                SalePayment.status == "captured",
            )
        )
    ).scalar_one()
    return pricing_service.money(Decimal(total))


def _payment_status(paid_amount: Decimal, grand_total: Decimal) -> str:
    """The sale's payment status, derived from what was paid.

    This is the same derivation the checkout uses, and it is applied on
    **every** payment write — the status is never accepted from a client
    (data-dictionary §9.1).
    """
    if paid_amount <= 0:
        return PAYMENT_STATUS_UNPAID
    if paid_amount < grand_total:
        return PAYMENT_STATUS_PARTIAL
    return PAYMENT_STATUS_PAID


# --- the additional tender ----------------------------------------------------


@dataclass
class PaymentResult:
    """The outcome of recording a tender."""

    sale: Sale
    payment: SalePayment
    #: Whether this tender was **already** recorded — a repeat of the same
    #: idempotency key returns the original tender rather than a second.
    already_recorded: bool = False


async def record_payment(
    session: AsyncSession,
    sale_id: uuid.UUID,
    *,
    payment_method_id: uuid.UUID,
    amount: str | Decimal,
    reference_number: str | None = None,
    idempotency_key: str,
    actor_id: uuid.UUID,
) -> PaymentResult:
    """Record an additional tender against a posted sale.

    The tender is **applied** to the sale rather than merely taken: it
    settles the balance the earlier tenders left. The sale's
    `payment_status` is recomputed from the sum of the tenders on every
    write.

    A repeat of the same `Idempotency-Key` returns the original tender
    rather than writing a second one — the key lives in
    `sale_payments`'s own namespace, separate from `sales`'s, because a
    checkout and a payment are different operations (api-contracts §1.6).
    """
    existing = (
        await session.execute(
            select(SalePayment).where(SalePayment.idempotency_key == idempotency_key)
        )
    ).scalar_one_or_none()
    if existing is not None:
        sale = await _load_sale(session, sale_id)
        return PaymentResult(sale=sale, payment=existing, already_recorded=True)

    sale = await _load_sale(session, sale_id)
    _assert_posted(sale)

    method = await sale_service.get_payment_method(session, payment_method_id)
    if method is None:
        raise ApiError(
            "validation.failed",
            "A payment method was not found.",
            params={"payment_method_id": str(payment_method_id)},
        )
    if not method.is_active:
        raise ApiError(
            "payment.method_inactive",
            "This payment method is not active.",
            params={"payment_method_id": str(method.id), "code": method.code},
        )

    tender = pricing_service.money(sale_service.parse_decimal(amount))
    if tender <= 0:
        raise ApiError(
            "payment.amount_invalid",
            "The payment amount must be greater than zero.",
            params={"amount": str(amount)},
        )

    if method.requires_reference and not (
        reference_number and reference_number.strip()
    ):
        raise ApiError(
            "payment.reference_required",
            "This payment method requires a reference number.",
            params={"payment_method_id": str(method.id), "code": method.code},
        )

    # The tender settles the balance. It may not exceed the balance by
    # more than the sale's total: a tender above the grand total would be
    # **change** on a sale that is already settled, which is a different
    # operation and is refused here rather than silently absorbed.
    paid = await _sum_payments(session, sale.id)
    balance_due = pricing_service.money(sale.grand_total - paid)
    if tender > balance_due:
        raise ApiError(
            "sale.overpayment_not_allowed",
            "The tender is more than the balance due on this sale.",
            params={
                "amount": pricing_service.money_str(tender),
                "balance_due": pricing_service.money_str(balance_due),
            },
        )

    payment = SalePayment(
        sale_id=sale.id,
        payment_method_id=method.id,
        amount=tender,
        applied_amount=tender,
        change_amount=Decimal("0.00"),
        reference_number=reference_number,
        is_store_credit=method.is_credit,
        credit_amount=Decimal("0.00"),
        status="captured",
        idempotency_key=idempotency_key,
        created_by=actor_id,
    )
    session.add(payment)
    await session.flush()

    # The status is **recomputed**, never carried over.
    new_paid = pricing_service.money(paid + tender)
    sale.paid_amount = new_paid
    sale.change_amount = Decimal("0.00")
    sale.balance_due = pricing_service.money(sale.grand_total - new_paid)
    sale.payment_status = _payment_status(new_paid, sale.grand_total)

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_PAYMENT_RECORDED,
        entity_type=ENTITY_TYPE_SALE,
        entity_id=sale.id,
        actor_id=actor_id,
        after_data={
            "payment_id": str(payment.id),
            "payment_method_id": str(method.id),
            "amount": pricing_service.money_str(tender),
            "payment_status": sale.payment_status,
            "balance_due": pricing_service.money_str(sale.balance_due),
        },
        reason=reference_number,
    )

    return PaymentResult(sale=sale, payment=payment)


# --- the void ------------------------------------------------------------------


@dataclass
class VoidResult:
    """The outcome of voiding a sale."""

    sale: Sale
    #: The reversing movements written to put the stock back.
    movements: list[StockMovement] = field(default_factory=list)


async def void_sale(
    session: AsyncSession,
    sale_id: uuid.UUID,
    *,
    reason: str,
    actor_id: uuid.UUID,
) -> VoidResult:
    """Void a posted sale.

    The sale is marked `voided` and the stock comes back as **reversing**
    `stock_movements` rows — one per line, with the opposite sign. The
    ledger is append-only, so the sale's original movements stay and the
    reversal is a new row against them. The sale row's **money is never
    edited**: a void unwinds the sale's consequences, it does not rewrite
    its history.

    A sale with returns against it cannot be voided — the two operations
    would disagree about the stock (`sale.not_voidable`).
    """
    sale = await _load_sale(session, sale_id)
    _assert_posted(sale)

    # A sale with returns against it has already had stock come back.
    # Voiding it now would put the same stock back twice.
    returned = (
        await session.execute(
            select(func.count(SaleReturn.id)).where(SaleReturn.sale_id == sale.id)
        )
    ).scalar_one()
    if returned:
        raise ApiError(
            "sale.not_voidable",
            "This sale has returns against it and cannot be voided.",
            params={"sale_id": str(sale.id), "returns": int(returned)},
        )

    # The stock comes back. The movements are read from the ledger rather
    # than recomputed from the sale lines, because the ledger is the
    # truth: it holds what was actually taken, split across batches.
    movements = (
        (
            await session.execute(
                select(StockMovement)
                .where(
                    StockMovement.reference_type == REFERENCE_SALE,
                    StockMovement.reference_id == sale.id,
                    StockMovement.movement_type == MOVEMENT_SALE,
                )
                .order_by(StockMovement.occurred_at, StockMovement.id)
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )

    written: list[StockMovement] = []

    for movement in movements:
        level = await batch_selection_service.batch_stock_level(
            session,
            batch_id=movement.batch_id,
            location_id=movement.location_id,
            for_update=True,
        )
        if level is None:
            raise ApiError(
                "stock.location_mismatch",
                "This batch is not stocked at this location.",
                params={"batch_id": str(movement.batch_id)},
            )

        quantity_before = level.quantity_available
        quantity_after = pricing_service.quantity(
            quantity_before - movement.quantity_delta
        )

        reversal = StockMovement(
            movement_type=MOVEMENT_SALE,
            batch_id=movement.batch_id,
            location_id=movement.location_id,
            quantity_delta=pricing_service.quantity(-movement.quantity_delta),
            quantity_before=quantity_before,
            quantity_after=quantity_after,
            unit_cost_snapshot=pricing_service.money(movement.unit_cost_snapshot),
            reference_type=REFERENCE_SALE,
            reference_id=sale.id,
            reference_number=sale.sale_number,
            occurred_at=_now(),
            actor_id=actor_id,
            device_id=sale.device_id,
            notes=f"Void of {sale.sale_number}",
        )
        session.add(reversal)
        await session.flush()
        written.append(reversal)

        level.quantity_on_hand = pricing_service.quantity(
            level.quantity_on_hand - movement.quantity_delta
        )
        level.quantity_available = quantity_after
        level.version = level.version + 1
        level.last_movement_id = reversal.id

    # The sale's **status** changes — that is the one thing a void edits.
    # Its money does not.
    sale.status = STATUS_VOIDED
    sale.voided_at = _now()
    sale.void_reason = reason

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_SALE_VOIDED,
        entity_type=ENTITY_TYPE_SALE,
        entity_id=sale.id,
        actor_id=actor_id,
        before_data={"status": STATUS_POSTED},
        after_data={
            "status": STATUS_VOIDED,
            "reversing_movements": len(written),
        },
        reason=reason,
    )

    return VoidResult(sale=sale, movements=written)


# --- the return ----------------------------------------------------------------


@dataclass
class ReturnResult:
    """The outcome of processing a return."""

    sale: Sale
    sale_return: SaleReturn
    items: list[SaleReturnItem] = field(default_factory=list)
    #: Whether this return was **already** recorded — a repeat of the same
    #: idempotency key returns the original return.
    already_recorded: bool = False


async def _restock(
    session: AsyncSession,
    *,
    sale: Sale,
    item: SaleReturnItem,
    actor_id: uuid.UUID,
) -> StockMovement | None:
    """Put a returned item back on the shelf, if it was approved for it.

    A stock movement is written **only** for an item approved as
    restockable (ACC-7). An item that is quarantined or disposed of
    changes the money but not the stock.
    """
    if item.restock_quantity <= 0:
        return None

    level = await batch_selection_service.batch_stock_level(
        session,
        batch_id=item.batch_id,
        location_id=sale.location_id,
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
        movement_type=MOVEMENT_SALE_RETURN,
        batch_id=item.batch_id,
        location_id=sale.location_id,
        quantity_delta=pricing_service.quantity(item.restock_quantity),
        quantity_before=quantity_before,
        quantity_after=quantity_after,
        unit_cost_snapshot=pricing_service.money(item.unit_cost_snapshot),
        reference_type=REFERENCE_SALE,
        reference_id=sale.id,
        reference_number=sale.sale_number,
        occurred_at=_now(),
        actor_id=actor_id,
        device_id=sale.device_id,
        notes=f"Return {item.disposition}",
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


async def process_return(
    session: AsyncSession,
    sale_id: uuid.UUID,
    *,
    request: SaleReturnCreateRequest,
    idempotency_key: str,
    actor_id: uuid.UUID,
) -> ReturnResult:
    """Process a return against a posted sale.

    The refund is computed **from the original sale lines** — the unit
    price, the discount share and the tax share are read from the
    `sale_items` snapshots, never recomputed from today's price. A return
    priced at today's price would not be a refund of what the customer
    actually paid (ACC-7).

    Restock is approved **per item**: a stock movement is written only for
    an item approved as restockable.

    The refund policy is DEC-18: a refund goes to the original method or
    to store credit, and a **cash** refund needs explicit approval and is
    audited.
    """
    existing = (
        await session.execute(
            select(SaleReturn).where(SaleReturn.idempotency_key == idempotency_key)
        )
    ).scalar_one_or_none()
    if existing is not None:
        items = list(
            (
                await session.execute(
                    select(SaleReturnItem).where(
                        SaleReturnItem.sale_return_id == existing.id
                    )
                )
            )
            .scalars()
            .all()
        )
        sale = await _load_sale(session, sale_id)
        return ReturnResult(
            sale=sale,
            sale_return=existing,
            items=items,
            already_recorded=True,
        )

    sale = await _load_sale(session, sale_id)
    _assert_posted(sale)

    # The sale lines, once, keyed by id. A return names the lines it is
    # returning, and the money comes from these rows.
    sale_items = list(
        (
            await session.execute(
                select(SaleItem).where(SaleItem.sale_id == sale.id).with_for_update()
            )
        )
        .scalars()
        .all()
    )
    by_id = {item.id: item for item in sale_items}

    if not request.items:
        raise ApiError("validation.failed", "The return has no lines.")

    subtotal = Decimal("0.00")
    tax_total = Decimal("0.00")
    discount_total = Decimal("0.00")
    total_amount = Decimal("0.00")

    return_number = await number_sequence_service.next_number(
        session, SALE_RETURN_SEQUENCE_KEY
    )

    sale_return = SaleReturn(
        return_number=return_number,
        sale_id=sale.id,
        customer_id=sale.customer_id,
        location_id=sale.location_id,
        status="completed",
        return_date=_business_today(),
        reason_code=request.reason_code,
        reason_note=request.reason_note,
        restock_approved=request.restock_approved,
        idempotency_key=idempotency_key,
        created_by=actor_id,
    )
    session.add(sale_return)
    await session.flush()

    written: list[SaleReturnItem] = []

    for line in request.items:
        sale_item = by_id.get(line.sale_item_id)
        if sale_item is None:
            raise ApiError(
                "validation.failed",
                "A line on this return is not a line of this sale.",
                params={"sale_item_id": str(line.sale_item_id)},
            )

        quantity = pricing_service.quantity(sale_service.parse_decimal(line.quantity))
        if quantity <= 0:
            raise ApiError(
                "validation.failed",
                "The returned quantity must be greater than zero.",
                params={"quantity": line.quantity},
            )

        # A line cannot be returned more than it was sold.
        already_returned = 0
        for other in written:
            if other.sale_item_id == sale_item.id:
                already_returned += other.quantity
        if already_returned + quantity > sale_item.quantity:
            raise ApiError(
                "validation.failed",
                "More is being returned than was sold on this line.",
                params={
                    "sale_item_id": str(sale_item.id),
                    "sold": pricing_service.quantity_str(sale_item.quantity),
                    "returned": pricing_service.quantity_str(
                        already_returned + quantity
                    ),
                },
            )

        restock_quantity = pricing_service.quantity(
            sale_service.parse_decimal(line.restock_quantity)
        )
        if restock_quantity < 0 or restock_quantity > quantity:
            raise ApiError(
                "validation.failed",
                "The restocked quantity must be between zero and the quantity returned.",
                params={
                    "quantity": line.quantity,
                    "restock_quantity": line.restock_quantity,
                },
            )

        # The money comes from the **original line's snapshots**, scaled to
        # the quantity being returned. A partial return of a ten-unit line
        # refunds a tenth of what that line was worth.
        ratio = Decimal(quantity) / Decimal(sale_item.quantity)
        line_discount = pricing_service.money(sale_item.discount_amount * ratio)
        line_tax = pricing_service.money(sale_item.tax_amount * ratio)
        line_total = pricing_service.money(sale_item.line_total * ratio)

        subtotal = pricing_service.money(subtotal + line_total)
        tax_total = pricing_service.money(tax_total + line_tax)
        discount_total = pricing_service.money(discount_total + line_discount)
        total_amount = pricing_service.money(total_amount + line_total)

        item = SaleReturnItem(
            sale_return_id=sale_return.id,
            sale_item_id=sale_item.id,
            medicine_id=sale_item.medicine_id,
            batch_id=sale_item.batch_id,
            quantity=quantity,
            unit_id=sale_item.unit_id,
            unit_price=pricing_service.money(sale_item.unit_price),
            unit_cost_snapshot=pricing_service.money(sale_item.unit_cost_snapshot),
            discount_amount=line_discount,
            tax_amount=line_tax,
            line_total=line_total,
            restock_quantity=restock_quantity,
            disposition=line.disposition,
            reason_note=line.reason_note,
        )
        session.add(item)
        await session.flush()
        written.append(item)

        # Only an item approved as restockable writes a movement.
        await _restock(session, sale=sale, item=item, actor_id=actor_id)

    # The refund is bounded by the amount actually paid on the original
    # sale (DEC-18).
    paid = await _sum_payments(session, sale.id)
    refund = pricing_service.money(sale_service.parse_decimal(request.refund_amount))
    if refund < 0:
        raise ApiError(
            "validation.failed",
            "The refund amount cannot be negative.",
            params={"refund_amount": request.refund_amount},
        )
    if refund > paid:
        raise ApiError(
            "validation.failed",
            "The refund is more than was paid on this sale.",
            params={
                "refund_amount": pricing_service.money_str(refund),
                "paid": pricing_service.money_str(paid),
            },
        )

    # A **cash** refund needs explicit approval, and it is audited.
    refund_method = None
    if request.refund_method_id is not None:
        refund_method = await sale_service.get_payment_method(
            session, request.refund_method_id
        )
        if refund_method is None:
            raise ApiError(
                "validation.failed",
                "The refund method was not found.",
                params={"refund_method_id": str(request.refund_method_id)},
            )
        if refund_method.is_cash and not request.cash_refund_approved:
            raise ApiError(
                "sale.cash_refund_requires_approval",
                "A cash refund needs explicit approval.",
                params={"code": refund_method.code},
            )

    sale_return.subtotal = subtotal
    sale_return.tax_total = tax_total
    sale_return.discount_total = discount_total
    sale_return.total_amount = total_amount
    sale_return.refund_amount = refund
    sale_return.refund_method_id = (
        request.refund_method_id if request.refund_method_id is not None else None
    )
    sale_return.approved_by = actor_id
    sale_return.approved_at = _now()

    # The sale's **status** moves to partially returned or returned. Its
    # money does not change: the return is a separate document.
    total_returned = Decimal("0.00")
    for other in written:
        total_returned += other.quantity
    sold_total = Decimal("0.00")
    for sale_item in sale_items:
        sold_total += sale_item.quantity
    sale.status = (
        STATUS_RETURNED if total_returned >= sold_total else STATUS_PARTIALLY_RETURNED
    )

    if refund > 0:
        # The money goes back, so the sale's payment status follows.
        new_paid = pricing_service.money(paid - refund)
        sale.paid_amount = new_paid
        sale.balance_due = pricing_service.money(sale.grand_total - new_paid)
        sale.payment_status = (
            PAYMENT_STATUS_REFUNDED
            if new_paid <= 0
            else _payment_status(new_paid, sale.grand_total)
        )

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_SALE_RETURNED,
        entity_type=ENTITY_TYPE_SALE_RETURN,
        entity_id=sale_return.id,
        actor_id=actor_id,
        after_data={
            "sale_id": str(sale.id),
            "return_number": return_number,
            "refund_amount": pricing_service.money_str(refund),
            "items": len(written),
            "restock_approved": request.restock_approved,
        },
        reason=request.reason_note or request.reason_code,
    )

    return ReturnResult(sale=sale, sale_return=sale_return, items=written)
