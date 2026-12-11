"""The sales endpoints — the online POS slice.

Four things live here:

- `POST /sales/validate` — the **dry run**. It writes nothing, it prices
  the cart server-side and returns the per-line problems as
  machine-readable codes so the cart can show all of them at once
  (spec §5.8).
- `POST /sales` — the **checkout**. One transaction; on any failure the
  whole thing rolls back and zero rows remain (spec §5.7).
- `GET /sales` and `GET /sales/{id}` — the sales ledger.
- `GET /payment-methods` — the tenders the till accepts, and
  `PATCH /payment-methods/{id}` — the switch that turns one of them on
  or off.

The **server is the sole authority** on price, discount, tax and totals. A
client-sent price is ignored and recomputed, never compared (ACC-16).

Every mutation carries an `Idempotency-Key`, and a repeat of the same key
returns the original sale rather than writing a second one.
"""

import uuid
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Response, status

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission, require_csrf
from app.models.payment_methods import PaymentMethod
from app.models.sale_return_items import SaleReturnItem
from app.models.sale_returns import SaleReturn
from app.models.sales import Sale
from app.schemas.common import DataResponse
from app.schemas.sales import (
    PaymentMethodSummary,
    PaymentMethodUpdate,
    SaleCreateRequest,
    SaleListItem,
    SalePaymentCreateRequest,
    SaleReturnCreateRequest,
    SaleReturnItemSummary,
    SaleReturnSummary,
    SaleSummary,
    SaleValidateRequest,
    SaleVoidRequest,
)
from app.services import (
    audit_service,
    payment_method_service,
    receipt_service,
    sale_adjustment_service,
    sale_service,
)
from app.services.pricing_service import money_str, percent_str, quantity_str, rate_str

router = APIRouter(tags=["sales"])

_create_sales = RequirePermission("sales.create")
_view_sales = RequirePermission("sales.view")
_record_payments = RequirePermission("finance.record_payments")
_void_sales = RequirePermission("sales.void")
_process_returns = RequirePermission("sales.process_returns")

#: The right to change **how the shop takes money** — the tenders it
#: accepts. The **read** of the tender list is `sales.access`, because
#: the till needs it; the **write** is the owner's decision.
_manage_payment_settings = RequirePermission("settings.payment_settings")

#: The right to open the point-of-sale screen. The till needs it to
#: read the tenders the shop accepts.
_access_sales = RequirePermission("sales.access")

#: The permission a batch override needs (DEC-5). Pharmacist and Manager.
BATCH_OVERRIDE_PERMISSION = "sales.batch.override"


def _require_idempotency_key(value: str | None) -> str:
    """The `Idempotency-Key` header, which is required on a checkout.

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


async def _sale_summary(
    session: SessionDep,
    sale: Sale,
) -> SaleSummary:
    """A posted sale, as the receipt renders it.

    The receipt renders **from this**, never from local cart state
    (spec §5.9).
    """
    items = await sale_service.list_sale_items(session, sale.id)
    payments = await sale_service.list_sale_payments(session, sale.id)

    customer_ref = None
    if sale.customer_id is not None:
        from sqlalchemy import select

        from app.models.customers import Customer

        customer = (
            await session.execute(
                select(Customer).where(Customer.id == sale.customer_id)
            )
        ).scalar_one_or_none()
        if customer is not None:
            customer_ref = {
                "id": customer.id,
                "customer_code": customer.customer_code,
                "name": customer.name,
            }

    location = await sale_service.get_location(session, sale.location_id)

    item_summaries = []
    for item in items:
        from sqlalchemy import select

        from app.models.units import Unit

        unit = (
            await session.execute(select(Unit).where(Unit.id == item.unit_id))
        ).scalar_one_or_none()

        item_summaries.append(
            {
                "id": item.id,
                "line_index": item.line_index,
                "medicine_id": item.medicine_id,
                "medicine_name": item.medicine_name_snapshot,
                "generic_name": item.generic_name_snapshot,
                "batch_id": item.batch_id,
                "batch_number": item.batch_number_snapshot,
                "expiry_date": item.expiry_date_snapshot.isoformat(),
                "manufacturer": item.manufacturer_snapshot,
                "quantity": quantity_str(item.quantity),
                "unit": {
                    "id": item.unit_id,
                    "code": unit.code if unit else "",
                    "name": unit.name if unit else item.unit_name_snapshot,
                },
                "unit_price": money_str(item.unit_price),
                "unit_cost_snapshot": money_str(item.unit_cost_snapshot),
                "discount_percent": percent_str(item.discount_percent),
                "discount_amount": money_str(item.discount_amount),
                "tax_rate": rate_str(item.tax_rate_snapshot),
                "tax_amount": money_str(item.tax_amount),
                "line_total": money_str(item.line_total),
                "is_prescription_item": item.is_prescription_item,
            }
        )

    payment_summaries = []
    for payment in payments:
        method = await sale_service.get_payment_method(
            session, payment.payment_method_id
        )
        payment_summaries.append(
            {
                "id": payment.id,
                "payment_method": {
                    "id": payment.payment_method_id,
                    "code": method.code if method else "",
                    "name": method.name if method else "",
                },
                "amount": money_str(payment.amount),
                "applied_amount": money_str(payment.applied_amount),
                "change_amount": money_str(payment.change_amount),
                "reference_number": payment.reference_number,
                "is_store_credit": payment.is_store_credit,
                "status": payment.status,
            }
        )

    return SaleSummary(
        id=sale.id,
        sale_number=sale.sale_number,
        status=sale.status,
        payment_status=sale.payment_status,
        source=sale.source,
        customer=customer_ref,
        location={
            "id": sale.location_id,
            "name": location.name if location else "",
        },
        cash_register_session_id=sale.cash_register_session_id,
        currency_code=sale.currency_code,
        subtotal=money_str(sale.subtotal),
        line_discount_total=money_str(sale.line_discount_total),
        invoice_discount_amount=money_str(sale.invoice_discount_amount),
        tax_total=money_str(sale.tax_total),
        rounding_amount=money_str(sale.rounding_amount),
        grand_total=money_str(sale.grand_total),
        paid_amount=money_str(sale.paid_amount),
        change_amount=money_str(sale.change_amount),
        balance_due=money_str(sale.balance_due),
        posted_at=sale.posted_at.isoformat() if sale.posted_at else None,
        items=item_summaries,
        payments=payment_summaries,
    )


async def _return_summary(
    session: SessionDep,
    sale_return: SaleReturn,
    items: list[SaleReturnItem],
) -> SaleReturnSummary:
    """A processed return, as the counterfoil renders it.

    Every figure on the return comes from the **original sale line's
    snapshot**, so the refund is a refund of what the customer actually
    paid.
    """
    return SaleReturnSummary(
        id=sale_return.id,
        return_number=sale_return.return_number,
        sale_id=sale_return.sale_id,
        status=sale_return.status,
        return_date=sale_return.return_date.isoformat(),
        reason_code=sale_return.reason_code,
        reason_note=sale_return.reason_note,
        subtotal=money_str(sale_return.subtotal),
        tax_total=money_str(sale_return.tax_total),
        discount_total=money_str(sale_return.discount_total),
        total_amount=money_str(sale_return.total_amount),
        refund_amount=money_str(sale_return.refund_amount),
        refund_method_id=sale_return.refund_method_id,
        restock_approved=sale_return.restock_approved,
        items=[
            SaleReturnItemSummary(
                id=item.id,
                sale_item_id=item.sale_item_id,
                medicine_id=item.medicine_id,
                batch_id=item.batch_id,
                quantity=quantity_str(item.quantity),
                unit_price=money_str(item.unit_price),
                discount_amount=money_str(item.discount_amount),
                tax_amount=money_str(item.tax_amount),
                line_total=money_str(item.line_total),
                restock_quantity=quantity_str(item.restock_quantity),
                disposition=item.disposition,
            )
            for item in items
        ],
    )


@router.post(
    "/sales/validate",
    dependencies=[Depends(_create_sales), Depends(require_csrf)],
    summary="Validate a cart without writing anything",
)
async def validate_sale(
    body: SaleValidateRequest,
    session: SessionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    """The dry run.

    Every line is checked, the prices, discounts, tax and totals are
    recalculated, the FEFO batch is suggested when the client did not name
    one, and the per-line problems come back as machine-readable codes.

    **Line-level problems are returned in the body, not as an HTTP error**,
    so the cart can show all of them at once (api-contracts §5.1).

    The answer is wrapped in the `{"data": ...}` envelope, like every
    other endpoint. The till reads `data.totals` and `data.items`; a bare
    object here left the cart showing zero for every figure.
    """
    payload = await sale_service.validate_cart(
        session,
        body,
        may_override=user.has_permission(BATCH_OVERRIDE_PERMISSION),
    )
    return {"data": payload}


@router.post(
    "/sales",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_create_sales), Depends(require_csrf)],
    summary="Post a sale",
)
async def create_sale(
    body: SaleCreateRequest,
    response: Response,
    session: SessionDep,
    user: CurrentUser,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> dict[str, Any]:
    """The checkout.

    Everything happens in **one** transaction. On any failure the whole
    transaction rolls back and **zero rows** remain (spec §5.7).

    A repeat of the same `Idempotency-Key` — or of the same
    `local_sale_id` — returns the **original** sale with `200`, not a
    second one.
    """
    key = _require_idempotency_key(idempotency_key)

    # A sale at the till **must be tendered**. The rule belongs to the
    # till, not to the document: a sale raised by the dispensing path may
    # be posted unpaid, but a customer at the counter has not paid until
    # a tender is taken.
    if not body.payments:
        raise ApiError(
            "validation.failed",
            "A sale must have at least one payment.",
            params={"field": "payments"},
        )

    sale, already_posted = await sale_service.post_sale(
        session,
        body,
        actor_id=user.staff_member_id,
        may_override=user.has_permission(BATCH_OVERRIDE_PERMISSION),
        idempotency_key=key,
    )

    if already_posted:
        # A repeat is **not** a new sale, so it is `200`, not `201`. The
        # decorator sets `201` for a new sale; the repeat overrides it.
        response.status_code = status.HTTP_200_OK
    else:
        # One commit for the whole checkout: the sale, its lines, its
        # payments, the stock movements, the stock levels, the customer
        # ledger, the cash movement and the audit row. On any failure
        # before this point the session rolls back and **zero rows
        # remain** (spec §5.7).
        await session.commit()

    summary = await _sale_summary(session, sale)
    return {"data": summary.model_dump(mode="json")}


@router.get(
    "/sales",
    response_model=list[SaleListItem],
    dependencies=[Depends(_view_sales)],
    summary="The sales ledger",
)
async def list_sales(
    session: SessionDep,
    user: CurrentUser,
    sale_status: Annotated[str | None, Query(alias="status")] = None,
    payment_status: Annotated[str | None, Query()] = None,
    customer_id: Annotated[uuid.UUID | None, Query()] = None,
    cashier_id: Annotated[uuid.UUID | None, Query()] = None,
    location_id: Annotated[uuid.UUID | None, Query()] = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    source: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    sort: Annotated[str, Query()] = "created_at",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[SaleListItem]:
    """The sales, newest first.

    The ledger the owner and the manager read. The filter set is the one
    the sales page needs: the status, the payment status, the customer,
    the cashier, the location, the source and the sale number.

    `from` and `to` are **business dates** in the pharmacy's timezone
    (`Asia/Dhaka`), not UTC days, so a sale posted at 09:00 local belongs
    to that day however the UTC clock falls.
    """
    from sqlalchemy import select

    from app.models.customers import Customer

    query = select(Sale)

    if sale_status:
        query = query.where(Sale.status == sale_status)
    if payment_status:
        query = query.where(Sale.payment_status == payment_status)
    if customer_id:
        query = query.where(Sale.customer_id == customer_id)
    if cashier_id:
        query = query.where(Sale.created_by == cashier_id)
    if location_id:
        query = query.where(Sale.location_id == location_id)
    if source:
        query = query.where(Sale.source == source)
    if search:
        query = query.where(Sale.sale_number.ilike(f"%{search.strip()}%"))

    if date_from is not None:
        start, _ = sale_service.business_day_bounds(date_from)
        query = query.where(Sale.created_at >= start)
    if date_to is not None:
        _, end = sale_service.business_day_bounds(date_to)
        # The upper bound is **exclusive**: `to` is the last day included,
        # so the window ends at the next day's midnight.
        query = query.where(Sale.created_at < end)

    if sort == "grand_total":
        query = query.order_by(Sale.grand_total.desc(), Sale.id)
    elif sort == "sale_number":
        query = query.order_by(Sale.sale_number.desc())
    else:
        query = query.order_by(Sale.created_at.desc(), Sale.id)

    query = query.offset((page - 1) * page_size).limit(page_size)

    rows = list((await session.execute(query)).scalars().all())

    customer_names: dict[uuid.UUID, str] = {}
    customer_ids = {sale.customer_id for sale in rows if sale.customer_id}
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

    return [
        SaleListItem(
            id=sale.id,
            sale_number=sale.sale_number,
            status=sale.status,
            payment_status=sale.payment_status,
            source=sale.source,
            customer_name=(
                customer_names.get(sale.customer_id) if sale.customer_id else None
            ),
            customer_id=sale.customer_id,
            location_id=sale.location_id,
            currency_code=sale.currency_code,
            subtotal=money_str(sale.subtotal),
            tax_total=money_str(sale.tax_total),
            grand_total=money_str(sale.grand_total),
            paid_amount=money_str(sale.paid_amount),
            balance_due=money_str(sale.balance_due),
            created_by=sale.created_by,
            created_at=sale.created_at.isoformat(),
            posted_at=sale.posted_at.isoformat() if sale.posted_at else None,
        )
        for sale in rows
    ]


@router.get(
    "/sales/{sale_id}",
    response_model=SaleSummary,
    dependencies=[Depends(_view_sales)],
    summary="One sale",
)
async def get_sale(
    sale_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> SaleSummary:
    """One posted sale, with its lines and its tenders.

    This is what the receipt renders from (spec §5.9).
    """
    sale = await sale_service.get_sale(session, sale_id)
    if sale is None:
        raise ApiError(
            "sale.not_found",
            "The sale was not found.",
            params={"sale_id": str(sale_id)},
        )

    return await _sale_summary(session, sale)


@router.get(
    "/sales/{sale_id}/receipt",
    dependencies=[Depends(_view_sales)],
    summary="The receipt for a sale",
)
async def get_sale_receipt(
    sale_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    reprint: bool = Query(
        default=False,
        description="Whether this receipt is a reprint, which is marked as one.",
    ),
) -> dict[str, Any]:
    """The receipt for a sale — the payload the receipt prints.

    **Everything here is the server's own figures.** The line totals,
    the discount, the tax, the grand total and the tenders are read back
    from the posted sale, so the receipt cannot disagree with the ledger
    (spec §5.9). The paper size and the receipt's toggles come from the
    business settings, because they are the shop's decisions and not the
    client's.

    The endpoint is **read-only**. Nothing here writes, and nothing here
    changes the sale. Reading a receipt is not an audit event — there
    is nothing to audit about a document that was already on the server.

    `?reprint=true` marks the receipt as a reprint. The staff guide
    requires it: the shop has to be able to tell the difference between
    a receipt a customer has and a receipt somebody printed twice.
    """
    sale = await sale_service.get_sale(session, sale_id)
    if sale is None:
        raise ApiError(
            "sale.not_found",
            "The sale was not found.",
            params={"sale_id": str(sale_id)},
        )

    payload = await receipt_service.build_receipt(session, sale, is_reprint=reprint)
    return {"data": payload.model_dump(mode="json")}


@router.get(
    "/payment-methods",
    response_model=list[PaymentMethodSummary],
    dependencies=[Depends(_access_sales)],
    summary="The tenders the till accepts",
)
async def list_payment_methods(
    session: SessionDep,
    user: CurrentUser,
) -> list[PaymentMethodSummary]:
    """Every active tender, in display order.

    **"Mixed" and "Online" are not methods.** "Mixed" is a derived display
    value for a sale that took more than one tender; it has no row and is
    never seeded (DEC-10).

    The tenders are the shop's own configuration — how it takes money —
    so they are read by the till, and the till is gated by
    `sales.access`. A staff member who may not open the point of sale
    has no business asking what tenders the shop accepts.

    **Only the active tenders are listed**, and that is the same answer
    the till's buttons are built from. A tender the shop has turned off
    is gone from here, so the till and the settings screen cannot
    disagree about what the shop takes.
    """
    from sqlalchemy import select

    rows = (
        (
            await session.execute(
                select(PaymentMethod)
                .where(PaymentMethod.is_active.is_(True))
                .order_by(PaymentMethod.sort_order, PaymentMethod.name)
            )
        )
        .scalars()
        .all()
    )

    return [
        PaymentMethodSummary(
            id=method.id,
            code=method.code,
            name=method.name,
            is_cash=method.is_cash,
            is_credit=method.is_credit,
            requires_reference=method.requires_reference,
            is_online=method.is_online,
            is_active=method.is_active,
            sort_order=method.sort_order,
        )
        for method in rows
    ]


@router.patch(
    "/payment-methods/{method_id}",
    response_model=DataResponse[PaymentMethodSummary],
    dependencies=[Depends(_manage_payment_settings), Depends(require_csrf)],
    summary="Turn one of the shop's tenders on or off",
)
async def update_payment_method(
    session: SessionDep,
    user: CurrentUser,
    method_id: uuid.UUID,
    payload: PaymentMethodUpdate,
) -> DataResponse[PaymentMethodSummary]:
    """Turn one of the shop's tenders on or off.

    **The read and the write are gated differently, deliberately.** The
    **read** is `sales.access`, because the till needs to know what
    tenders the shop takes. The **write** is `settings.payment_settings`,
    because changing how the shop takes money is the owner's decision —
    a cashier can work the till and cannot reconfigure it.

    **Turning a tender off is a deactivation, not a delete.** A tender
    that has been used on a posted sale keeps its row: the sale's
    `payment_method_id` points at it and the receipt must keep its
    reference. The tender simply stops appearing in
    `GET /payment-methods`, and so stops being accepted at the till.

    **The last tender cannot be turned off.** A shop with no tender at
    all cannot take money.
    """
    method = await payment_method_service.get_payment_method(session, method_id)

    before = payment_method_service.payment_method_payload(method)

    updated = await payment_method_service.set_payment_method_active(
        session, method, is_active=payload.is_active
    )

    after = payment_method_service.payment_method_payload(updated)

    await audit_service.record_audit(
        session,
        action="payment_method.updated",
        entity_type="payment_method",
        entity_id=updated.id,
        before_data={"is_active": before["is_active"]},
        after_data={"is_active": after["is_active"]},
    )

    await session.commit()
    return DataResponse(data=PaymentMethodSummary(**after))


# --- the adjustments to a posted sale ------------------------------------------


@router.post(
    "/sales/{sale_id}/payments",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_record_payments), Depends(require_csrf)],
    summary="Record an additional tender against a posted sale",
)
async def create_sale_payment(
    sale_id: uuid.UUID,
    body: SalePaymentCreateRequest,
    response: Response,
    session: SessionDep,
    user: CurrentUser,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> dict[str, Any]:
    """Record an additional tender against a posted sale.

    For example a card payment settling the balance left by a cash tender.
    The sale's `payment_status` is **recomputed** from the sum of the
    tenders on every write — it is never accepted from a client
    (data-dictionary §9.1).

    A repeat of the same `Idempotency-Key` returns the original tender
    with `200`, not a second one.
    """
    key = _require_idempotency_key(idempotency_key)

    result = await sale_adjustment_service.record_payment(
        session,
        sale_id,
        payment_method_id=body.payment_method_id,
        amount=body.amount,
        reference_number=body.reference_number,
        idempotency_key=key,
        actor_id=user.staff_member_id,
    )

    if result.already_recorded:
        response.status_code = status.HTTP_200_OK
    else:
        await session.commit()

    summary = await _sale_summary(session, result.sale)
    return {"data": summary.model_dump(mode="json")}


@router.post(
    "/sales/{sale_id}/void",
    dependencies=[Depends(_void_sales), Depends(require_csrf)],
    summary="Void a posted sale",
)
async def void_sale(
    sale_id: uuid.UUID,
    body: SaleVoidRequest,
    session: SessionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    """Void a posted sale.

    The stock comes back as **reversing** `stock_movements` rows. The sale
    row's money is never edited — a void unwinds a sale's consequences, it
    does not rewrite its history.

    A sale with returns against it cannot be voided
    (`sale.not_voidable`).
    """
    result = await sale_adjustment_service.void_sale(
        session,
        sale_id,
        reason=body.reason,
        actor_id=user.staff_member_id,
    )
    await session.commit()

    summary = await _sale_summary(session, result.sale)
    return {"data": summary.model_dump(mode="json")}


@router.post(
    "/sales/{sale_id}/returns",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_process_returns), Depends(require_csrf)],
    summary="Process a return against a posted sale",
)
async def create_sale_return(
    sale_id: uuid.UUID,
    body: SaleReturnCreateRequest,
    response: Response,
    session: SessionDep,
    user: CurrentUser,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> dict[str, Any]:
    """Process a return against a posted sale.

    The refund is computed **from the original sale lines** — the unit
    price, the discount share and the tax share are read from the
    `sale_items` snapshots, never recomputed from today's price (ACC-7).

    Restock is approved **per item**, so an item that is not restocked
    changes the money but not the stock.

    A repeat of the same `Idempotency-Key` returns the original return
    with `200`, not a second one.
    """
    key = _require_idempotency_key(idempotency_key)

    result = await sale_adjustment_service.process_return(
        session,
        sale_id,
        request=body,
        idempotency_key=key,
        actor_id=user.staff_member_id,
    )

    if result.already_recorded:
        response.status_code = status.HTTP_200_OK
    else:
        await session.commit()

    return {"data": await _return_summary(session, result.sale_return, result.items)}
