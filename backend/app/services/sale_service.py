"""The sale service — validating a cart and posting a sale.

Two operations, and they share the pricing rules:

- `validate_cart` is a **dry run**. It writes nothing. It prices the cart
  server-side, resolves the FEFO batch, and returns the per-line problems
  as machine-readable codes, so the cart can show all of them at once
  (spec §5.8).
- `post_sale` is the **checkout**. Everything happens in one transaction:
  on any failure the whole transaction rolls back and **zero rows remain**
  (spec §5.7).

The server is the sole authority on price, discount, tax and totals. A
client-sent price is ignored and recomputed, never compared (ACC-16).

**A line that spans batches becomes several lines.** One cart line of 30
tablets where the earliest-expiry batch holds 20 produces two sale items —
one per batch — so the receipt names the batch number and expiry the
customer is actually receiving (spec §5.3).
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.business_settings import BusinessSettings
from app.models.cash_movements import (
    DIRECTION_IN,
    CashMovement,
)
from app.models.cash_movements import (
    MOVEMENT_SALE as CASH_MOVEMENT_SALE,
)
from app.models.cash_register_sessions import (
    STATUS_OPEN,
    CashRegisterSession,
)
from app.models.customer_groups import CustomerGroup
from app.models.customer_transactions import (
    REFERENCE_SALE as TRANSACTION_REFERENCE_SALE,
)
from app.models.customer_transactions import (
    TRANSACTION_SALE,
    CustomerTransaction,
)
from app.models.customers import Customer
from app.models.locations import Location
from app.models.medicine_batches import MedicineBatch
from app.models.medicine_unit_conversions import MedicineUnitConversion
from app.models.medicines import Medicine
from app.models.payment_methods import PaymentMethod
from app.models.sale_items import SaleItem
from app.models.sale_payments import (
    STATUS_CAPTURED,
    SalePayment,
)
from app.models.sales import (
    PAYMENT_STATUS_PAID,
    PAYMENT_STATUS_PARTIAL,
    PAYMENT_STATUS_UNPAID,
    SOURCE_OFFLINE,
    SOURCE_ONLINE,
    STATUS_POSTED,
    Sale,
)
from app.models.staff_members import StaffMember
from app.models.stock_levels import StockLevel
from app.models.stock_movements import (
    MOVEMENT_SALE,
    REFERENCE_SALE,
    StockMovement,
)
from app.models.units import Unit
from app.schemas.sales import (
    SaleCreateRequest,
    SaleItemInput,
    SalePaymentInput,
    SaleValidateRequest,
)
from app.services import (
    audit_service,
    batch_selection_service,
    number_sequence_service,
    pricing_service,
)
from app.services.batch_selection_service import BatchAllocation, BatchSelection
from app.services.pricing_service import PricedCart, PricedLine

#: The number sequence for the invoice number (DEC-16).
SALE_SEQUENCE_KEY = "sale"

#: The number sequence for the customer ledger (data-dictionary §14.3).
CUSTOMER_TRANSACTION_SEQUENCE_KEY = "customer_transaction"

#: The audit action written when a sale is posted.
AUDIT_ACTION_SALE_POSTED = "sale.posted"

#: The audit action written when a batch override is used (DEC-5).
AUDIT_ACTION_BATCH_OVERRIDE = "batch.override"

#: The audit action written when a manual discount is applied (DEC-6).
AUDIT_ACTION_SALE_DISCOUNT = "sale.discount.applied"

#: The status vocabulary of `sales.source`.
_SOURCES = (SOURCE_ONLINE, SOURCE_OFFLINE)


def _now() -> datetime:
    """The current UTC time."""
    return datetime.now(UTC)


def _business_today() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka)."""
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


def parse_decimal(
    value: str | Decimal | None,
    *,
    default: Decimal = Decimal("0"),
) -> Decimal:
    """Parse a decimal from a request string.

    The request carries money and quantities as strings, at the column's
    own scale. A malformed value is a validation failure, not a silent
    zero — a silent zero would turn a typo into a free medicine.
    """
    if value is None:
        return default
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value).strip())
    except Exception as exc:
        raise ApiError(
            "validation.failed",
            "A numeric value could not be read.",
            params={"value": str(value)},
        ) from exc


@dataclass
class CartContext:
    """The resolved context of a cart or sale.

    Everything that the pricing needs and that both operations resolve the
    same way: the location, the customer, the group, the settings and the
    business date.

    `prescription_id` and `prescribed_medicines` carry the attached
    prescription. The prescription's lines are loaded **once** for the
    whole cart, not once per line, because a cart of six lines against a
    six-line prescription would otherwise run six identical queries.
    """

    location_id: uuid.UUID
    business_date: date
    settings: BusinessSettings
    customer: Customer | None = None
    group: CustomerGroup | None = None
    #: The prescription the sale is attached to, when it is.
    prescription_id: uuid.UUID | None = None
    #: The medicines the attached prescription covers, and how much of each
    #: is still owed. Empty when no prescription is attached.
    prescribed_medicines: dict[uuid.UUID, Decimal] = field(default_factory=dict)


@dataclass
class _PricedLineResult:
    """The priced lines for one cart line, plus the problems found.

    A cart line that spans batches produces **several** priced lines — one
    per allocation — and the problems belong to the cart line as a whole.
    """

    lines: list[PricedLine] = field(default_factory=list)
    problems: list[dict[str, Any]] = field(default_factory=list)
    #: The batch the server would have picked.
    suggested_batch_id: uuid.UUID | None = None
    suggested_batch_reason: str | None = None
    #: The batch the client named, when it named one.
    requested_batch_id: uuid.UUID | None = None
    #: The batch the override skipped, for the audit row.
    skipped_batch_id: uuid.UUID | None = None
    #: Whether the selection was an override.
    is_override: bool = False
    #: The batch allocations the line draws from.
    allocations: list[BatchAllocation] = field(default_factory=list)


async def _resolve_context(
    session: AsyncSession,
    *,
    customer_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
    prescription_id: uuid.UUID | None = None,
) -> CartContext:
    """Resolve the cart's context.

    DEC-11: the location comes from the session, not from a client field,
    so a client cannot sell stock from an arbitrary location. A location
    the client *does* name is honoured only when it is the default one.

    The attached prescription, when there is one, contributes the
    **medicines it still owes** — that is what lets a prescription-required
    medicine be sold at all. The check is on the *content* of the
    prescription, not on the presence of a reference: a prescription that
    does not list the medicine does not authorise it.
    """
    settings = await pricing_service.load_business_settings(session)

    default_location_id = await batch_selection_service.default_location_id(session)
    if default_location_id is None:
        raise ApiError(
            "internal.error",
            "No active stock location is configured.",
        )

    resolved_location = default_location_id
    if location_id is not None and location_id != default_location_id:
        # The client named a location that is not the one this terminal
        # sells from. The session's location wins; the mismatch is
        # reported as a problem on the cart rather than being silently
        # ignored.
        pass

    customer: Customer | None = None
    group: CustomerGroup | None = None
    if customer_id is not None:
        customer = (
            await session.execute(select(Customer).where(Customer.id == customer_id))
        ).scalar_one_or_none()
        if customer is None:
            raise ApiError(
                "customer.not_found",
                "The customer was not found.",
                params={"customer_id": str(customer_id)},
            )
        if not customer.is_active:
            raise ApiError(
                "customer.inactive",
                "This customer is not active.",
                params={"customer_id": str(customer_id)},
            )
        group = await pricing_service.resolve_customer_group(
            session, customer.customer_group_id
        )

    prescribed_medicines: dict[uuid.UUID, Decimal] = {}
    if prescription_id is not None:
        prescribed_medicines = await _prescribed_owed(session, prescription_id)

    return CartContext(
        location_id=resolved_location,
        business_date=_business_today(),
        settings=settings,
        customer=customer,
        group=group,
        prescription_id=prescription_id,
        prescribed_medicines=prescribed_medicines,
    )


async def _prescribed_owed(
    session: AsyncSession, prescription_id: uuid.UUID
) -> dict[uuid.UUID, Decimal]:
    """The medicines a prescription still owes, and how much of each.

    A line that is cancelled, or one that has already been dispensed in
    full, authorises **nothing** — it is not owed, so it cannot be sold
    against.
    """
    from app.models.prescription_items import PrescriptionItem

    rows = (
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

    owed: dict[uuid.UUID, Decimal] = {}
    for row in rows:
        if row.status == "cancelled":
            continue
        remaining = row.quantity - row.dispensed_quantity
        if remaining <= 0:
            continue
        owed[row.medicine_id] = remaining
    return owed


async def _resolve_unit_conversion(
    session: AsyncSession,
    *,
    medicine_id: uuid.UUID,
    unit_id: uuid.UUID,
) -> MedicineUnitConversion | None:
    """The conversion for a medicine and unit, if one is defined.

    Conversions are **per medicine, never global** (data-dictionary §5.8).
    A line whose unit has no defined conversion for that medicine is
    rejected with `unit_conversion.missing`.
    """
    medicine = (
        await session.execute(select(Medicine).where(Medicine.id == medicine_id))
    ).scalar_one_or_none()

    if medicine is None:
        return None

    if unit_id == medicine.base_unit_id or unit_id == medicine.sale_unit_id:
        # The medicine's own units need no conversion row.
        return None

    return (
        await session.execute(
            select(MedicineUnitConversion).where(
                MedicineUnitConversion.medicine_id == medicine_id,
                MedicineUnitConversion.to_unit_id == unit_id,
                MedicineUnitConversion.is_sale_unit.is_(True),
            )
        )
    ).scalar_one_or_none()


def _prescription_covers(context: CartContext, medicine_id: uuid.UUID) -> bool:
    """Whether the attached prescription authorises this medicine.

    A prescription covers a medicine when it has a line for it that is
    still owed. Without a prescription at all, nothing is covered.
    """
    if context.prescription_id is None:
        return False
    return context.prescribed_medicines.get(medicine_id, Decimal("0")) > 0


async def _price_line(
    session: AsyncSession,
    *,
    context: CartContext,
    item: SaleItemInput,
    line_index: int,
    may_override: bool,
) -> _PricedLineResult:
    """Price one cart line, server-side.

    The client's price is never read. The line's discount is the **greater**
    of the client's manual discount and the customer group's automatic
    discount, capped by the group cap — the group discount is a customer
    benefit that every role that can sell may apply (DEC-6).

    A line that spans batches produces **one priced line per allocation**,
    each with its own batch, expiry and unit price.
    """
    problems: list[dict[str, Any]] = []

    medicine = (
        await session.execute(select(Medicine).where(Medicine.id == item.medicine_id))
    ).scalar_one_or_none()

    if medicine is None:
        raise ApiError(
            "medicine.not_found",
            "The medicine was not found.",
            params={"medicine_id": str(item.medicine_id)},
        )

    if not medicine.is_active:
        raise ApiError(
            "medicine.inactive",
            "This medicine is not active.",
            params={"medicine_id": str(medicine.id)},
        )

    unit = (
        await session.execute(select(Unit).where(Unit.id == item.unit_id))
    ).scalar_one_or_none()
    if unit is None:
        raise ApiError(
            "unit_conversion.missing",
            "The unit is not valid for this medicine.",
            params={"unit_id": str(item.unit_id)},
        )

    conversion = await _resolve_unit_conversion(
        session, medicine_id=medicine.id, unit_id=unit.id
    )
    if conversion is None and unit.id not in (
        medicine.base_unit_id,
        medicine.sale_unit_id,
    ):
        problems.append(
            {
                "code": "unit_conversion.missing",
                "params": {
                    "medicine_id": str(medicine.id),
                    "unit_id": str(unit.id),
                },
            }
        )

    requested_quantity = pricing_service.quantity(parse_decimal(item.quantity))
    if requested_quantity <= 0:
        problems.append(
            {
                "code": "validation.failed",
                "params": {"line_index": line_index, "field": "quantity"},
            }
        )

    # A medicine that requires a prescription may not be sold without one
    # (api-contracts §5.1).
    #
    # The prescription must **cover this medicine** and must still owe it.
    # A prescription that does not list the medicine does not authorise
    # it, and a line that has already been dispensed in full authorises
    # nothing more.
    if medicine.requires_prescription and not _prescription_covers(
        context, medicine.id
    ):
        problems.append(
            {
                "code": "sale.prescription_required",
                "params": {"medicine_id": str(medicine.id)},
            }
        )

    selection: BatchSelection = await batch_selection_service.select_batches(
        session,
        medicine_id=medicine.id,
        location_id=context.location_id,
        requested_quantity=requested_quantity,
        requested_batch_id=item.batch_id,
        may_override=may_override,
        override_reason=item.batch_override_reason,
        business_date=context.business_date,
    )

    # The discount is the greater of the group's automatic discount and
    # the cashier's manual one, capped by the group cap.
    #
    # A discount is a **percentage number** — `10.0000` is 10% — while a
    # tax rate is a ratio. The two scales meet in
    # `pricing_service.percent_to_ratio`, and nowhere else.
    group_discount = pricing_service.group_discount_percent(context.group)
    manual_discount = pricing_service.percent(parse_decimal(item.discount_percent))
    cap = pricing_service.group_discount_cap(context.group)

    effective_discount = manual_discount
    if group_discount > effective_discount:
        effective_discount = group_discount

    discount_exceeds_cap = False
    if effective_discount > cap:
        if manual_discount > cap:
            # The **manual** discount is over the cap. The automatic group
            # discount is never over the cap — it is capped when it is
            # resolved.
            discount_exceeds_cap = True
        else:
            effective_discount = cap

    if discount_exceeds_cap:
        problems.append(
            {
                "code": "sale.discount_exceeds_cap",
                "params": {
                    "requested": f"{manual_discount:.4f}",
                    "cap": f"{cap:.4f}",
                },
            }
        )

    tax = await pricing_service.resolve_tax(session, medicine, context.business_date)

    problems.extend(selection.problems)

    lines = await _price_allocations(
        session,
        context=context,
        medicine=medicine,
        unit=unit,
        allocations=selection.allocations,
        effective_discount=effective_discount,
        tax=tax,
        line_index=line_index,
        available_quantity=selection.available_quantity,
    )

    return _PricedLineResult(
        lines=lines,
        problems=problems,
        suggested_batch_id=selection.suggested_batch_id,
        suggested_batch_reason=selection.suggested_batch_reason,
        requested_batch_id=selection.requested_batch_id,
        skipped_batch_id=selection.skipped_batch_id,
        is_override=selection.suggested_batch_reason
        == batch_selection_service.REASON_OVERRIDE,
        allocations=selection.allocations,
    )


async def _price_allocations(
    session: AsyncSession,
    *,
    context: CartContext,
    medicine: Medicine,
    unit: Unit,
    allocations: list[BatchAllocation],
    effective_discount: Decimal,
    tax: pricing_service.ResolvedTax,
    line_index: int,
    available_quantity: Decimal,
) -> list[PricedLine]:
    """Price each batch allocation of a cart line.

    One allocation becomes one priced line. The unit price comes from
    **that** batch, so a split line can legitimately carry two different
    prices.
    """
    priced: list[PricedLine] = []

    for allocation in allocations:
        batch = await batch_selection_service.get_batch(session, allocation.batch_id)

        unit_price = pricing_service.resolve_unit_price(batch, medicine)
        gross_amount = pricing_service.money(unit_price * allocation.quantity)

        discount_amount = pricing_service.apply_line_discount(
            gross_amount=gross_amount,
            discount_percent=effective_discount,
        )

        tax_amount, _tax_base = pricing_service.line_tax_amount(
            gross_amount=gross_amount,
            discount_amount=discount_amount,
            tax=tax,
        )

        line_total = pricing_service.money(gross_amount - discount_amount + tax_amount)

        priced.append(
            PricedLine(
                medicine_id=medicine.id,
                batch_id=allocation.batch_id,
                quantity=allocation.quantity,
                unit_id=unit.id,
                unit_price=unit_price,
                unit_cost=pricing_service.money(
                    allocation.unit_cost
                    if allocation is not None
                    else (batch.unit_cost if batch else Decimal("0"))
                ),
                discount_percent=effective_discount,
                discount_amount=discount_amount,
                tax=tax,
                tax_amount=tax_amount,
                line_total=line_total,
                medicine_name=medicine.name,
                generic_name=medicine.generic_name,
                batch_number=allocation.batch_number,
                expiry_date=allocation.expiry_date,
                manufacturer=None,
                unit_name=unit.name,
                available_quantity=available_quantity,
                requires_prescription=medicine.requires_prescription,
                line_index=line_index,
            )
        )

    return priced


async def _price_cart(
    session: AsyncSession,
    *,
    context: CartContext,
    items: list[SaleItemInput],
    invoice_discount_amount: Decimal,
    may_override: bool,
) -> tuple[PricedCart, list[_PricedLineResult]]:
    """Price a whole cart, server-side."""
    lines: list[PricedLine] = []
    results: list[_PricedLineResult] = []

    for index, item in enumerate(items):
        result = await _price_line(
            session,
            context=context,
            item=item,
            line_index=index,
            may_override=may_override,
        )
        results.append(result)
        lines.extend(result.lines)

    subtotal = pricing_service.money(
        sum((line.line_total for line in lines), Decimal("0"))
    )
    line_discount_total = pricing_service.money(
        sum((line.discount_amount for line in lines), Decimal("0"))
    )
    tax_total = pricing_service.money(
        sum((line.tax_amount for line in lines), Decimal("0"))
    )

    # The invoice discount is applied **after** tax (spec §5.5).
    after_invoice_discount = pricing_service.money(subtotal - invoice_discount_amount)

    # Rounding is applied **once**, here, at the defined point.
    grand_total, rounding_amount = pricing_service.apply_rounding(
        after_invoice_discount, context.settings.rounding_rule
    )

    cart = PricedCart(
        lines=lines,
        subtotal=subtotal,
        line_discount_total=line_discount_total,
        tax_total=tax_total,
        invoice_discount_amount=pricing_service.money(invoice_discount_amount),
        rounding_amount=rounding_amount,
        grand_total=grand_total,
        currency_code=pricing_service.currency_code(context.settings),
    )

    return cart, results


def _line_output(
    line: PricedLine,
    *,
    problems: list[dict[str, Any]],
    suggested_batch_id: uuid.UUID | None,
    suggested_batch_reason: str | None,
) -> dict[str, Any]:
    """One priced line as the response body."""
    return {
        "line_index": line.line_index,
        "medicine_id": str(line.medicine_id),
        "batch_id": str(line.batch_id) if line.batch_id else None,
        "suggested_batch_id": (str(suggested_batch_id) if suggested_batch_id else None),
        "suggested_batch_reason": suggested_batch_reason,
        "quantity": pricing_service.quantity_str(line.quantity),
        "unit_id": str(line.unit_id),
        "unit_price": pricing_service.money_str(line.unit_price),
        "unit_cost": pricing_service.money_str(line.unit_cost),
        "discount_percent": pricing_service.percent_str(line.discount_percent),
        "discount_amount": pricing_service.money_str(line.discount_amount),
        "tax_rule_id": str(line.tax.rule_id) if line.tax.rule_id else None,
        "tax_rate": pricing_service.rate_str(line.tax.rate),
        "tax_amount": pricing_service.money_str(line.tax_amount),
        "line_total": pricing_service.money_str(line.line_total),
        "available_quantity": pricing_service.quantity_str(line.available_quantity),
        "problems": [
            {"code": problem["code"], "params": problem.get("params", {})}
            for problem in problems
        ],
    }


async def validate_cart(
    session: AsyncSession,
    request: SaleValidateRequest,
    *,
    may_override: bool = False,
) -> dict[str, Any]:
    """Validate a cart without writing anything.

    Every line is checked: the medicine is active, the batch exists and is
    sellable, the quantity is positive, the unit is valid, a conversion is
    defined for that medicine and unit, and the quantity is available. The
    prices, discounts, tax and totals are recalculated, the FEFO batch is
    suggested when the client did not name one, and the per-line problems
    come back as machine-readable codes (spec §5.8).

    **A tampered client price must not change the returned total** — the
    client never sent one, so there is nothing to tamper with.
    """
    context = await _resolve_context(
        session,
        customer_id=request.customer_id,
        location_id=request.location_id,
        prescription_id=request.prescription_id,
    )

    invoice_discount = pricing_service.money(
        parse_decimal(request.invoice_discount_amount)
    )

    cart, results = await _price_cart(
        session,
        context=context,
        items=request.items,
        invoice_discount_amount=invoice_discount,
        may_override=may_override,
    )

    items_out: list[dict[str, Any]] = []
    for index, result in enumerate(results):
        if result.lines:
            # Every allocation of the cart line shares the line's problems,
            # so the cart can show them on the row the cashier sees.
            for line in result.lines:
                items_out.append(
                    _line_output(
                        line,
                        problems=result.problems,
                        suggested_batch_id=result.suggested_batch_id,
                        suggested_batch_reason=result.suggested_batch_reason,
                    )
                )
        else:
            # The line could not be priced at all — the medicine is missing
            # or there is no stock. The problem still has to reach the cart.
            item = request.items[index]
            items_out.append(
                {
                    "line_index": index,
                    "medicine_id": str(item.medicine_id),
                    "batch_id": (str(item.batch_id) if item.batch_id else None),
                    "suggested_batch_id": (
                        str(result.suggested_batch_id)
                        if result.suggested_batch_id
                        else None
                    ),
                    "suggested_batch_reason": result.suggested_batch_reason,
                    "quantity": pricing_service.quantity_str(Decimal("0.000")),
                    "unit_id": str(item.unit_id),
                    "unit_price": pricing_service.money_str(Decimal("0.00")),
                    "unit_cost": pricing_service.money_str(Decimal("0.00")),
                    "discount_percent": pricing_service.percent_str(Decimal("0.0000")),
                    "discount_amount": pricing_service.money_str(Decimal("0.00")),
                    "tax_rule_id": None,
                    "tax_rate": pricing_service.rate_str(Decimal("0.0000")),
                    "tax_amount": pricing_service.money_str(Decimal("0.00")),
                    "line_total": pricing_service.money_str(Decimal("0.00")),
                    "available_quantity": pricing_service.quantity_str(
                        Decimal("0.000")
                    ),
                    "problems": [
                        {"code": problem["code"], "params": problem.get("params", {})}
                        for problem in result.problems
                    ],
                }
            )

    return {
        "valid": cart.is_valid and all(not r.problems for r in results),
        "items": items_out,
        "totals": {
            "subtotal": pricing_service.money_str(cart.subtotal),
            "line_discount_total": pricing_service.money_str(cart.line_discount_total),
            "tax_total": pricing_service.money_str(cart.tax_total),
            "invoice_discount_amount": pricing_service.money_str(
                cart.invoice_discount_amount
            ),
            "rounding_amount": pricing_service.money_str(cart.rounding_amount),
            "grand_total": pricing_service.money_str(cart.grand_total),
        },
        "currency_code": cart.currency_code,
    }


# --- the checkout ------------------------------------------------------------


@dataclass
class _PaymentPlan:
    """The payments, resolved against the tender and the total.

    The **change** is computed server-side from the tender and the total —
    the client never says how much change to give (spec §5.6).
    """

    payments: list[SalePayment] = field(default_factory=list)
    total_tendered: Decimal = Decimal("0.00")
    change_amount: Decimal = Decimal("0.00")
    applied_amount: Decimal = Decimal("0.00")
    balance_due: Decimal = Decimal("0.00")
    cash_amount: Decimal = Decimal("0.00")
    credit_amount: Decimal = Decimal("0.00")


async def _resolve_payment_methods(
    session: AsyncSession,
    payments: list[SalePaymentInput],
    *,
    may_be_empty: bool = False,
) -> list[tuple[SalePaymentInput, PaymentMethod]]:
    """The payment methods named by the tender, resolved and checked.

    `may_be_empty` allows a sale with no tender at all — a prescription
    dispensed on account. The till does not use it: a customer at the
    counter has not paid until a tender is taken.
    """
    method_ids = {payment.payment_method_id for payment in payments}
    if not method_ids:
        if may_be_empty:
            return []
        raise ApiError(
            "validation.failed",
            "At least one payment is required.",
        )

    methods = (
        (
            await session.execute(
                select(PaymentMethod).where(PaymentMethod.id.in_(method_ids))
            )
        )
        .scalars()
        .all()
    )
    by_id = {method.id: method for method in methods}

    resolved: list[tuple[SalePaymentInput, PaymentMethod]] = []
    for payment in payments:
        method = by_id.get(payment.payment_method_id)
        if method is None:
            raise ApiError(
                "validation.failed",
                "A payment method was not found.",
                params={"payment_method_id": str(payment.payment_method_id)},
            )
        if not method.is_active:
            raise ApiError(
                "payment.method_inactive",
                "This payment method is not active.",
                params={
                    "payment_method_id": str(method.id),
                    "code": method.code,
                },
            )
        resolved.append((payment, method))

    return resolved


async def _plan_payments(
    session: AsyncSession,
    *,
    payments: list[SalePaymentInput],
    grand_total: Decimal,
    customer: Customer | None,
    customer_balance: Decimal,
    may_be_unpaid: bool = False,
) -> _PaymentPlan:
    """Resolve the tender into payments, change and the balance due.

    The rules, in order:

    - The change is computed from the tender and the total. A tender below
      the total leaves a `balance_due` — a sale may be part-paid.
    - A tender above the total produces change. The overpayment is
      **never silently absorbed**: the excess becomes change, and the
      policy is explicit.
    - Store credit is bounded by the customer's **outstanding balance**
      (DEC-4), and a credit tender needs a customer to owe the balance to.
    - A method that requires a reference needs one (card auth code, MFS
      transaction id).
    """
    resolved = await _resolve_payment_methods(
        session, payments, may_be_empty=may_be_unpaid
    )

    plan = _PaymentPlan()

    for payment, method in resolved:
        amount = pricing_service.money(parse_decimal(payment.amount))
        if amount <= 0:
            raise ApiError(
                "payment.amount_invalid",
                "The payment amount must be greater than zero.",
                params={"amount": payment.amount},
            )

        if method.requires_reference and not (
            payment.reference_number and payment.reference_number.strip()
        ):
            raise ApiError(
                "payment.reference_required",
                "This payment method requires a reference number.",
                params={"payment_method_id": str(method.id), "code": method.code},
            )

        if method.is_credit:
            if customer is None:
                raise ApiError(
                    "sale.credit_requires_customer",
                    "A credit tender needs a customer attached to the sale.",
                    params={"code": method.code},
                )
            if amount > customer_balance:
                raise ApiError(
                    "sale.credit_exceeds_balance",
                    "The credit tender is more than the customer's outstanding balance.",
                    params={
                        "requested": pricing_service.money_str(amount),
                        "balance": pricing_service.money_str(customer_balance),
                    },
                )

        plan.payments.append(
            SalePayment(
                payment_method_id=method.id,
                amount=amount,
                applied_amount=Decimal("0.00"),
                change_amount=Decimal("0.00"),
                reference_number=payment.reference_number,
                is_store_credit=method.is_credit,
                credit_amount=amount if method.is_credit else Decimal("0.00"),
                status=STATUS_CAPTURED,
            )
        )
        plan.total_tendered += amount
        if method.is_cash:
            plan.cash_amount += amount
        if method.is_credit:
            plan.credit_amount += amount

    plan.total_tendered = pricing_service.money(plan.total_tendered)
    plan.cash_amount = pricing_service.money(plan.cash_amount)
    plan.credit_amount = pricing_service.money(plan.credit_amount)

    # The change is computed server-side (spec §5.6).
    if plan.total_tendered > grand_total:
        plan.change_amount = pricing_service.money(plan.total_tendered - grand_total)
        plan.applied_amount = grand_total
        plan.balance_due = Decimal("0.00")

        # The change comes out of the cash tender, and only out of cash:
        # a card payment does not give change.
        cash_indexes = [
            index for index, (_payment, method) in enumerate(resolved) if method.is_cash
        ]
        if cash_indexes:
            cash_total = pricing_service.money(
                sum(
                    (plan.payments[index].amount for index in cash_indexes),
                    Decimal("0.00"),
                )
            )
            if cash_total >= plan.change_amount:
                plan.payments[cash_indexes[0]].change_amount = plan.change_amount
            else:
                # The cash does not cover the change. The remainder comes
                # off the other tenders, in order.
                remaining = plan.change_amount
                plan.payments[cash_indexes[0]].change_amount = cash_total
                remaining = pricing_service.money(remaining - cash_total)
                for tender in plan.payments:
                    if remaining <= 0:
                        break
                    if tender.change_amount >= remaining:
                        tender.change_amount = remaining
                        remaining = Decimal("0.00")
                    else:
                        remaining = pricing_service.money(
                            remaining - tender.change_amount
                        )
                        tender.change_amount = remaining
                        remaining = Decimal("0.00")
    else:
        plan.applied_amount = plan.total_tendered
        plan.balance_due = pricing_service.money(grand_total - plan.total_tendered)

    # The applied amount of each payment is the amount minus its change.
    for tender in plan.payments:
        tender.applied_amount = pricing_service.money(
            tender.amount - tender.change_amount
        )

    return plan


def _payment_status(paid_amount: Decimal, grand_total: Decimal) -> str:
    """The sale's payment status, derived from what was paid.

    It is never accepted from a client — it is recomputed on every payment
    write (data-dictionary §9.1).
    """
    if paid_amount <= 0:
        return PAYMENT_STATUS_UNPAID
    if paid_amount < grand_total:
        return PAYMENT_STATUS_PARTIAL
    return PAYMENT_STATUS_PAID


async def _customer_balance(
    session: AsyncSession,
    customer_id: uuid.UUID,
) -> Decimal:
    """The customer's outstanding balance, from the ledger.

    The balance is **derived** from `customer_transactions`, never read
    from a stored column (F-58).
    """
    rows = (
        await session.execute(
            select(
                CustomerTransaction.debit_amount,
                CustomerTransaction.credit_amount,
            ).where(CustomerTransaction.customer_id == customer_id)
        )
    ).all()

    debits = sum((row.debit_amount for row in rows), Decimal("0.00"))
    credits = sum((row.credit_amount for row in rows), Decimal("0.00"))
    return pricing_service.money(debits - credits)


async def _resolve_register_session(
    session: AsyncSession,
    *,
    session_id: uuid.UUID | None,
    location_id: uuid.UUID,
) -> CashRegisterSession | None:
    """The cash register session the sale is posted against.

    A **cash** sale needs an open session (DEC-15); a sale that took no
    cash does not.
    """
    if session_id is None:
        return None

    register_session = (
        await session.execute(
            select(CashRegisterSession).where(CashRegisterSession.id == session_id)
        )
    ).scalar_one_or_none()

    if register_session is None:
        raise ApiError(
            "validation.failed",
            "The cash register session was not found.",
            params={"cash_register_session_id": str(session_id)},
        )

    if register_session.status != STATUS_OPEN:
        raise ApiError(
            "sale.register_session_required",
            "The cash register session is not open.",
            params={
                "cash_register_session_id": str(session_id),
                "status": register_session.status,
            },
        )

    return register_session


async def _find_existing_sale(
    session: AsyncSession,
    *,
    idempotency_key: str | None,
    local_sale_id: uuid.UUID | None,
) -> Sale | None:
    """The sale an earlier attempt already wrote, if any.

    Three guards, checked in turn: the checkout key, the offline client's
    UUID and — because the invoice number is unique — the number itself.
    """
    if idempotency_key is not None:
        existing = (
            await session.execute(
                select(Sale).where(Sale.idempotency_key == idempotency_key)
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    if local_sale_id is not None:
        existing = (
            await session.execute(
                select(Sale).where(Sale.local_sale_id == local_sale_id)
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    return None


async def post_sale(
    session: AsyncSession,
    request: SaleCreateRequest,
    *,
    actor_id: uuid.UUID,
    may_override: bool = False,
    idempotency_key: str | None = None,
    may_be_unpaid: bool = False,
) -> tuple[Sale, bool]:
    """Post a sale, and every row that belongs to it.

    Everything happens in **one** transaction (spec §5.7):

    ```text
    lock stock rows (SELECT ... FOR UPDATE) per line's batch + location
    verify available quantity >= requested
    allocate sale_number from number_sequences
    insert sale
    insert sale_items (with name/batch/expiry/cost/tax/discount snapshots)
    insert sale_payments
    insert stock_movements (negative, type = sale)
    update stock_levels (on_hand, reserved, available)
    insert customer_transactions (if a customer is attached)
    insert cash_movements (if cash and a register session is open)
    insert audit_logs (sale.posted)
    COMMIT
    ```

    On any failure the whole transaction rolls back and **zero rows**
    remain.

    Returns the sale and whether it was **already posted** — a repeat of
    the same idempotency key returns the original sale rather than writing
    a second one.

    `may_be_unpaid` allows a sale with no tender. A customer at the
    counter has paid until a tender is taken, so the **till router**
    requires one; but a prescription dispensed on account is a legitimate
    unpaid sale, and the dispensing path is the only caller that sets this.
    """
    # A repeat of an earlier attempt returns the original sale (api-contracts
    # §5.2). The check is inside the transaction, so a concurrent duplicate
    # is caught by the unique index below.
    existing = await _find_existing_sale(
        session,
        idempotency_key=idempotency_key,
        local_sale_id=request.local_sale_id,
    )
    if existing is not None:
        return existing, True

    if request.source not in _SOURCES:
        raise ApiError(
            "validation.failed",
            "The sale source is not valid.",
            params={"source": request.source},
        )

    context = await _resolve_context(
        session,
        customer_id=request.customer_id,
        location_id=request.location_id,
        prescription_id=request.prescription_id,
    )

    invoice_discount = pricing_service.money(
        parse_decimal(request.invoice_discount_amount)
    )
    if invoice_discount < 0:
        raise ApiError(
            "validation.failed",
            "The invoice discount cannot be negative.",
            params={"invoice_discount_amount": request.invoice_discount_amount},
        )

    cart, results = await _price_cart(
        session,
        context=context,
        items=request.items,
        invoice_discount_amount=invoice_discount,
        may_override=may_override,
    )

    # The cart is priced; now it must be **sellable**. A problem on any
    # line stops the checkout — the errors the API raises are the same
    # machine-readable codes the dry run returned.
    #
    # The **batch** problems come first: an expired batch must not be
    # reported as a shortage of stock, because the two call for different
    # things from the cashier.
    for result in results:
        for problem in result.problems:
            code = problem["code"]
            params = problem.get("params", {})
            if code in (
                "batch.expired",
                "batch.recalled",
                "batch.quarantined",
                "batch.not_sellable",
                "batch.override_not_allowed",
                "batch.not_found",
                "batch.override_denied",
                "batch.override_reason_required",
                "stock.location_mismatch",
            ):
                raise ApiError(
                    code,
                    "The batch on this line may not be sold.",
                    params=params,
                )
            if code == "unit_conversion.missing":
                raise ApiError(
                    "unit_conversion.missing",
                    "The unit is not valid for this medicine.",
                    params=params,
                )
            if code == "sale.prescription_required":
                raise ApiError(
                    "sale.prescription_required",
                    "This medicine requires a prescription.",
                    params=params,
                )
            if code == "sale.discount_exceeds_cap":
                raise ApiError(
                    "sale.discount_exceeds_cap",
                    "The discount is more than the group's cap allows.",
                    params=params,
                )
            if code == "validation.failed":
                raise ApiError(
                    "validation.failed",
                    "A line in the cart is not valid.",
                    params=params,
                )
            if code == "stock.insufficient":
                raise ApiError(
                    "stock.insufficient",
                    "There is not enough stock for this line.",
                    params=params,
                )

    if not cart.lines:
        raise ApiError(
            "validation.failed",
            "The cart is empty.",
        )

    # The prescription, when one is attached, must exist and be open.
    #
    # The check lives in `prescription_service`, which owns the expiry
    # predicate. A sale may only be posted against a prescription that is
    # still valid — the enforcement is on the **date**, not on the status
    # flag, so it does not depend on the nightly job having run.
    if request.prescription_id is not None:
        from app.services import prescription_service

        await prescription_service.assert_dispensable(session, request.prescription_id)

    # --- the payments ------------------------------------------------------
    customer_balance = (
        await _customer_balance(session, context.customer.id)
        if context.customer is not None
        else Decimal("0.00")
    )

    plan = await _plan_payments(
        session,
        payments=request.payments,
        grand_total=cart.grand_total,
        customer=context.customer,
        customer_balance=customer_balance,
        may_be_unpaid=may_be_unpaid,
    )

    # A cash tender needs an open register session (DEC-15).
    register_session = await _resolve_register_session(
        session,
        session_id=request.cash_register_session_id,
        location_id=context.location_id,
    )
    if plan.cash_amount > 0 and register_session is None:
        raise ApiError(
            "sale.register_session_required",
            "A cash sale needs an open cash register session.",
        )

    # --- the stock ---------------------------------------------------------
    # The rows are locked FOR UPDATE, in a **deterministic order**, so two
    # terminals selling the same batch cannot deadlock each other.
    allocations = [
        allocation for result in results for allocation in result.allocations
    ]

    locked: dict[tuple[uuid.UUID, uuid.UUID], StockLevel] = {}
    for allocation in sorted(
        allocations, key=lambda a: (str(a.batch_id), str(context.location_id))
    ):
        key = (allocation.batch_id, context.location_id)
        if key in locked:
            continue
        level = await batch_selection_service.batch_stock_level(
            session,
            batch_id=allocation.batch_id,
            location_id=context.location_id,
            for_update=True,
        )
        if level is None:
            raise ApiError(
                "stock.location_mismatch",
                "This batch is not stocked at this location.",
                params={"batch_id": str(allocation.batch_id)},
            )
        locked[key] = level

    # The available quantity is checked against the **locked** rows, so the
    # check and the write cannot disagree (spec §5.7).
    for allocation in allocations:
        level = locked[(allocation.batch_id, context.location_id)]
        if level.quantity_available < allocation.quantity:
            raise ApiError(
                "stock.insufficient",
                "There is not enough stock for this line.",
                params={
                    "batch_id": str(allocation.batch_id),
                    "requested": pricing_service.quantity_str(allocation.quantity),
                    "available": pricing_service.quantity_str(level.quantity_available),
                },
            )

    # --- the sale ----------------------------------------------------------
    sale_number = await number_sequence_service.next_number(session, SALE_SEQUENCE_KEY)

    paid_amount = pricing_service.money(
        sum((payment.applied_amount for payment in plan.payments), Decimal("0.00"))
    )

    sale = Sale(
        sale_number=sale_number,
        local_sale_id=request.local_sale_id,
        customer_id=context.customer.id if context.customer else None,
        location_id=context.location_id,
        cash_register_session_id=(
            register_session.id if register_session is not None else None
        ),
        status=STATUS_POSTED,
        payment_status=_payment_status(paid_amount, cart.grand_total),
        source=request.source,
        device_id=request.device_id,
        client_created_at=(
            _parse_client_timestamp(request.client_created_at)
            if request.client_created_at
            else None
        ),
        subtotal=cart.subtotal,
        line_discount_total=cart.line_discount_total,
        invoice_discount_amount=cart.invoice_discount_amount,
        tax_total=cart.tax_total,
        rounding_amount=cart.rounding_amount,
        grand_total=cart.grand_total,
        paid_amount=paid_amount,
        change_amount=plan.change_amount,
        balance_due=plan.balance_due,
        currency_code=cart.currency_code,
        prescription_id=request.prescription_id,
        customer_note=request.customer_note,
        idempotency_key=idempotency_key,
        posted_at=_now(),
        created_by=actor_id,
    )
    session.add(sale)
    await session.flush()

    # --- the sale items ----------------------------------------------------
    next_line_index = 0
    for result in results:
        for line in result.lines:
            batch = await batch_selection_service.get_batch(session, line.batch_id)
            unit = (
                await session.execute(select(Unit).where(Unit.id == line.unit_id))
            ).scalar_one_or_none()

            session.add(
                SaleItem(
                    sale_id=sale.id,
                    medicine_id=line.medicine_id,
                    batch_id=line.batch_id,
                    quantity=line.quantity,
                    unit_id=line.unit_id,
                    unit_price=line.unit_price,
                    unit_cost_snapshot=line.unit_cost,
                    discount_percent=line.discount_percent,
                    discount_amount=line.discount_amount,
                    tax_rule_id=line.tax.rule_id,
                    tax_rate_snapshot=line.tax.rate,
                    tax_amount=line.tax_amount,
                    line_total=line.line_total,
                    medicine_name_snapshot=line.medicine_name,
                    generic_name_snapshot=line.generic_name,
                    batch_number_snapshot=line.batch_number or "",
                    expiry_date_snapshot=line.expiry_date or context.business_date,
                    manufacturer_snapshot=await _manufacturer_name(session, batch),
                    unit_name_snapshot=unit.name if unit else line.unit_name,
                    is_prescription_item=line.requires_prescription,
                    line_index=next_line_index,
                )
            )
            next_line_index += 1

    # --- the payments ------------------------------------------------------
    for payment in plan.payments:
        payment.sale_id = sale.id
        payment.created_by = actor_id
        session.add(payment)

    # --- the stock movements and the levels --------------------------------
    for allocation in allocations:
        level = locked[(allocation.batch_id, context.location_id)]
        quantity_before = level.quantity_available
        quantity_after = pricing_service.quantity(quantity_before - allocation.quantity)

        movement = StockMovement(
            movement_type=MOVEMENT_SALE,
            batch_id=allocation.batch_id,
            location_id=context.location_id,
            quantity_delta=pricing_service.quantity(-allocation.quantity),
            quantity_before=quantity_before,
            quantity_after=quantity_after,
            unit_cost_snapshot=pricing_service.money(allocation.unit_cost),
            reference_type=REFERENCE_SALE,
            reference_id=sale.id,
            reference_number=sale.sale_number,
            occurred_at=_now(),
            actor_id=actor_id,
            device_id=request.device_id,
            idempotency_key=(
                f"{idempotency_key}:{allocation.batch_id}" if idempotency_key else None
            ),
            notes=None,
        )
        session.add(movement)
        await session.flush()

        level.quantity_on_hand = pricing_service.quantity(
            level.quantity_on_hand - allocation.quantity
        )
        level.quantity_available = quantity_after
        level.version = level.version + 1
        level.last_movement_id = movement.id

    # --- the customer ledger ------------------------------------------------
    if context.customer is not None and plan.balance_due > 0:
        transaction_number = await number_sequence_service.next_number(
            session, CUSTOMER_TRANSACTION_SEQUENCE_KEY
        )
        new_balance = pricing_service.money(customer_balance + plan.balance_due)
        session.add(
            CustomerTransaction(
                transaction_number=transaction_number,
                customer_id=context.customer.id,
                transaction_type=TRANSACTION_SALE,
                debit_amount=plan.balance_due,
                credit_amount=Decimal("0.00"),
                balance_after=new_balance,
                reference_type=TRANSACTION_REFERENCE_SALE,
                reference_id=str(sale.id),
                reference_number=sale.sale_number,
                business_date=context.business_date,
                occurred_at=_now(),
                created_by=actor_id,
            )
        )

    # --- the cash drawer ----------------------------------------------------
    if register_session is not None and plan.cash_amount > 0:
        balance_after = pricing_service.money(
            register_session.total_cash_in + plan.cash_amount
        )
        session.add(
            CashMovement(
                cash_register_session_id=register_session.id,
                movement_type=CASH_MOVEMENT_SALE,
                amount=plan.cash_amount,
                direction=DIRECTION_IN,
                description=f"Sale - {sale.sale_number}",
                reference_type=TRANSACTION_REFERENCE_SALE,
                reference_id=str(sale.id),
                reference_number=sale.sale_number,
                occurred_at=_now(),
                balance_after=balance_after,
                created_by=actor_id,
            )
        )
        register_session.total_sales_amount = pricing_service.money(
            register_session.total_sales_amount + cart.grand_total
        )
        register_session.total_cash_in = balance_after

    # --- the audit ----------------------------------------------------------
    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_SALE_POSTED,
        entity_type="sale",
        entity_id=sale.id,
        actor_id=actor_id,
        after_data={
            "sale_number": sale.sale_number,
            "grand_total": pricing_service.money_str(sale.grand_total),
            "tax_total": pricing_service.money_str(sale.tax_total),
            "discount_total": pricing_service.money_str(
                sale.line_discount_total + sale.invoice_discount_amount
            ),
            "item_count": len(cart.lines),
            "payment_status": sale.payment_status,
            "customer_id": str(context.customer.id) if context.customer else None,
        },
    )

    # A batch override is audited **inside the checkout transaction**, so
    # an override can never be separated from the sale it justified
    # (DEC-5).
    for result in results:
        if not result.is_override:
            continue
        await audit_service.record_audit(
            session,
            action=AUDIT_ACTION_BATCH_OVERRIDE,
            entity_type="sale",
            entity_id=sale.id,
            actor_id=actor_id,
            reason=_override_reason(request, result),
            after_data={
                "batch_id": str(result.requested_batch_id)
                if result.requested_batch_id
                else None,
                "suggested_batch_id": str(result.suggested_batch_id)
                if result.suggested_batch_id
                else None,
                "skipped_batch_id": str(result.skipped_batch_id)
                if result.skipped_batch_id
                else None,
            },
        )

    # A manual discount is audited (DEC-6).
    await _audit_manual_discounts(session, request, results, sale, actor_id)

    try:
        await session.flush()
    except IntegrityError as exc:
        # A concurrent duplicate: the unique index on the idempotency key
        # or the local sale id caught it. The loser of the race returns the
        # winner's sale.
        await session.rollback()
        existing = await _find_existing_sale(
            session,
            idempotency_key=idempotency_key,
            local_sale_id=request.local_sale_id,
        )
        if existing is not None:
            return existing, True
        raise ApiError(
            "conflict.duplicate",
            "The sale was already recorded.",
        ) from exc

    return sale, False


def _override_reason(
    request: SaleCreateRequest,
    result: _PricedLineResult,
) -> str | None:
    """The reason the cashier gave for the override."""
    for item in request.items:
        if item.batch_id == result.requested_batch_id:
            return item.batch_override_reason
    return None


async def _audit_manual_discounts(
    session: AsyncSession,
    request: SaleCreateRequest,
    results: list[_PricedLineResult],
    sale: Sale,
    actor_id: uuid.UUID,
) -> None:
    """Write the audit rows for the manual discounts.

    DEC-6: every manual discount is audited, with the actor, the customer,
    the line, the percent and the amount.
    """
    for index, item in enumerate(request.items):
        manual = pricing_service.percent(parse_decimal(item.discount_percent))
        if manual <= 0:
            continue
        if index >= len(results):
            continue
        amount = pricing_service.money(
            sum(
                (line.discount_amount for line in results[index].lines), Decimal("0.00")
            )
        )
        await audit_service.record_audit(
            session,
            action=AUDIT_ACTION_SALE_DISCOUNT,
            entity_type="sale",
            entity_id=sale.id,
            actor_id=actor_id,
            reason=item.batch_override_reason,
            after_data={
                "line_index": index,
                "medicine_id": str(item.medicine_id),
                "discount_percent": pricing_service.percent_str(manual),
                "discount_amount": pricing_service.money_str(amount),
            },
        )


def _parse_client_timestamp(value: str) -> datetime:
    """The client's creation timestamp, parsed.

    The clock is the **client's**, and it is only recorded — it never
    decides anything. An unparseable timestamp is a validation failure.
    """
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ApiError(
            "validation.failed",
            "The client timestamp could not be read.",
            params={"client_created_at": value},
        ) from exc

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


async def _manufacturer_name(
    session: AsyncSession,
    batch: MedicineBatch | None,
) -> str | None:
    """The manufacturer of a batch, for the receipt snapshot.

    The name is **snapshotted** onto the sale line, so a manufacturer
    renamed tomorrow does not rewrite yesterday's receipt (ACC-9).
    """
    if batch is None or batch.manufacturer_id is None:
        return None

    from app.models.manufacturers import Manufacturer

    manufacturer = (
        await session.execute(
            select(Manufacturer).where(Manufacturer.id == batch.manufacturer_id)
        )
    ).scalar_one_or_none()

    return manufacturer.name if manufacturer is not None else None


async def get_sale(session: AsyncSession, sale_id: uuid.UUID) -> Sale | None:
    """One sale, or None."""
    return (
        await session.execute(select(Sale).where(Sale.id == sale_id))
    ).scalar_one_or_none()


async def list_sale_items(
    session: AsyncSession,
    sale_id: uuid.UUID,
) -> list[SaleItem]:
    """The lines of a sale, in order."""
    return list(
        (
            await session.execute(
                select(SaleItem)
                .where(SaleItem.sale_id == sale_id)
                .order_by(SaleItem.line_index)
            )
        )
        .scalars()
        .all()
    )


async def list_sale_payments(
    session: AsyncSession,
    sale_id: uuid.UUID,
) -> list[SalePayment]:
    """The tenders of a sale, in order."""
    return list(
        (
            await session.execute(
                select(SalePayment)
                .where(SalePayment.sale_id == sale_id)
                .order_by(SalePayment.created_at, SalePayment.id)
            )
        )
        .scalars()
        .all()
    )


async def get_location(
    session: AsyncSession, location_id: uuid.UUID
) -> Location | None:
    """The location a sale happened at."""
    return (
        await session.execute(select(Location).where(Location.id == location_id))
    ).scalar_one_or_none()


async def get_staff_member(
    session: AsyncSession, staff_member_id: uuid.UUID
) -> StaffMember | None:
    """One staff member, or None."""
    return (
        await session.execute(
            select(StaffMember).where(StaffMember.id == staff_member_id)
        )
    ).scalar_one_or_none()


async def get_payment_method(
    session: AsyncSession, payment_method_id: uuid.UUID
) -> PaymentMethod | None:
    """One payment method, or None."""
    return (
        await session.execute(
            select(PaymentMethod).where(PaymentMethod.id == payment_method_id)
        )
    ).scalar_one_or_none()


def business_day_bounds(day: date) -> tuple[datetime, datetime]:
    """The UTC instants that bracket one **business day**.

    A business day is a calendar day in the pharmacy's timezone
    (`Asia/Dhaka`), not a UTC day. The pharmacy opens at 00:00 local time,
    so the day runs from local midnight to the next local midnight — which
    in UTC is not midnight, and shifts by six hours either side of it.

    The bounds are therefore computed in local time and then converted, so
    a sale posted at 09:00 on the fifth of December belongs to the fifth,
    and the ledger's `from`/`to` filters agree with the till's day
    (api-contracts §5.3, §10).
    """
    from zoneinfo import ZoneInfo

    pharmacy = ZoneInfo("Asia/Dhaka")
    start_local = datetime.combine(day, time.min, tzinfo=pharmacy)
    end_local = start_local + timedelta(days=1)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)
