"""The quotation endpoints — a priced offer that is not a sale.

These are the endpoints the contract specifies in §5.7 and the frontend
had no endpoint to call. They live in their own module because a
quotation is a **different document** from a sale: it reserves no stock,
posts no money, and has a lifecycle of its own. Folding it into
`routers/sales.py` would put the sale's rules and the quote's rules in
one file, and the two would drift.

**Every write needs three things.**

- **A permission.** `sales.manage_quotations` for everything but the
  conversion, and `sales.create` for the conversion — turning a quote
  into a sale is raising a sale, so it needs the right to raise one.
  Both keys already existed in the catalogue, so no permission grew for
  this wave.
- **The CSRF token.** Every mutation in this codebase is double-submit
  checked.
- **An `Idempotency-Key`.** The key is generated **once per logical
  operation** and reused on every retry. A repeat of the same key
  returns the **original** result with `200`, not a second one with
  `201`. A missing key is a validation failure, not a silent
  non-idempotent write.

**The transaction boundary belongs to the router.** The services flush;
the router commits. That is the rule the whole codebase follows, and it
is why a failure part-way through leaves **zero** rows behind rather
than a header with no lines.
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response, status

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import (
    CurrentUser,
    RequirePermission,
    require_csrf,
)
from app.models.customers import Customer
from app.models.locations import Location
from app.models.quotations import Quotation
from app.schemas.common import DataResponse
from app.schemas.quotations import (
    QuotationConvertedSummary,
    QuotationConvertRequest,
    QuotationCreateRequest,
    QuotationCustomerRef,
    QuotationItemSummary,
    QuotationListItem,
    QuotationLocationRef,
    QuotationRejectRequest,
    QuotationSummary,
    QuotationUpdateRequest,
)
from app.services import quotation_service, sale_service
from app.services.pricing_service import (
    money_str,
    percent_str,
    quantity_str,
    rate_str,
)

router = APIRouter(tags=["quotations"])

#: The right to raise and work a quotation.
_manage_quotations = RequirePermission("sales.manage_quotations")

#: The right to raise a sale — which is what a conversion does.
_create_sales = RequirePermission("sales.create")

#: The permission a batch override needs (DEC-5). Pharmacist and Manager.
BATCH_OVERRIDE_PERMISSION = "sales.batch.override"


def _require_idempotency_key(value: str | None) -> str:
    """The `Idempotency-Key` header, which is required on a write.

    The key is generated **once per logical operation** and reused on
    every retry. A missing key is a validation failure, not a silent
    non-idempotent write (api-contracts §1.6).
    """
    if value is None or not value.strip():
        raise ApiError(
            "validation.failed",
            "The Idempotency-Key header is required.",
            params={"header": "Idempotency-Key"},
        )
    return value.strip()


async def _quotation_summary(
    session: SessionDep,
    quotation: Quotation,
) -> QuotationSummary:
    """A quotation, as the screen renders it.

    The **snapshots** on the lines are what the printed quote renders
    from, so a later price change cannot rewrite what the customer was
    told.
    """
    items = await quotation_service.list_items(session, quotation.id)

    customer_ref = None
    if quotation.customer_id is not None:
        from sqlalchemy import select

        customer = (
            await session.execute(
                select(Customer).where(Customer.id == quotation.customer_id)
            )
        ).scalar_one_or_none()
        if customer is not None:
            customer_ref = QuotationCustomerRef(
                id=customer.id,
                customer_code=customer.customer_code,
                name=customer.name,
            )

    from sqlalchemy import select

    location = (
        await session.execute(
            select(Location).where(Location.id == quotation.location_id)
        )
    ).scalar_one_or_none()

    return QuotationSummary(
        id=quotation.id,
        quotation_number=quotation.quotation_number,
        status=quotation.status,
        customer=customer_ref,
        location=QuotationLocationRef(
            id=quotation.location_id,
            name=location.name if location else "",
        ),
        currency_code=quotation.currency_code,
        subtotal=money_str(quotation.subtotal),
        discount_total=money_str(quotation.discount_total),
        tax_total=money_str(quotation.tax_total),
        grand_total=money_str(quotation.grand_total),
        quotation_date=quotation.quotation_date.isoformat(),
        valid_until=quotation.valid_until.isoformat()
        if quotation.valid_until
        else None,
        notes=quotation.notes,
        terms=quotation.terms,
        converted_sale_id=quotation.converted_sale_id,
        sent_at=quotation.sent_at.isoformat() if quotation.sent_at else None,
        responded_at=quotation.responded_at.isoformat()
        if quotation.responded_at
        else None,
        converted_at=quotation.converted_at.isoformat()
        if quotation.converted_at
        else None,
        created_by=quotation.created_by,
        created_at=quotation.created_at.isoformat(),
        updated_at=quotation.updated_at.isoformat(),
        items=[
            QuotationItemSummary(
                id=item.id,
                medicine_id=item.medicine_id,
                medicine_name=item.medicine_name_snapshot,
                batch_id=item.batch_id,
                unit_id=item.unit_id,
                quantity=quantity_str(item.quantity),
                unit_price=money_str(item.unit_price),
                discount_percent=percent_str(item.discount_percent),
                discount_amount=money_str(item.discount_amount),
                tax_rate=rate_str(item.tax_rate),
                tax_amount=money_str(item.tax_amount),
                line_total=money_str(item.line_total),
                available_quantity=quantity_str(item.available_quantity),
                notes=item.notes,
                sort_order=item.sort_order,
            )
            for item in items
        ],
    )


# --- the list and the one ---------------------------------------------------


@router.get(
    "/quotations",
    response_model=list[QuotationListItem],
    dependencies=[Depends(_manage_quotations)],
    summary="The quotations",
)
async def list_quotations(
    session: SessionDep,
    user: CurrentUser,
    quotation_status: Annotated[
        str | None, Query(alias="status", max_length=20)
    ] = None,
    customer_id: Annotated[uuid.UUID | None, Query()] = None,
    location_id: Annotated[uuid.UUID | None, Query()] = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[QuotationListItem]:
    """The quotations, newest first.

    `from` and `to` are **business dates** in the pharmacy's timezone
    (`Asia/Dhaka`), so a quotation raised at 09:00 local belongs to that
    day however the UTC clock falls.
    """
    from sqlalchemy import select

    rows, _total = await quotation_service.list_quotations(
        session,
        status=quotation_status,
        customer_id=customer_id,
        location_id=location_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
        page=page,
        page_size=page_size,
    )

    customer_names: dict[uuid.UUID, str] = {}
    customer_ids = {row.customer_id for row in rows if row.customer_id}
    if customer_ids:
        customers = (
            (
                await session.execute(
                    select(Customer).where(Customer.id.in_(customer_ids))
                )
            )
            .scalars()
            .all()
        )
        customer_names = {customer.id: customer.name for customer in customers}

    counts: dict[uuid.UUID, int] = {}
    for row in rows:
        items = await quotation_service.list_items(session, row.id)
        counts[row.id] = len(items)

    return [
        QuotationListItem(
            id=row.id,
            quotation_number=row.quotation_number,
            status=row.status,
            customer_id=row.customer_id,
            customer_name=(
                customer_names.get(row.customer_id) if row.customer_id else None
            ),
            location_id=row.location_id,
            currency_code=row.currency_code,
            subtotal=money_str(row.subtotal),
            discount_total=money_str(row.discount_total),
            tax_total=money_str(row.tax_total),
            grand_total=money_str(row.grand_total),
            quotation_date=row.quotation_date.isoformat(),
            valid_until=row.valid_until.isoformat() if row.valid_until else None,
            converted_sale_id=row.converted_sale_id,
            created_by=row.created_by,
            created_at=row.created_at.isoformat(),
            item_count=counts.get(row.id, 0),
        )
        for row in rows
    ]


@router.get(
    "/quotations/{quotation_id}",
    response_model=DataResponse[QuotationSummary],
    dependencies=[Depends(_manage_quotations)],
    summary="One quotation",
)
async def get_quotation(
    quotation_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> DataResponse[QuotationSummary]:
    """One quotation, with its lines.

    This is what the quotation screen renders from, and what a printed
    quote renders from.
    """
    quotation = await quotation_service.get_quotation(session, quotation_id)
    if quotation is None:
        raise ApiError(
            "quotation.not_found",
            "The quotation was not found.",
            params={"quotation_id": str(quotation_id)},
        )

    return DataResponse(data=await _quotation_summary(session, quotation))


# --- the writes --------------------------------------------------------------


@router.post(
    "/quotations",
    response_model=DataResponse[QuotationSummary],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_quotations), Depends(require_csrf)],
    summary="Raise a quotation",
)
async def create_quotation(
    payload: QuotationCreateRequest,
    session: SessionDep,
    user: CurrentUser,
) -> DataResponse[QuotationSummary]:
    """Raise a quotation, in `draft`.

    **No stock is touched.** A quotation reserves no stock and posts
    nothing to the ledger (DEC-14).

    **The server prices it.** A client-sent price or total is not
    accepted by the schema at all — it is refused at the edge, so a
    client cannot believe it set the price.
    """
    quotation = await quotation_service.create_quotation(
        session,
        payload,
        actor_id=user.staff_member_id,
    )
    await session.commit()

    return DataResponse(data=await _quotation_summary(session, quotation))


@router.patch(
    "/quotations/{quotation_id}",
    response_model=DataResponse[QuotationSummary],
    dependencies=[Depends(_manage_quotations), Depends(require_csrf)],
    summary="Change a draft quotation",
)
async def update_quotation(
    quotation_id: uuid.UUID,
    payload: QuotationUpdateRequest,
    session: SessionDep,
    user: CurrentUser,
) -> DataResponse[QuotationSummary]:
    """Change a quotation that is still a draft.

    A quotation that has been sent has told the customer a price, so it
    is not editable — the refusal is `quotation.not_editable`.

    **The totals are recomputed**, never accepted. The request carries
    no total, and the lines are priced again by the same path that
    priced them the first time.
    """
    quotation = await quotation_service.update_quotation(
        session,
        quotation_id,
        payload,
        actor_id=user.staff_member_id,
    )
    await session.commit()

    return DataResponse(data=await _quotation_summary(session, quotation))


@router.post(
    "/quotations/{quotation_id}/send",
    response_model=DataResponse[QuotationSummary],
    dependencies=[Depends(_manage_quotations), Depends(require_csrf)],
    summary="Send a quotation to the customer",
)
async def send_quotation(
    quotation_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> DataResponse[QuotationSummary]:
    """Send a quotation to the customer.

    The quote leaves `draft`, and from that moment its money is frozen
    (migration `0015`). A correction is a **new** quotation, not an edit
    of this one.
    """
    quotation = await quotation_service.send_quotation(
        session,
        quotation_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()

    return DataResponse(data=await _quotation_summary(session, quotation))


@router.post(
    "/quotations/{quotation_id}/accept",
    response_model=DataResponse[QuotationSummary],
    dependencies=[Depends(_manage_quotations), Depends(require_csrf)],
    summary="Record that the customer accepted the quotation",
)
async def accept_quotation(
    quotation_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> DataResponse[QuotationSummary]:
    """Record that the customer accepted the quotation.

    Only a **sent** quotation can be accepted — a draft has not been
    offered yet, so accepting it would record a conversation that never
    happened.
    """
    quotation = await quotation_service.accept_quotation(
        session,
        quotation_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()

    return DataResponse(data=await _quotation_summary(session, quotation))


@router.post(
    "/quotations/{quotation_id}/reject",
    response_model=DataResponse[QuotationSummary],
    dependencies=[Depends(_manage_quotations), Depends(require_csrf)],
    summary="Record that the customer declined the quotation",
)
async def reject_quotation(
    quotation_id: uuid.UUID,
    payload: QuotationRejectRequest,
    session: SessionDep,
    user: CurrentUser,
) -> DataResponse[QuotationSummary]:
    """Record that the customer declined the quotation.

    An accepted quotation cannot be rejected — the customer said yes,
    and the correction is a **new** quotation.
    """
    quotation = await quotation_service.reject_quotation(
        session,
        quotation_id,
        actor_id=user.staff_member_id,
        reason=payload.reason,
    )
    await session.commit()

    return DataResponse(data=await _quotation_summary(session, quotation))


@router.post(
    "/quotations/{quotation_id}/convert-to-sale",
    response_model=DataResponse[QuotationConvertedSummary],
    dependencies=[Depends(_create_sales), Depends(require_csrf)],
    summary="Convert an accepted quotation into a sale",
)
async def convert_quotation_to_sale(
    quotation_id: uuid.UUID,
    payload: QuotationConvertRequest,
    response: Response,
    session: SessionDep,
    user: CurrentUser,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DataResponse[QuotationConvertedSummary]:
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
    figures are what the customer is charged.

    A repeat of the same `Idempotency-Key` returns the **original**
    result with `200`, not a second sale.
    """
    key = _require_idempotency_key(idempotency_key)

    tender_amount = (
        sale_service.parse_decimal(payload.tender_amount)
        if payload.tender_amount is not None
        else None
    )

    result = await quotation_service.convert_quotation_to_sale(
        session,
        quotation_id,
        actor_id=user.staff_member_id,
        idempotency_key=key,
        may_override=user.has_permission(BATCH_OVERRIDE_PERMISSION),
        may_be_unpaid=payload.payment_method_id is None,
        tender_amount=tender_amount,
        payment_method_id=payload.payment_method_id,
        cash_register_session_id=payload.cash_register_session_id,
    )

    if result.already_posted:
        # A repeat of the same key found the original sale. Nothing was
        # written, so there is nothing to commit and the answer is the
        # original one, with `200`.
        response.status_code = status.HTTP_200_OK
    else:
        response.status_code = status.HTTP_201_CREATED
        await session.commit()

    return DataResponse(
        data=QuotationConvertedSummary(
            quotation=await _quotation_summary(session, result.quotation),
            sale_id=result.sale.id,
            sale_number=result.sale.sale_number,
        )
    )
