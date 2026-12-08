"""The quotation service — a priced offer that is not a sale.

**A quotation reserves no stock and posts nothing to the ledger**
(DEC-14). Everything here follows from that one decision:

- no `stock_movements` row is written, and no `stock_levels` row is
  touched, when a quotation is created, sent, accepted or rejected;
- the line's `available_quantity` is a **display snapshot** taken at
  quote time — it is not a reservation and not a live figure;
- converting a quotation creates a **new sale**, and that sale is
  written by `sale_service.post_sale()` — the same code that writes
  every other sale. The quotation is never mutated into a sale.

**The server is the sole authority on price, discount, tax and totals**
(ACC-16). The pricing is done by the **existing** `pricing_service`, and
a client-sent price or total is *ignored and recomputed*, never
compared. A client-sent total is not even a field on the request — the
schema refuses it, because a field that is accepted and ignored is a
field that invites a client to trust it.

**The money is frozen when the quote leaves `draft`.** The guard is in
the database, not here: migration `0015` refuses a change to the money
columns of a quotation that has left `draft`, and refuses any status
transition that is not one of the documented ones. So this service does
not have to police its own writes — but it does have to **order** them
correctly, because the guard fires on the state the row is *leaving*:

1. write the header as a `draft`;
2. write the lines;
3. learn the totals from the priced lines and fill them in — still a
   draft, so the guard permits it;
4. **only then** flip the status.

**A quotation may not be edited once it has been sent.** A customer has
been told a price; changing it afterwards would rewrite what the
customer was told. The edit path refuses a non-draft quotation with
`quotation.not_editable`.

**Expiry is enforced by the date, not only by the status flag.** The
nightly job marks the record `expired` so that it *is visible* as
expired, but the conversion path checks the **date** as well, so an
expired quotation cannot be converted even before the job has run. This
is the same rule the prescriptions use (DEC-14's sibling, and
`prescription_service.expire_prescriptions`).
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.customers import Customer
from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.quotations import (
    CONVERTIBLE_STATUSES,
    EDITABLE_STATUSES,
    STATUS_ACCEPTED,
    STATUS_CONVERTED,
    STATUS_DRAFT,
    STATUS_EXPIRED,
    STATUS_REJECTED,
    STATUS_SENT,
    Quotation,
    QuotationItem,
)
from app.models.sales import Sale
from app.models.stock_levels import StockLevel
from app.models.units import Unit
from app.schemas.quotations import (
    QuotationCreateRequest,
    QuotationItemInput,
    QuotationUpdateRequest,
)
from app.schemas.sales import SaleCreateRequest, SaleItemInput, SalePaymentInput
from app.services import (
    audit_service,
    batch_selection_service,
    number_sequence_service,
    pricing_service,
    sale_service,
)

#: The number sequence for the quotation number (data-dictionary §3.5).
QUOTATION_SEQUENCE_KEY = "quotation"

#: The audit action written when a quotation is raised.
AUDIT_ACTION_QUOTATION_CREATED = "quotation.created"

#: The audit action written when a quotation is sent.
AUDIT_ACTION_QUOTATION_SENT = "quotation.sent"

#: The audit action written when a quotation is accepted.
AUDIT_ACTION_QUOTATION_ACCEPTED = "quotation.accepted"

#: The audit action written when a quotation is rejected.
AUDIT_ACTION_QUOTATION_REJECTED = "quotation.rejected"

#: The audit action written when a quotation becomes a sale.
AUDIT_ACTION_QUOTATION_CONVERTED = "quotation.converted"

#: The audit action written when a quotation lapses.
AUDIT_ACTION_QUOTATION_EXPIRED = "quotation.expired"

#: The entity type the audit rows carry.
ENTITY_TYPE = "quotation"


def _now() -> datetime:
    """The current UTC time."""
    return datetime.now(UTC)


def business_date() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka).

    A business date is a Dhaka calendar day, not a UTC one, so a
    quotation written at half past midnight in Dhaka is not filed under
    yesterday.
    """
    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


async def _reload(session: AsyncSession, quotation: Quotation) -> Quotation:
    """Read the quotation back so every column is in memory.

    `created_at` and `updated_at` are **server** columns — the
    database assigns them — and `updated_at` is re-assigned on every
    update by `onupdate`. SQLAlchemy cannot know their new values
    without asking the database, so it leaves them *expired* on the
    Python object. Reading one of them afterwards would fire a lazy
    load outside the async greenlet and raise `MissingGreenlet`.

    Refreshing here means the caller receives a quotation whose every
    attribute is already loaded, and the router may render it straight
    after the commit.
    """
    await session.refresh(quotation)
    return quotation


@dataclass(frozen=True)
class PricedQuotationLine:
    """One line of a quotation, priced server-side.

    Every figure is **server-computed**. The client's numbers are not in
    this structure, because they are never read.
    """

    medicine_id: uuid.UUID
    batch_id: uuid.UUID | None
    quantity: Decimal
    unit_id: uuid.UUID
    unit_price: Decimal
    discount_percent: Decimal
    discount_amount: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    line_total: Decimal
    medicine_name: str
    available_quantity: Decimal
    sort_order: int
    notes: str | None = None


@dataclass(frozen=True)
class PricedQuotation:
    """A whole quotation, priced.

    The totals follow the fixed order the whole codebase uses: the
    subtotal is the sum of the line totals before tax, and the tax is
    resolved from `tax_rules`. A quotation has **no invoice-level
    discount and no rounding** — the quotation is an offer of an exact
    price, and rounding an offer would make it a different offer.
    """

    lines: list[PricedQuotationLine]
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    grand_total: Decimal
    currency_code: str = "BDT"


@dataclass(frozen=True)
class ConversionResult:
    """The answer to a conversion.

    `already_posted` says whether this call **wrote** the sale or found
    the one an earlier call wrote. The router needs it to answer `201`
    for a fresh conversion and `200` for a repeat of the same
    `Idempotency-Key` — the repeat returns the original sale rather
    than posting a second one.
    """

    quotation: Quotation
    sale: Sale
    already_posted: bool


# --- the pricing ------------------------------------------------------------


async def _price_line(
    session: AsyncSession,
    *,
    item: QuotationItemInput,
    line_index: int,
    business_day: date,
    location_id: uuid.UUID,
) -> PricedQuotationLine:
    """Price one quotation line, server-side.

    The price comes from the **batch's** selling price, falling back to
    the medicine's default selling price (spec §5.5), and the tax from
    the resolved rule (DEC-7). A client-sent price is never read.

    **A quotation does not require the stock to be there.** A quote is
    an offer, and an offer for something the shelf does not hold *yet*
    is a legitimate thing to write down. So the stock is **read** — to
    snapshot what is available — but it is never **reserved** and never
    checked against the requested quantity.

    The batch is the one the client named, when it named one. A
    quotation does not run the FEFO selection, because a quote that
    silently picked a batch would be promising a batch the customer
    never agreed to.
    """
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

    quantity = pricing_service.quantity(sale_service.parse_decimal(item.quantity))
    if quantity <= 0:
        raise ApiError(
            "validation.failed",
            "A quotation line needs a quantity of more than zero.",
            params={"line_index": line_index, "field": "quantity"},
        )

    discount_percent = pricing_service.percent(
        sale_service.parse_decimal(item.discount_percent)
    )
    if discount_percent < 0 or discount_percent > 100:
        raise ApiError(
            "validation.failed",
            "The discount must be a percentage between 0 and 100.",
            params={"line_index": line_index, "field": "discount_percent"},
        )

    batch: MedicineBatch | None = None
    available_quantity = Decimal("0.000")

    if item.batch_id is not None:
        batch = await batch_selection_service.get_batch(session, item.batch_id)
        if batch is None:
            raise ApiError(
                "batch.not_found",
                "The batch was not found.",
                params={"batch_id": str(item.batch_id)},
            )
        if batch.medicine_id != medicine.id:
            raise ApiError(
                "batch.not_found",
                "That batch is not of this medicine.",
                params={"batch_id": str(item.batch_id)},
            )
        available_quantity = await _available_for(session, batch.id, location_id)
    else:
        # No batch was named, so the quote is for the medicine. The
        # availability is the medicine's total across its batches, which
        # is the figure the catalogue already computes.
        available_quantity = await _available_for_medicine(
            session, medicine.id, location_id
        )

    unit_price = pricing_service.resolve_unit_price(batch, medicine)

    gross_amount = pricing_service.money(unit_price * quantity)
    discount_amount = pricing_service.apply_line_discount(
        gross_amount=gross_amount,
        discount_percent=discount_percent,
    )

    tax = await pricing_service.resolve_tax(session, medicine, business_day)
    tax_amount, _tax_base = pricing_service.line_tax_amount(
        gross_amount=gross_amount,
        discount_amount=discount_amount,
        tax=tax,
    )

    line_total = pricing_service.money(gross_amount - discount_amount + tax_amount)

    return PricedQuotationLine(
        medicine_id=medicine.id,
        batch_id=batch.id if batch is not None else None,
        quantity=quantity,
        unit_id=unit.id,
        unit_price=unit_price,
        discount_percent=discount_percent,
        discount_amount=discount_amount,
        tax_rate=tax.rate,
        tax_amount=tax_amount,
        line_total=line_total,
        medicine_name=medicine.name,
        available_quantity=available_quantity,
        sort_order=line_index,
        notes=item.notes,
    )


async def _available_for(
    session: AsyncSession,
    batch_id: uuid.UUID,
    location_id: uuid.UUID,
) -> Decimal:
    """What is available of one batch at one location.

    **This is a snapshot, not a reservation.** It is read to show the
    customer what the shelf held when the quote was written, and it is
    not held for the customer afterwards.
    """
    level = (
        await session.execute(
            select(StockLevel).where(
                StockLevel.batch_id == batch_id,
                StockLevel.location_id == location_id,
            )
        )
    ).scalar_one_or_none()
    if level is None:
        return Decimal("0.000")
    return pricing_service.quantity(level.quantity_available)


async def _available_for_medicine(
    session: AsyncSession,
    medicine_id: uuid.UUID,
    location_id: uuid.UUID,
) -> Decimal:
    """What is available of one medicine at one location, across batches.

    **The same sum the low-stock filter uses** — the medicine's total
    `quantity_available` across every batch of that medicine at that
    location — so the two cannot drift. The `medicine_stock_totals()`
    subquery sums over every location, so it is joined to `stock_levels`
    here to narrow it to one.
    """
    from app.models.medicine_batches import MedicineBatch as _MedicineBatch

    value = (
        await session.execute(
            select(func.coalesce(func.sum(StockLevel.quantity_available), 0))
            .select_from(StockLevel)
            .join(_MedicineBatch, _MedicineBatch.id == StockLevel.batch_id)
            .where(
                _MedicineBatch.medicine_id == medicine_id,
                StockLevel.location_id == location_id,
            )
        )
    ).scalar_one()

    return pricing_service.quantity(Decimal(str(value)))


async def _price_quotation(
    session: AsyncSession,
    *,
    items: list[QuotationItemInput],
    business_day: date,
    location_id: uuid.UUID,
) -> PricedQuotation:
    """Price a whole quotation, server-side."""
    lines: list[PricedQuotationLine] = []

    for index, item in enumerate(items):
        lines.append(
            await _price_line(
                session,
                item=item,
                line_index=index,
                business_day=business_day,
                location_id=location_id,
            )
        )

    if not lines:
        raise ApiError(
            "validation.failed",
            "A quotation needs at least one line.",
            params={"field": "items"},
        )

    # The subtotal is the sum of the line totals **before** tax, which is
    # the same definition the sale uses (spec §5.5).
    subtotal = pricing_service.money(
        sum((line.line_total for line in lines), Decimal("0"))
    )
    discount_total = pricing_service.money(
        sum((line.discount_amount for line in lines), Decimal("0"))
    )
    tax_total = pricing_service.money(
        sum((line.tax_amount for line in lines), Decimal("0"))
    )

    # A quotation has **no invoice-level discount and no rounding**. It
    # is an offer of an exact price, and rounding it would make it a
    # different offer.
    gross = pricing_service.money(
        sum(
            (pricing_service.money(line.quantity * line.unit_price) for line in lines),
            Decimal("0"),
        )
    )
    grand_total = pricing_service.money(gross - discount_total + tax_total)

    settings = await pricing_service.load_business_settings(session)

    return PricedQuotation(
        lines=lines,
        subtotal=subtotal,
        discount_total=discount_total,
        tax_total=tax_total,
        grand_total=grand_total,
        currency_code=pricing_service.currency_code(settings),
    )


# --- the context -------------------------------------------------------------


async def _resolve_location(session: AsyncSession) -> uuid.UUID:
    """The location a quotation is raised at.

    DEC-11: the location comes from the session, not from a client
    field, so a client cannot quote against an arbitrary location.
    """
    location_id = await batch_selection_service.default_location_id(session)
    if location_id is None:
        raise ApiError(
            "internal.error",
            "No active stock location is configured.",
        )
    return location_id


async def _resolve_customer(
    session: AsyncSession,
    customer_id: uuid.UUID | None,
) -> Customer | None:
    """The customer the quotation is for, if there is one."""
    if customer_id is None:
        return None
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
    return customer


# --- the writes --------------------------------------------------------------


async def create_quotation(
    session: AsyncSession,
    request: QuotationCreateRequest,
    *,
    actor_id: uuid.UUID,
) -> Quotation:
    """Raise a quotation, in `draft`.

    The order matters, because the database guard fires on the state the
    row is *leaving*: the header is written as a draft, the lines are
    written, the totals are filled in — all still a draft — and the
    status is flipped last.

    **No stock is touched.** Nothing here writes a movement or changes a
    level, because a quotation reserves no stock (DEC-14).
    """
    location_id = await _resolve_location(session)
    customer = await _resolve_customer(session, request.customer_id)

    priced = await _price_quotation(
        session,
        items=request.items,
        business_day=business_date(),
        location_id=location_id,
    )

    quotation_number = await number_sequence_service.next_number(
        session, QUOTATION_SEQUENCE_KEY
    )

    quotation = Quotation(
        quotation_number=quotation_number,
        customer_id=customer.id if customer is not None else None,
        location_id=location_id,
        status=STATUS_DRAFT,
        quotation_date=business_date(),
        valid_until=request.valid_until,
        currency_code=priced.currency_code,
        subtotal=Decimal("0.00"),
        discount_total=Decimal("0.00"),
        tax_total=Decimal("0.00"),
        grand_total=Decimal("0.00"),
        notes=request.notes,
        terms=request.terms,
        created_by=actor_id,
    )
    session.add(quotation)
    await session.flush()

    _write_lines(session, quotation, priced)

    # The totals are filled in while the quotation is still a draft, so
    # the guard permits it.
    quotation.subtotal = priced.subtotal
    quotation.discount_total = priced.discount_total
    quotation.tax_total = priced.tax_total
    quotation.grand_total = priced.grand_total

    await session.flush()

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_QUOTATION_CREATED,
        entity_type=ENTITY_TYPE,
        entity_id=quotation.id,
        actor_id=actor_id,
        after_data={
            "quotation_number": quotation.quotation_number,
            "grand_total": pricing_service.money_str(quotation.grand_total),
            "tax_total": pricing_service.money_str(quotation.tax_total),
            "discount_total": pricing_service.money_str(quotation.discount_total),
            "item_count": len(priced.lines),
            "status": quotation.status,
            "customer_id": str(customer.id) if customer is not None else None,
        },
    )

    return await _reload(session, quotation)


def _write_lines(
    session: AsyncSession,
    quotation: Quotation,
    priced: PricedQuotation,
) -> None:
    """Write the quotation's lines.

    The **snapshots** go on the line: the medicine name as quoted, the
    price, the discount and the tax rate. A price change tomorrow must
    not rewrite what the customer was told.
    """
    for line in priced.lines:
        session.add(
            QuotationItem(
                quotation_id=quotation.id,
                medicine_id=line.medicine_id,
                batch_id=line.batch_id,
                quantity=line.quantity,
                unit_id=line.unit_id,
                unit_price=line.unit_price,
                discount_percent=line.discount_percent,
                discount_amount=line.discount_amount,
                tax_rate=line.tax_rate,
                tax_amount=line.tax_amount,
                line_total=line.line_total,
                medicine_name_snapshot=line.medicine_name,
                available_quantity=line.available_quantity,
                notes=line.notes,
                sort_order=line.sort_order,
            )
        )


async def update_quotation(
    session: AsyncSession,
    quotation_id: uuid.UUID,
    request: QuotationUpdateRequest,
    *,
    actor_id: uuid.UUID,
) -> Quotation:
    """Change a quotation that is still a draft.

    A quotation that has been sent has told the customer a price, so it
    is not editable. The refusal is `quotation.not_editable`.

    **The totals are recomputed**, not accepted — the request carries no
    total at all, and the lines are priced again by the same path that
    priced them the first time.
    """
    quotation = await get_quotation(session, quotation_id)
    if quotation is None:
        raise ApiError(
            "quotation.not_found",
            "The quotation was not found.",
            params={"quotation_id": str(quotation_id)},
        )

    if quotation.status not in EDITABLE_STATUSES:
        raise ApiError(
            "quotation.not_editable",
            "Only a draft quotation can be changed.",
            params={"status": quotation.status},
        )

    if request.valid_until is not None and request.valid_until < business_date():
        raise ApiError(
            "validation.failed",
            "The validity date cannot be in the past.",
            params={"field": "valid_until"},
        )

    location_id = quotation.location_id

    if request.items is not None:
        priced = await _price_quotation(
            session,
            items=request.items,
            business_day=business_date(),
            location_id=location_id,
        )
        # The lines are replaced wholesale. The guard permits it, because
        # the quotation is still a draft.
        await _replace_lines(session, quotation, priced)
        quotation.subtotal = priced.subtotal
        quotation.discount_total = priced.discount_total
        quotation.tax_total = priced.tax_total
        quotation.grand_total = priced.grand_total

    if request.notes is not None:
        quotation.notes = request.notes
    if request.terms is not None:
        quotation.terms = request.terms
    if request.valid_until is not None:
        quotation.valid_until = request.valid_until

    await session.flush()

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_QUOTATION_CREATED,
        entity_type=ENTITY_TYPE,
        entity_id=quotation.id,
        actor_id=actor_id,
        after_data={
            "quotation_number": quotation.quotation_number,
            "grand_total": pricing_service.money_str(quotation.grand_total),
            "status": quotation.status,
        },
    )

    return await _reload(session, quotation)


async def _replace_lines(
    session: AsyncSession,
    quotation: Quotation,
    priced: PricedQuotation,
) -> None:
    """Replace the quotation's lines.

    Only a draft's lines may be replaced — the database guard refuses a
    `DELETE` of a line whose quotation has left `draft`.
    """
    existing = (
        (
            await session.execute(
                select(QuotationItem).where(QuotationItem.quotation_id == quotation.id)
            )
        )
        .scalars()
        .all()
    )
    for item in existing:
        await session.delete(item)
    await session.flush()

    _write_lines(session, quotation, priced)
    await session.flush()


async def send_quotation(
    session: AsyncSession,
    quotation_id: uuid.UUID,
    *,
    actor_id: uuid.UUID,
) -> Quotation:
    """Send a quotation to the customer.

    The quote leaves `draft`, and from that moment its money is frozen
    (migration `0015`). The lines are checked first: a quotation with no
    lines cannot be sent, because there is nothing to send.
    """
    quotation = await _require_quotation(session, quotation_id)

    if quotation.status != STATUS_DRAFT:
        raise ApiError(
            "quotation.not_sendable",
            "Only a draft quotation can be sent.",
            params={"status": quotation.status},
        )

    items = await list_items(session, quotation.id)
    if not items:
        raise ApiError(
            "validation.failed",
            "A quotation with no lines cannot be sent.",
            params={"field": "items"},
        )

    quotation.status = STATUS_SENT
    quotation.sent_at = _now()
    await session.flush()

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_QUOTATION_SENT,
        entity_type=ENTITY_TYPE,
        entity_id=quotation.id,
        actor_id=actor_id,
        after_data={
            "quotation_number": quotation.quotation_number,
            "status": STATUS_SENT,
            "grand_total": pricing_service.money_str(quotation.grand_total),
        },
    )

    return await _reload(session, quotation)


async def accept_quotation(
    session: AsyncSession,
    quotation_id: uuid.UUID,
    *,
    actor_id: uuid.UUID,
) -> Quotation:
    """Record that the customer accepted the quotation.

    Only a **sent** quotation can be accepted. A draft has not been
    offered yet, so accepting it would record a conversation that never
    happened.
    """
    quotation = await _require_quotation(session, quotation_id)

    if quotation.status != STATUS_SENT:
        raise ApiError(
            "quotation.not_acceptable",
            "Only a sent quotation can be accepted.",
            params={"status": quotation.status},
        )

    quotation.status = STATUS_ACCEPTED
    quotation.responded_at = _now()
    await session.flush()

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_QUOTATION_ACCEPTED,
        entity_type=ENTITY_TYPE,
        entity_id=quotation.id,
        actor_id=actor_id,
        after_data={
            "quotation_number": quotation.quotation_number,
            "status": STATUS_ACCEPTED,
            "grand_total": pricing_service.money_str(quotation.grand_total),
        },
    )

    return await _reload(session, quotation)


async def reject_quotation(
    session: AsyncSession,
    quotation_id: uuid.UUID,
    *,
    actor_id: uuid.UUID,
    reason: str | None = None,
) -> Quotation:
    """Record that the customer declined the quotation.

    A draft or a sent quotation can be rejected. An accepted one
    cannot — the customer said yes, and the correction is a **new**
    quotation, not a rewrite of this one.
    """
    quotation = await _require_quotation(session, quotation_id)

    if quotation.status not in (STATUS_DRAFT, STATUS_SENT):
        raise ApiError(
            "quotation.not_rejectable",
            "This quotation can no longer be rejected.",
            params={"status": quotation.status},
        )

    quotation.status = STATUS_REJECTED
    quotation.responded_at = _now()
    if reason:
        # The reason goes in its own column, not in `notes`. `notes` is
        # one of the things the customer was told and is frozen the
        # moment the quotation leaves `draft`; the reason is what the
        # customer said afterwards.
        quotation.rejection_reason = reason
    await session.flush()

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_QUOTATION_REJECTED,
        entity_type=ENTITY_TYPE,
        entity_id=quotation.id,
        actor_id=actor_id,
        reason=reason,
        after_data={
            "quotation_number": quotation.quotation_number,
            "status": STATUS_REJECTED,
        },
    )

    return await _reload(session, quotation)


async def convert_quotation_to_sale(
    session: AsyncSession,
    quotation_id: uuid.UUID,
    *,
    actor_id: uuid.UUID,
    idempotency_key: str | None = None,
    may_override: bool = False,
    may_be_unpaid: bool = True,
    tender_amount: Decimal | None = None,
    payment_method_id: uuid.UUID | None = None,
    cash_register_session_id: uuid.UUID | None = None,
) -> ConversionResult:
    """Convert an accepted quotation into a sale.

    **The conversion is one transaction**, and the sale is written by
    `sale_service.post_sale()` — the same code that writes every other
    sale. So the sale, its lines, its tenders, its stock movements and
    its stock levels are written exactly as an ordinary till sale is.

    **A quotation is a promise; the sale is the fact.** The sale is a
    **new** document. The quotation is not mutated into one — it is
    marked `converted` and `converted_sale_id` names the sale.

    **The prices are re-resolved at the server** (DEC-14). The
    quotation's figures are what the customer was told; the sale's
    figures are what the customer is charged. If a price changed
    between the quote and the sale, the sale carries the current price.
    That is deliberate: a quotation does not hold a price (DEC-14's
    "Revisit when" is explicit about it).

    **A converted quotation is the only one that moves stock**, and it
    moves it through the sale path — a quotation never reserves stock,
    so the stock is only deducted at the moment of the sale.
    """
    quotation = await _require_quotation(session, quotation_id)

    # A quotation that is already `converted` is **not** a misuse — it is
    # a **retry**. The repeat of an `Idempotency-Key` must find the sale
    # the first call wrote and return it, so the status check lets an
    # already-converted quotation through to the idempotency lookup
    # below. Every other status is refused here.
    if quotation.status not in CONVERTIBLE_STATUSES and (
        quotation.status != STATUS_CONVERTED
    ):
        raise ApiError(
            "quotation.not_convertible",
            "Only an accepted quotation can be converted to a sale.",
            params={"status": quotation.status},
        )

    # **Expiry is enforced by the date**, not only by the status flag, so
    # a lapsed quotation cannot be converted even before the nightly job
    # has marked it.
    if (
        quotation.status != STATUS_CONVERTED
        and quotation.valid_until is not None
        and quotation.valid_until < business_date()
    ):
        raise ApiError(
            "quotation.expired",
            "This quotation has expired.",
            params={"valid_until": quotation.valid_until.isoformat()},
        )

    items = await list_items(session, quotation.id)
    if not items:
        raise ApiError(
            "validation.failed",
            "A quotation with no lines cannot be converted.",
            params={"field": "items"},
        )

    sale_request = await _build_sale_request(
        session,
        quotation=quotation,
        items=items,
        payment_method_id=payment_method_id,
        tender_amount=tender_amount,
        cash_register_session_id=cash_register_session_id,
    )

    sale, already_posted = await sale_service.post_sale(
        session,
        sale_request,
        actor_id=actor_id,
        may_override=may_override,
        idempotency_key=idempotency_key,
        may_be_unpaid=may_be_unpaid,
    )

    if already_posted:
        # The retry found the original sale. The quotation is already
        # marked converted, so there is nothing further to write.
        return ConversionResult(
            quotation=await _reload(session, quotation),
            sale=sale,
            already_posted=True,
        )

    quotation.status = STATUS_CONVERTED
    quotation.converted_sale_id = sale.id
    quotation.converted_at = _now()
    await session.flush()

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_QUOTATION_CONVERTED,
        entity_type=ENTITY_TYPE,
        entity_id=quotation.id,
        actor_id=actor_id,
        after_data={
            "quotation_number": quotation.quotation_number,
            "sale_id": str(sale.id),
            "sale_number": sale.sale_number,
            "status": STATUS_CONVERTED,
        },
    )

    return ConversionResult(
        quotation=await _reload(session, quotation),
        sale=sale,
        already_posted=False,
    )


async def _build_sale_request(
    session: AsyncSession,
    *,
    quotation: Quotation,
    items: list[QuotationItem],
    payment_method_id: uuid.UUID | None,
    tender_amount: Decimal | None,
    cash_register_session_id: uuid.UUID | None = None,
) -> SaleCreateRequest:
    """Build the sale request the quotation becomes.

    The **lines are copied, not the money**. The sale request carries
    the medicine, the batch, the quantity, the unit and the discount
    *intent* — and the sale path prices them again, so the sale's
    figures are the current ones (DEC-14).

    **A converted quotation is usually unpaid.** The customer agreed to
    a price; whether they have paid is the till's business, and the
    conversion endpoint accepts a tender when one is offered. So the
    request is built with no payment unless a tender was named.
    """
    sale_items = [
        SaleItemInput(
            medicine_id=item.medicine_id,
            batch_id=item.batch_id,
            quantity=pricing_service.quantity_str(item.quantity),
            unit_id=item.unit_id,
            discount_percent=pricing_service.percent_str(item.discount_percent),
        )
        for item in items
    ]

    payments: list[SalePaymentInput] = []
    if payment_method_id is not None:
        payments.append(
            SalePaymentInput(
                payment_method_id=payment_method_id,
                amount=pricing_service.money_str(quotation.grand_total),
            )
        )

    return SaleCreateRequest(
        customer_id=quotation.customer_id,
        location_id=quotation.location_id,
        source="online",
        customer_note=quotation.notes,
        items=sale_items,
        payments=payments,
        tender_amount=(
            pricing_service.money_str(tender_amount)
            if tender_amount is not None
            else None
        ),
        cash_register_session_id=cash_register_session_id,
    )


# --- the reads ---------------------------------------------------------------


async def get_quotation(
    session: AsyncSession,
    quotation_id: uuid.UUID,
) -> Quotation | None:
    """One quotation, or None."""
    return (
        await session.execute(select(Quotation).where(Quotation.id == quotation_id))
    ).scalar_one_or_none()


async def _require_quotation(
    session: AsyncSession,
    quotation_id: uuid.UUID,
) -> Quotation:
    """One quotation, or a refusal."""
    quotation = await get_quotation(session, quotation_id)
    if quotation is None:
        raise ApiError(
            "quotation.not_found",
            "The quotation was not found.",
            params={"quotation_id": str(quotation_id)},
        )
    return quotation


async def list_items(
    session: AsyncSession,
    quotation_id: uuid.UUID,
) -> list[QuotationItem]:
    """The quotation's lines, in display order."""
    return list(
        (
            await session.execute(
                select(QuotationItem)
                .where(QuotationItem.quotation_id == quotation_id)
                .order_by(QuotationItem.sort_order, QuotationItem.created_at)
            )
        )
        .scalars()
        .all()
    )


async def list_quotations(
    session: AsyncSession,
    *,
    status: str | None = None,
    customer_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[Quotation], int]:
    """The quotations, newest first, and the total count.

    The filter set is the one the quotations page needs: the status, the
    customer, the location, the business date and the quotation number.
    """
    statement = select(Quotation)

    if status:
        statement = statement.where(Quotation.status == status)
    if customer_id:
        statement = statement.where(Quotation.customer_id == customer_id)
    if location_id:
        statement = statement.where(Quotation.location_id == location_id)
    if date_from is not None:
        statement = statement.where(Quotation.quotation_date >= date_from)
    if date_to is not None:
        statement = statement.where(Quotation.quotation_date <= date_to)
    if search:
        statement = statement.where(
            Quotation.quotation_number.ilike(f"%{search.strip()}%")
        )

    total = (
        await session.execute(select(func.count()).select_from(statement.subquery()))
    ).scalar_one()

    rows = list(
        (
            await session.execute(
                statement.order_by(Quotation.quotation_date.desc(), Quotation.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )

    return rows, int(total)


# --- the expiry job ----------------------------------------------------------


async def expire_quotations(
    session: AsyncSession,
    *,
    today: date | None = None,
) -> list[uuid.UUID]:
    """Mark the quotations that have passed their validity.

    The job **marks** the record `expired` so that it *is visible* as
    expired, and it **never deletes** it — a quotation is a priced
    offer the shop made, and deleting it would erase the evidence that
    it was made.

    Each expired record gets a **System-attributed** audit row:
    `actor_id` is null and `actor_role` is `'system'`, because no member
    of staff did this. This is the same shape
    `prescription_service.expire_prescriptions` uses.

    **Only a `sent` quotation expires.** A draft is still being
    written, and a rejected or converted one has already been answered;
    marking those `expired` would overwrite what happened.
    """
    reference = today or business_date()

    candidates = (
        (
            await session.execute(
                select(Quotation).where(
                    Quotation.status == STATUS_SENT,
                    Quotation.valid_until.is_not(None),
                    Quotation.valid_until < reference,
                )
            )
        )
        .scalars()
        .all()
    )

    expired: list[uuid.UUID] = []
    for quotation in candidates:
        quotation.status = STATUS_EXPIRED
        await session.flush()
        await session.refresh(quotation)

        await audit_service.record_audit(
            session,
            action=AUDIT_ACTION_QUOTATION_EXPIRED,
            entity_type=ENTITY_TYPE,
            entity_id=quotation.id,
            actor_id=None,
            actor_role="system",
            before_data={"status": STATUS_SENT},
            after_data={
                "status": STATUS_EXPIRED,
                "valid_until": (
                    quotation.valid_until.isoformat()
                    if quotation.valid_until is not None
                    else None
                ),
            },
            reason="The validity window has passed.",
        )
        expired.append(quotation.id)

    return expired


__all__ = [
    "AUDIT_ACTION_QUOTATION_ACCEPTED",
    "AUDIT_ACTION_QUOTATION_CONVERTED",
    "AUDIT_ACTION_QUOTATION_CREATED",
    "AUDIT_ACTION_QUOTATION_EXPIRED",
    "AUDIT_ACTION_QUOTATION_REJECTED",
    "AUDIT_ACTION_QUOTATION_SENT",
    "ENTITY_TYPE",
    "QUOTATION_SEQUENCE_KEY",
    "PricedQuotation",
    "PricedQuotationLine",
    "accept_quotation",
    "business_date",
    "convert_quotation_to_sale",
    "create_quotation",
    "expire_quotations",
    "get_quotation",
    "list_items",
    "list_quotations",
    "reject_quotation",
    "send_quotation",
    "update_quotation",
]
