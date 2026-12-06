"""The Purchasing group's endpoints — suppliers, purchase orders, goods
receipts, purchases and purchase returns.

They live on **one router**, mirroring how `sales.py` holds the Sales
group: the whole purchasing lifecycle is one conversation with one
supplier, and splitting it across five modules would scatter the
invariants that hold it together.

Every mutation requires the CSRF token, and every mutation is audited.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response, status

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import (
    CurrentUser,
    RequirePermission,
    require_csrf,
)
from app.schemas.common import DataResponse
from app.schemas.purchasing import (
    GoodsReceiptCreate,
    GoodsReceiptDetail,
    GoodsReceiptSummary,
    PurchaseCreate,
    PurchaseDetail,
    PurchaseOrderCreate,
    PurchaseOrderDetail,
    PurchaseOrderSummary,
    PurchaseOrderUpdate,
    PurchasePostRequest,
    PurchaseReturnCreate,
    PurchaseReturnDetail,
    PurchaseReturnRejectRequest,
    PurchaseReturnSummary,
    PurchaseSummary,
    PurchaseUpdate,
    SupplierCreate,
    SupplierDetail,
    SupplierSummary,
    SupplierUpdate,
)
from app.services import (
    audit_service,
    goods_receipt_service,
    purchase_order_service,
    purchase_return_service,
    purchase_service,
    supplier_service,
)

router = APIRouter(tags=["purchasing"])

_manage_suppliers = RequirePermission("purchases.manage_suppliers")
_view_purchases = RequirePermission("purchases.view_purchases")
_create_orders = RequirePermission("purchases.create_purchase_orders")
_approve_orders = RequirePermission("purchases.approve_orders")
_process_returns = RequirePermission("purchases.process_returns")


def _require_idempotency_key(value: str | None) -> str:
    """The `Idempotency-Key` header, which is required on a create.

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


@router.get(
    "/suppliers",
    response_model=list[SupplierSummary],
    dependencies=[Depends(_manage_suppliers)],
)
async def list_suppliers(
    session: SessionDep,
    user: CurrentUser,
    search: Annotated[str | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[SupplierSummary]:
    """The suppliers, alphabetically.

    There is **no DELETE endpoint** — a supplier that has been used is
    retired with `is_active = false`, which keeps its history readable.
    """
    rows, _total = await supplier_service.list_suppliers(
        session,
        search=search,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return [SupplierSummary(**row) for row in rows]


@router.post(
    "/suppliers",
    response_model=DataResponse[SupplierDetail],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_suppliers), Depends(require_csrf)],
)
async def create_supplier(
    session: SessionDep,
    user: CurrentUser,
    payload: SupplierCreate,
) -> DataResponse[SupplierDetail]:
    """Create a supplier.

    The `supplier_code` is **server-minted** from the `supplier`
    sequence — the client never sends one.
    """
    supplier = await supplier_service.create_supplier(
        session,
        name=payload.name,
        legal_name=payload.legal_name,
        contact_person=payload.contact_person,
        phone=payload.phone,
        email=payload.email,
        address=payload.address,
        license_number=payload.license_number,
        payment_terms_days=payload.payment_terms_days,
        credit_limit=payload.credit_limit,
        is_active=payload.is_active,
        created_by=user.staff_member_id,
    )

    await audit_service.record_audit(
        session,
        action="supplier.created",
        entity_type="supplier",
        entity_id=supplier.id,
        after_data={
            "supplier_code": supplier.supplier_code,
            "name": supplier.name,
            "payment_terms_days": supplier.payment_terms_days,
        },
    )

    await session.commit()

    body = await supplier_service.supplier_detail_payload(supplier)
    return DataResponse(data=SupplierDetail(**body))


@router.get(
    "/suppliers/{supplier_id}",
    response_model=DataResponse[SupplierDetail],
    dependencies=[Depends(_manage_suppliers)],
)
async def get_supplier(
    session: SessionDep,
    user: CurrentUser,
    supplier_id: uuid.UUID,
) -> DataResponse[SupplierDetail]:
    """One supplier, in full."""
    supplier = await supplier_service.get_supplier(session, supplier_id)
    body = await supplier_service.supplier_detail_payload(supplier)
    return DataResponse(data=SupplierDetail(**body))


@router.patch(
    "/suppliers/{supplier_id}",
    response_model=DataResponse[SupplierDetail],
    dependencies=[Depends(_manage_suppliers), Depends(require_csrf)],
)
async def update_supplier(
    session: SessionDep,
    user: CurrentUser,
    supplier_id: uuid.UUID,
    payload: SupplierUpdate,
) -> DataResponse[SupplierDetail]:
    """Change a supplier.

    The `supplier_code` is not changeable — a code is minted once and
    never moves.
    """
    supplier = await supplier_service.get_supplier(session, supplier_id)

    before = {
        "name": supplier.name,
        "contact_person": supplier.contact_person,
        "phone": supplier.phone,
        "email": supplier.email,
        "payment_terms_days": supplier.payment_terms_days,
        "credit_limit": str(supplier.credit_limit),
        "is_active": supplier.is_active,
    }

    await supplier_service.update_supplier(
        session,
        supplier,
        name=payload.name,
        legal_name=payload.legal_name,
        contact_person=payload.contact_person,
        phone=payload.phone,
        email=payload.email,
        address=payload.address,
        license_number=payload.license_number,
        payment_terms_days=payload.payment_terms_days,
        credit_limit=payload.credit_limit,
        is_active=payload.is_active,
    )

    await audit_service.record_audit(
        session,
        action="supplier.updated",
        entity_type="supplier",
        entity_id=supplier.id,
        before_data=before,
        after_data={
            "name": supplier.name,
            "contact_person": supplier.contact_person,
            "phone": supplier.phone,
            "email": supplier.email,
            "payment_terms_days": supplier.payment_terms_days,
            "credit_limit": str(supplier.credit_limit),
            "is_active": supplier.is_active,
        },
    )

    await session.commit()

    body = await supplier_service.supplier_detail_payload(supplier)
    return DataResponse(data=SupplierDetail(**body))


# --- purchase orders ---------------------------------------------------------


@router.get(
    "/purchase-orders",
    response_model=list[PurchaseOrderSummary],
    dependencies=[Depends(_view_purchases)],
)
async def list_purchase_orders(
    session: SessionDep,
    user: CurrentUser,
    supplier_id: Annotated[uuid.UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[PurchaseOrderSummary]:
    """The purchase orders, newest first."""
    rows, _total = await purchase_order_service.list_purchase_orders(
        session,
        supplier_id=supplier_id,
        status=status,
        page=page,
        page_size=page_size,
    )
    return [PurchaseOrderSummary(**row) for row in rows]


@router.post(
    "/purchase-orders",
    response_model=DataResponse[PurchaseOrderDetail],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_create_orders), Depends(require_csrf)],
)
async def create_purchase_order(
    session: SessionDep,
    user: CurrentUser,
    payload: PurchaseOrderCreate,
) -> DataResponse[PurchaseOrderDetail]:
    """Create a purchase order.

    The total is **computed from the lines**, never taken from the
    request — a client-sent `total_amount` is ignored.
    """
    order = await purchase_order_service.create_purchase_order(
        session,
        supplier_id=payload.supplier_id,
        expected_delivery_date=payload.expected_delivery_date,
        notes=payload.notes,
        items=[
            purchase_order_service.LineInput(
                medicine_id=item.medicine_id,
                quantity=item.quantity,
                unit_price=item.unit_price,
                unit_id=item.unit_id,
                notes=item.notes,
            )
            for item in payload.items
        ],
        created_by=user.staff_member_id,
    )

    await audit_service.record_audit(
        session,
        action="purchase_order.created",
        entity_type="purchase_order",
        entity_id=order.id,
        after_data={
            "po_number": order.po_number,
            "supplier_id": str(order.supplier_id),
            "status": order.status,
            "total_amount": str(order.total_amount),
            "item_count": len(payload.items),
        },
    )

    await session.commit()

    body = await purchase_order_service.order_detail_payload(session, order)
    return DataResponse(data=PurchaseOrderDetail(**body))


@router.get(
    "/purchase-orders/{order_id}",
    response_model=DataResponse[PurchaseOrderDetail],
    dependencies=[Depends(_view_purchases)],
)
async def get_purchase_order(
    session: SessionDep,
    user: CurrentUser,
    order_id: uuid.UUID,
) -> DataResponse[PurchaseOrderDetail]:
    """One purchase order, with its lines."""
    order = await purchase_order_service.get_purchase_order(session, order_id)
    body = await purchase_order_service.order_detail_payload(session, order)
    return DataResponse(data=PurchaseOrderDetail(**body))


@router.patch(
    "/purchase-orders/{order_id}",
    response_model=DataResponse[PurchaseOrderDetail],
    dependencies=[Depends(_create_orders), Depends(require_csrf)],
)
async def update_purchase_order(
    session: SessionDep,
    user: CurrentUser,
    order_id: uuid.UUID,
    payload: PurchaseOrderUpdate,
) -> DataResponse[PurchaseOrderDetail]:
    """Change a purchase order.

    Legal **only** while it is a draft — a submitted order is a promise
    to the supplier.
    """
    order = await purchase_order_service.get_purchase_order(session, order_id)

    before = {
        "status": order.status,
        "expected_delivery_date": (
            order.expected_delivery_date.isoformat()
            if order.expected_delivery_date
            else None
        ),
        "total_amount": str(order.total_amount),
    }

    await purchase_order_service.update_purchase_order(
        session,
        order,
        expected_delivery_date=payload.expected_delivery_date,
        notes=payload.notes,
        items=(
            [
                purchase_order_service.LineInput(
                    medicine_id=item.medicine_id,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    unit_id=item.unit_id,
                    notes=item.notes,
                )
                for item in payload.items
            ]
            if payload.items is not None
            else None
        ),
    )

    await audit_service.record_audit(
        session,
        action="purchase_order.updated",
        entity_type="purchase_order",
        entity_id=order.id,
        before_data=before,
        after_data={
            "status": order.status,
            "expected_delivery_date": (
                order.expected_delivery_date.isoformat()
                if order.expected_delivery_date
                else None
            ),
            "total_amount": str(order.total_amount),
        },
    )

    await session.commit()

    body = await purchase_order_service.order_detail_payload(session, order)
    return DataResponse(data=PurchaseOrderDetail(**body))


@router.post(
    "/purchase-orders/{order_id}/submit",
    response_model=DataResponse[PurchaseOrderDetail],
    dependencies=[Depends(_create_orders), Depends(require_csrf)],
)
async def submit_purchase_order(
    session: SessionDep,
    user: CurrentUser,
    order_id: uuid.UUID,
) -> DataResponse[PurchaseOrderDetail]:
    """Move a draft to `pending_approval`.

    A second submit is refused — the order is already out of the
    owner's hands.
    """
    order = await purchase_order_service.get_purchase_order(session, order_id)

    await purchase_order_service.submit_purchase_order(session, order)

    await audit_service.record_audit(
        session,
        action="purchase_order.submitted",
        entity_type="purchase_order",
        entity_id=order.id,
        after_data={"status": order.status},
    )

    await session.commit()

    body = await purchase_order_service.order_detail_payload(session, order)
    return DataResponse(data=PurchaseOrderDetail(**body))


@router.post(
    "/purchase-orders/{order_id}/approve",
    response_model=DataResponse[PurchaseOrderDetail],
    dependencies=[Depends(_approve_orders), Depends(require_csrf)],
)
async def approve_purchase_order(
    session: SessionDep,
    user: CurrentUser,
    order_id: uuid.UUID,
) -> DataResponse[PurchaseOrderDetail]:
    """Approve a pending purchase order.

    Approval is a **separate permission** from raising the order — the
    person who raised it is not the person who signs it — and it writes
    an audit row, because it is the moment the order becomes a
    commitment.
    """
    order = await purchase_order_service.get_purchase_order(session, order_id)

    await purchase_order_service.approve_purchase_order(
        session, order, approved_by=user.staff_member_id
    )

    await audit_service.record_audit(
        session,
        action="purchase_order.approved",
        entity_type="purchase_order",
        entity_id=order.id,
        after_data={
            "status": order.status,
            "approved_by": str(user.staff_member_id),
            "total_amount": str(order.total_amount),
        },
    )

    await session.commit()

    body = await purchase_order_service.order_detail_payload(session, order)
    return DataResponse(data=PurchaseOrderDetail(**body))


@router.post(
    "/purchase-orders/{order_id}/cancel",
    response_model=DataResponse[PurchaseOrderDetail],
    dependencies=[Depends(_approve_orders), Depends(require_csrf)],
)
async def cancel_purchase_order(
    session: SessionDep,
    user: CurrentUser,
    order_id: uuid.UUID,
) -> DataResponse[PurchaseOrderDetail]:
    """Cancel a purchase order.

    Cancelling is an **approval act**, so it takes the approval
    permission: the person who raised the order is not the person who
    decides it does not go ahead.
    """
    order = await purchase_order_service.get_purchase_order(session, order_id)

    before = {"status": order.status}

    await purchase_order_service.cancel_purchase_order(
        session, order, cancelled_by=user.staff_member_id
    )

    await audit_service.record_audit(
        session,
        action="purchase_order.cancelled",
        entity_type="purchase_order",
        entity_id=order.id,
        before_data=before,
        after_data={"status": order.status},
    )

    await session.commit()

    body = await purchase_order_service.order_detail_payload(session, order)
    return DataResponse(data=PurchaseOrderDetail(**body))


# --- goods receipts ----------------------------------------------------------


@router.get(
    "/goods-receipts",
    response_model=list[GoodsReceiptSummary],
    dependencies=[Depends(_view_purchases)],
)
async def list_goods_receipts(
    session: SessionDep,
    user: CurrentUser,
    supplier_id: Annotated[uuid.UUID | None, Query()] = None,
    purchase_order_id: Annotated[uuid.UUID | None, Query()] = None,
    purchase_id: Annotated[uuid.UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[GoodsReceiptSummary]:
    """The goods receipts, newest first.

    Each row carries **three distinct numbers** — its own `grn_number`,
    the `po_number` of the order it settles and the `purchase_number` of
    the purchase it settles. They are never conflated (defect #13).
    """
    rows, _total = await goods_receipt_service.list_goods_receipts(
        session,
        supplier_id=supplier_id,
        purchase_order_id=purchase_order_id,
        purchase_id=purchase_id,
        status=status,
        page=page,
        page_size=page_size,
    )
    return [GoodsReceiptSummary(**row) for row in rows]


@router.post(
    "/goods-receipts",
    response_model=DataResponse[GoodsReceiptDetail],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_create_orders), Depends(require_csrf)],
)
async def create_goods_receipt(
    session: SessionDep,
    user: CurrentUser,
    payload: GoodsReceiptCreate,
) -> DataResponse[GoodsReceiptDetail]:
    """Create a draft goods receipt.

    Creating the receipt does **not** create the batches. Nothing enters
    stock until `POST /goods-receipts/{id}/post`.
    """
    receipt = await goods_receipt_service.create_goods_receipt(
        session,
        supplier_id=payload.supplier_id,
        purchase_order_id=payload.purchase_order_id,
        purchase_id=payload.purchase_id,
        receipt_date=payload.receipt_date,
        notes=payload.notes,
        items=[
            goods_receipt_service.LineInput(
                medicine_id=item.medicine_id,
                quantity=item.quantity,
                unit_price=item.unit_price,
                batch_number=item.batch_number,
                expiry_date=item.expiry_date,
                unit_id=item.unit_id,
                rejection_quantity=item.rejection_quantity,
                purchase_item_id=item.purchase_item_id,
                notes=item.notes,
            )
            for item in payload.items
        ],
        created_by=user.staff_member_id,
    )

    await audit_service.record_audit(
        session,
        action="goods_receipt.created",
        entity_type="goods_receipt",
        entity_id=receipt.id,
        after_data={
            "grn_number": receipt.grn_number,
            "supplier_id": str(receipt.supplier_id),
            "purchase_order_id": (
                str(receipt.purchase_order_id) if receipt.purchase_order_id else None
            ),
            "purchase_id": str(receipt.purchase_id) if receipt.purchase_id else None,
            "item_count": len(payload.items),
        },
    )

    await session.commit()

    body = await goods_receipt_service.receipt_detail_payload(session, receipt)
    return DataResponse(data=GoodsReceiptDetail(**body))


@router.get(
    "/goods-receipts/{receipt_id}",
    response_model=DataResponse[GoodsReceiptDetail],
    dependencies=[Depends(_view_purchases)],
)
async def get_goods_receipt(
    session: SessionDep,
    user: CurrentUser,
    receipt_id: uuid.UUID,
) -> DataResponse[GoodsReceiptDetail]:
    """One goods receipt, with its lines."""
    receipt = await goods_receipt_service.get_goods_receipt(session, receipt_id)
    body = await goods_receipt_service.receipt_detail_payload(session, receipt)
    return DataResponse(data=GoodsReceiptDetail(**body))


@router.post(
    "/goods-receipts/{receipt_id}/post",
    response_model=DataResponse[GoodsReceiptDetail],
    dependencies=[Depends(_create_orders), Depends(require_csrf)],
)
async def post_goods_receipt(
    session: SessionDep,
    user: CurrentUser,
    receipt_id: uuid.UUID,
) -> DataResponse[GoodsReceiptDetail]:
    """Post a goods receipt — the moment the batches are created.

    The receipt, the batches, the stock levels and the stock movements
    are written in **one** transaction. A duplicate batch number aborts
    the whole posting, and zero rows remain.
    """
    receipt = await goods_receipt_service.get_goods_receipt(session, receipt_id)

    await goods_receipt_service.post_goods_receipt(
        session, receipt, posted_by=user.staff_member_id
    )

    await audit_service.record_audit(
        session,
        action="goods_receipt.posted",
        entity_type="goods_receipt",
        entity_id=receipt.id,
        after_data={
            "grn_number": receipt.grn_number,
            "status": receipt.status,
            "total_quantity": str(receipt.total_quantity),
            "total_value": str(receipt.total_value),
            "posted_by": str(user.staff_member_id),
        },
    )

    await session.commit()

    body = await goods_receipt_service.receipt_detail_payload(session, receipt)
    return DataResponse(data=GoodsReceiptDetail(**body))


# --- purchases ---------------------------------------------------------------


@router.get(
    "/purchases",
    response_model=list[PurchaseSummary],
    dependencies=[Depends(_view_purchases)],
)
async def list_purchases(
    session: SessionDep,
    user: CurrentUser,
    supplier_id: Annotated[uuid.UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    payment_status: Annotated[str | None, Query()] = None,
    goods_receipt_status: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[PurchaseSummary]:
    """The purchases, newest first.

    The list can be filtered on **either** status axis, because they are
    independent: a purchase may be fully paid and half received (F-45).
    """
    rows, _total = await purchase_service.list_purchases(
        session,
        supplier_id=supplier_id,
        status=status,
        payment_status=payment_status,
        goods_receipt_status=goods_receipt_status,
        page=page,
        page_size=page_size,
    )
    return [PurchaseSummary(**row) for row in rows]


@router.post(
    "/purchases",
    response_model=DataResponse[PurchaseDetail],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_create_orders), Depends(require_csrf)],
)
async def create_purchase(
    response: Response,
    session: SessionDep,
    user: CurrentUser,
    payload: PurchaseCreate,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DataResponse[PurchaseDetail]:
    """Create a draft purchase.

    The total is **computed from the lines** — a client-sent
    `total_amount` or `paid_amount` is ignored, and the request DTO does
    not even carry those fields.

    A repeat of the same `Idempotency-Key` returns the **original**
    purchase with `200`, not a second one.
    """
    key = _require_idempotency_key(idempotency_key)

    purchase, already_created = await purchase_service.create_purchase(
        session,
        supplier_id=payload.supplier_id,
        purchase_order_id=payload.purchase_order_id,
        purchase_date=payload.purchase_date,
        notes=payload.notes,
        items=[
            purchase_service.LineInput(
                medicine_id=item.medicine_id,
                quantity=item.quantity,
                unit_price=item.unit_price,
                unit_id=item.unit_id,
                batch_number=item.batch_number,
                expiry_date=item.expiry_date,
                notes=item.notes,
            )
            for item in payload.items
        ],
        created_by=user.staff_member_id,
        idempotency_key=key,
    )

    if already_created:
        response.status_code = status.HTTP_200_OK
        body = await purchase_service.purchase_detail_payload(session, purchase)
        return DataResponse(data=PurchaseDetail(**body))

    await audit_service.record_audit(
        session,
        action="purchase.created",
        entity_type="purchase",
        entity_id=purchase.id,
        after_data={
            "purchase_number": purchase.purchase_number,
            "supplier_id": str(purchase.supplier_id),
            "status": purchase.status,
            "total_amount": str(purchase.total_amount),
            "item_count": len(payload.items),
        },
    )

    await session.commit()

    body = await purchase_service.purchase_detail_payload(session, purchase)
    return DataResponse(data=PurchaseDetail(**body))


@router.get(
    "/purchases/{purchase_id}",
    response_model=DataResponse[PurchaseDetail],
    dependencies=[Depends(_view_purchases)],
)
async def get_purchase(
    session: SessionDep,
    user: CurrentUser,
    purchase_id: uuid.UUID,
) -> DataResponse[PurchaseDetail]:
    """One purchase, with its lines."""
    purchase = await purchase_service.get_purchase(session, purchase_id)
    body = await purchase_service.purchase_detail_payload(session, purchase)
    return DataResponse(data=PurchaseDetail(**body))


@router.patch(
    "/purchases/{purchase_id}",
    response_model=DataResponse[PurchaseDetail],
    dependencies=[Depends(_create_orders), Depends(require_csrf)],
)
async def update_purchase(
    session: SessionDep,
    user: CurrentUser,
    purchase_id: uuid.UUID,
    payload: PurchaseUpdate,
) -> DataResponse[PurchaseDetail]:
    """Change a purchase.

    Legal **only** while it is a draft. A posted purchase is an invoice
    the supplier has issued; the correction is a purchase return.
    """
    purchase = await purchase_service.get_purchase(session, purchase_id)

    before = {
        "status": purchase.status,
        "total_amount": str(purchase.total_amount),
    }

    await purchase_service.update_purchase(
        session,
        purchase,
        purchase_date=payload.purchase_date,
        notes=payload.notes,
        items=(
            [
                purchase_service.LineInput(
                    medicine_id=item.medicine_id,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    unit_id=item.unit_id,
                    batch_number=item.batch_number,
                    expiry_date=item.expiry_date,
                    notes=item.notes,
                )
                for item in payload.items
            ]
            if payload.items is not None
            else None
        ),
    )

    await audit_service.record_audit(
        session,
        action="purchase.updated",
        entity_type="purchase",
        entity_id=purchase.id,
        before_data=before,
        after_data={
            "status": purchase.status,
            "total_amount": str(purchase.total_amount),
        },
    )

    await session.commit()

    body = await purchase_service.purchase_detail_payload(session, purchase)
    return DataResponse(data=PurchaseDetail(**body))


@router.post(
    "/purchases/{purchase_id}/post",
    response_model=DataResponse[PurchaseDetail],
    dependencies=[Depends(_create_orders), Depends(require_csrf)],
)
async def post_purchase(
    session: SessionDep,
    user: CurrentUser,
    purchase_id: uuid.UUID,
    payload: PurchasePostRequest,
) -> DataResponse[PurchaseDetail]:
    """Post a purchase — freeze the money and apply the payments.

    The totals are recomputed from the lines; the `payment_status` is
    recomputed from `paid_amount` against `total_amount`. Neither is
    accepted from a client.

    The **`goods_receipt_status` is untouched** by this write: it is
    driven by the goods receipts, and never by the purchase's own state.
    That is what makes a fully-paid, half-received purchase expressible
    (F-45).
    """
    purchase = await purchase_service.get_purchase(session, purchase_id)

    before = {
        "status": purchase.status,
        "payment_status": purchase.payment_status,
        "goods_receipt_status": purchase.goods_receipt_status,
        "paid_amount": str(purchase.paid_amount),
    }

    await purchase_service.post_purchase(
        session,
        purchase,
        payments=[
            purchase_service.PaymentInput(
                payment_method_id=payment.payment_method_id,
                amount=payment.amount,
                reference_number=payment.reference_number,
                notes=payment.notes,
            )
            for payment in payload.payments
        ],
    )

    await audit_service.record_audit(
        session,
        action="purchase.posted",
        entity_type="purchase",
        entity_id=purchase.id,
        before_data=before,
        after_data={
            "status": purchase.status,
            "payment_status": purchase.payment_status,
            "goods_receipt_status": purchase.goods_receipt_status,
            "paid_amount": str(purchase.paid_amount),
            "balance_due": str(purchase.balance_due),
            "total_amount": str(purchase.total_amount),
        },
    )

    await session.commit()

    body = await purchase_service.purchase_detail_payload(session, purchase)
    return DataResponse(data=PurchaseDetail(**body))


# --- purchase returns --------------------------------------------------------


@router.get(
    "/purchase-returns",
    response_model=list[PurchaseReturnSummary],
    dependencies=[Depends(_process_returns)],
)
async def list_purchase_returns(
    session: SessionDep,
    user: CurrentUser,
    purchase_id: Annotated[uuid.UUID | None, Query()] = None,
    supplier_id: Annotated[uuid.UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[PurchaseReturnSummary]:
    """The purchase returns, newest first."""
    rows, _total = await purchase_return_service.list_purchase_returns(
        session,
        purchase_id=purchase_id,
        supplier_id=supplier_id,
        status=status,
        page=page,
        page_size=page_size,
    )
    return [PurchaseReturnSummary(**row) for row in rows]


@router.post(
    "/purchase-returns",
    response_model=DataResponse[PurchaseReturnDetail],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_process_returns), Depends(require_csrf)],
)
async def create_purchase_return(
    response: Response,
    session: SessionDep,
    user: CurrentUser,
    payload: PurchaseReturnCreate,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DataResponse[PurchaseReturnDetail]:
    """Raise a **pending** purchase return.

    Nothing is credited and no stock moves. The return is a request; the
    approval is what makes it real.

    A repeat of the same `Idempotency-Key` returns the **original**
    return with `200`, not a second one.
    """
    key = _require_idempotency_key(idempotency_key)

    row, already_created = await purchase_return_service.create_purchase_return(
        session,
        purchase_id=payload.purchase_id,
        supplier_id=payload.supplier_id,
        reason_code=payload.reason_code,
        return_date=payload.return_date,
        reason_note=payload.notes,
        items=[
            purchase_return_service.LineInput(
                medicine_id=item.medicine_id,
                batch_id=item.batch_id,
                quantity=item.quantity,
                unit_price=item.unit_price,
                unit_id=item.unit_id,
                disposition=item.disposition,
                restock_quantity=item.restock_quantity,
                notes=item.notes,
            )
            for item in payload.items
        ],
        created_by=user.staff_member_id,
        idempotency_key=key,
    )

    if already_created:
        response.status_code = status.HTTP_200_OK
        body = await purchase_return_service.return_detail_payload(session, row)
        return DataResponse(data=PurchaseReturnDetail(**body))

    await audit_service.record_audit(
        session,
        action="purchase_return.created",
        entity_type="purchase_return",
        entity_id=row.id,
        after_data={
            "return_number": row.return_number,
            "purchase_id": str(row.purchase_id),
            "status": row.status,
            "reason_code": row.reason_code,
            "total_amount": str(row.total_amount),
        },
    )

    await session.commit()

    body = await purchase_return_service.return_detail_payload(session, row)
    return DataResponse(data=PurchaseReturnDetail(**body))


@router.get(
    "/purchase-returns/{return_id}",
    response_model=DataResponse[PurchaseReturnDetail],
    dependencies=[Depends(_process_returns)],
)
async def get_purchase_return(
    session: SessionDep,
    user: CurrentUser,
    return_id: uuid.UUID,
) -> DataResponse[PurchaseReturnDetail]:
    """One purchase return, with its lines."""
    row = await purchase_return_service.get_purchase_return(session, return_id)
    body = await purchase_return_service.return_detail_payload(session, row)
    return DataResponse(data=PurchaseReturnDetail(**body))


@router.post(
    "/purchase-returns/{return_id}/approve",
    response_model=DataResponse[PurchaseReturnDetail],
    dependencies=[Depends(_process_returns), Depends(require_csrf)],
)
async def approve_purchase_return(
    session: SessionDep,
    user: CurrentUser,
    return_id: uuid.UUID,
) -> DataResponse[PurchaseReturnDetail]:
    """Approve a pending purchase return — restock and credit together.

    The credit is issued and the stock moves in the **same**
    transaction, so a return is never half-approved.
    """
    row = await purchase_return_service.get_purchase_return(session, return_id)

    before = {"status": row.status}

    await purchase_return_service.approve_purchase_return(
        session, row, approved_by=user.staff_member_id
    )

    await audit_service.record_audit(
        session,
        action="purchase_return.approved",
        entity_type="purchase_return",
        entity_id=row.id,
        before_data=before,
        after_data={
            "status": row.status,
            "approved_by": str(user.staff_member_id),
            "credit_issued_at": (
                row.credit_issued_at.isoformat() if row.credit_issued_at else None
            ),
            "total_amount": str(row.total_amount),
        },
    )

    await session.commit()

    body = await purchase_return_service.return_detail_payload(session, row)
    return DataResponse(data=PurchaseReturnDetail(**body))


@router.post(
    "/purchase-returns/{return_id}/reject",
    response_model=DataResponse[PurchaseReturnDetail],
    dependencies=[Depends(_approve_orders), Depends(require_csrf)],
)
async def reject_purchase_return(
    session: SessionDep,
    user: CurrentUser,
    return_id: uuid.UUID,
    payload: PurchaseReturnRejectRequest,
) -> DataResponse[PurchaseReturnDetail]:
    """Reject a pending purchase return.

    Rejecting is an **approval act**, so it takes the approval
    permission: the person who raised the return is not the person who
    decides it does not go ahead.

    No movement is written and **no credit is issued**.
    """
    row = await purchase_return_service.get_purchase_return(session, return_id)

    before = {"status": row.status}

    await purchase_return_service.reject_purchase_return(
        session,
        row,
        rejected_by=user.staff_member_id,
        rejection_reason=payload.reason,
    )

    await audit_service.record_audit(
        session,
        action="purchase_return.rejected",
        entity_type="purchase_return",
        entity_id=row.id,
        before_data=before,
        after_data={
            "status": row.status,
            "rejected_by": str(user.staff_member_id),
            "reason": payload.reason,
        },
    )

    await session.commit()

    body = await purchase_return_service.return_detail_payload(session, row)
    return DataResponse(data=PurchaseReturnDetail(**body))
