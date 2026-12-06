"""The goods receipt — the moment stock physically arrives.

**Posting a GRN creates the batches.** That is the single most important
invariant in the Purchasing group, and it is enforced in one transaction:
the receipt, the `medicine_batches` rows, the `stock_levels` rows and the
`stock_movements` rows are written together, or none of them are. A
half-received receipt is not a receipt.

The rules that follow from that:

- **`expiry_date` is required and must be in the future.** A batch with no
  expiry has nothing for FEFO to order by, and receiving an already-expired
  pack is a data-entry error, not a stock event.

- **The rejected quantity enters no stock and writes no movement.** Those
  packs never existed on the shelf, so recording a movement for them would
  make the ledger lie.

- **A duplicate `(medicine, supplier, batch_number)` is refused** with
  `409 batch.duplicate`. The unique constraint already exists on the table;
  this check turns it into a readable answer instead of a 500.

- **`received_quantity` is recomputed from the posted receipts**, never
  accepted from a client. A receipt is what moves stock, so a receipt is
  what moves this number.

- **The PO's `in_transit` and `received` states are derived**, never
  hand-set. `in_transit` is a physical state, and the only event that
  proves goods moved is a receipt being posted.

- **The GRN carries three distinct numbers** and never conflates them:
  `grn_number` is its own, `po_number` resolves from `purchase_order_id`
  and `purchase_number` resolves from `purchase_id`. The frontend's "PO #"
  column once showed a `PUR-` value — keeping the columns apart makes
  that bug impossible to repeat.
"""

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.goods_receipt_items import GoodsReceiptItem
from app.models.goods_receipts import (
    GRN_STATUS_DRAFT,
    GRN_STATUS_POSTED,
    GoodsReceipt,
)
from app.models.medicine_batches import (
    STATUS_ACTIVE,
    MedicineBatch,
)
from app.models.medicines import Medicine
from app.models.purchase_order_items import PurchaseOrderItem
from app.models.purchase_orders import (
    PO_STATUS_APPROVED,
    PO_STATUS_IN_TRANSIT,
    PO_STATUS_RECEIVED,
    PurchaseOrder,
)
from app.models.stock_levels import StockLevel
from app.models.stock_movements import (
    MOVEMENT_PURCHASE_RECEIPT,
    REFERENCE_GOODS_RECEIPT,
    StockMovement,
)
from app.models.units import Unit
from app.services import (
    number_sequence_service,
    pricing_service,
    purchase_order_service,
    supplier_service,
)

#: The number sequence for `GRN-{YYYY}-{NNNN}`.
GOODS_RECEIPT_SEQUENCE_KEY = "goods_receipt"


@dataclass(frozen=True)
class LineInput:
    """One line of a goods receipt, as the client sent it."""

    medicine_id: uuid.UUID
    quantity: Any
    unit_price: Any
    batch_number: str
    expiry_date: date
    unit_id: uuid.UUID | None = None
    rejection_quantity: Any = None
    purchase_item_id: uuid.UUID | None = None
    manufacture_date: date | None = None
    notes: str | None = None


# --- helpers -----------------------------------------------------------------


def _parse_quantity(value: Any, field: str) -> Decimal:
    """A quantity from a request field. A quantity must be positive."""
    parsed = purchase_order_service._parse_quantity(value, field)
    return parsed


def _parse_money(value: Any, field: str) -> Decimal:
    """A money amount from a request field."""
    return purchase_order_service._parse_money(value, field)


async def _get_receipt(
    session: AsyncSession,
    receipt_id: uuid.UUID,
    *,
    for_update: bool = False,
) -> GoodsReceipt:
    """One goods receipt, or `404 purchase.not_found`.

    `for_update` takes a row lock, which is what makes two terminals
    posting against the same receipt safe.
    """
    query = select(GoodsReceipt).where(GoodsReceipt.id == receipt_id)
    if for_update:
        query = query.with_for_update()

    receipt = (await session.execute(query)).scalar_one_or_none()
    if receipt is None:
        raise ApiError(
            "purchase.not_found",
            "That goods receipt does not exist.",
            params={"goods_receipt_id": str(receipt_id)},
        )
    return receipt


async def _get_order(
    session: AsyncSession, order_id: uuid.UUID, *, for_update: bool = False
) -> PurchaseOrder:
    """One purchase order, or `404 purchase.not_found`."""
    return await purchase_order_service._get_order(
        session, order_id, for_update=for_update
    )


async def _get_medicine(session: AsyncSession, medicine_id: uuid.UUID) -> Medicine:
    """One medicine, or `404 medicine.not_found`."""
    return await purchase_order_service._get_medicine(session, medicine_id)


async def _get_unit(session: AsyncSession, unit_id: uuid.UUID) -> Unit:
    """One unit, or `404 unit_conversion.missing`."""
    return await purchase_order_service._get_unit(session, unit_id)


async def _default_location_id(session: AsyncSession) -> uuid.UUID:
    """The location goods are received into."""
    return await purchase_order_service._default_location_id(session)


async def _existing_batch(
    session: AsyncSession,
    *,
    medicine_id: uuid.UUID,
    supplier_id: uuid.UUID,
    batch_number: str,
) -> MedicineBatch | None:
    """The batch that already carries this number for this supplier.

    A batch number is unique per `(medicine, supplier)`, never globally —
    two suppliers may both ship a batch called "B-2214".
    """
    return (
        await session.execute(
            select(MedicineBatch).where(
                MedicineBatch.medicine_id == medicine_id,
                MedicineBatch.supplier_id == supplier_id,
                MedicineBatch.batch_number == batch_number,
            )
        )
    ).scalar_one_or_none()


def _net_quantity(quantity: Decimal, rejection: Decimal) -> Decimal:
    """The quantity that actually enters stock.

    The rejected quantity is what the supplier refused on arrival. Those
    packs never reached the shelf, so they enter no stock and write no
    movement.
    """
    return pricing_service.quantity(quantity - rejection)


# --- the receipt -------------------------------------------------------------


async def list_goods_receipts(
    session: AsyncSession,
    *,
    supplier_id: uuid.UUID | None = None,
    purchase_order_id: uuid.UUID | None = None,
    purchase_id: uuid.UUID | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The goods receipts, newest first."""
    query = select(GoodsReceipt)

    if supplier_id is not None:
        query = query.where(GoodsReceipt.supplier_id == supplier_id)
    if purchase_order_id is not None:
        query = query.where(GoodsReceipt.purchase_order_id == purchase_order_id)
    if purchase_id is not None:
        query = query.where(GoodsReceipt.purchase_id == purchase_id)
    if status:
        query = query.where(GoodsReceipt.status == status)

    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )

    result = await session.execute(
        query.order_by(GoodsReceipt.created_at.desc(), GoodsReceipt.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    receipts = list(result.scalars().all())

    payloads = [
        await _receipt_payload(session, receipt, supplier_name=None, item_count=None)
        for receipt in receipts
    ]
    return payloads, int(total or 0)


async def _receipt_payload(
    session: AsyncSession,
    receipt: GoodsReceipt,
    *,
    supplier_name: str | None,
    item_count: int | None,
) -> dict[str, Any]:
    """One goods receipt, as the API returns it.

    The three numbers are resolved separately and never conflated:
    `grn_number` is the receipt's own, `po_number` comes from the order
    and `purchase_number` comes from the purchase.
    """
    if supplier_name is None:
        supplier = await supplier_service.get_supplier(session, receipt.supplier_id)
        supplier_name = supplier.name

    if item_count is None:
        item_count = int(
            await session.scalar(
                select(func.count())
                .select_from(GoodsReceiptItem)
                .where(GoodsReceiptItem.goods_receipt_id == receipt.id)
            )
            or 0
        )

    po_number: str | None = None
    if receipt.purchase_order_id is not None:
        po_number = await session.scalar(
            select(PurchaseOrder.po_number).where(
                PurchaseOrder.id == receipt.purchase_order_id
            )
        )

    purchase_number: str | None = None
    if receipt.purchase_id is not None:
        from app.models.purchases import Purchase

        purchase_number = await session.scalar(
            select(Purchase.purchase_number).where(Purchase.id == receipt.purchase_id)
        )

    return {
        "id": receipt.id,
        "grn_number": receipt.grn_number,
        "supplier_id": receipt.supplier_id,
        "supplier_name": supplier_name,
        "status": receipt.status,
        "receipt_date": receipt.receipt_date,
        "purchase_order_id": receipt.purchase_order_id,
        "purchase_id": receipt.purchase_id,
        "po_number": po_number,
        "purchase_number": purchase_number,
        "total_amount": pricing_service.money_str(receipt.total_value),
        "item_count": item_count,
        "posted_at": receipt.posted_at.isoformat() if receipt.posted_at else None,
        "posted_by": receipt.posted_by,
        "created_at": receipt.created_at.isoformat(),
        "updated_at": receipt.updated_at.isoformat(),
    }


async def get_goods_receipt(
    session: AsyncSession, receipt_id: uuid.UUID
) -> GoodsReceipt:
    """One goods receipt, or `404 purchase.not_found`."""
    return await _get_receipt(session, receipt_id)


async def receipt_detail_payload(
    session: AsyncSession, receipt: GoodsReceipt
) -> dict[str, Any]:
    """One goods receipt, in full, with its lines."""
    payload = await _receipt_payload(
        session, receipt, supplier_name=None, item_count=None
    )

    items = list(
        (
            await session.execute(
                select(GoodsReceiptItem)
                .where(GoodsReceiptItem.goods_receipt_id == receipt.id)
                .order_by(GoodsReceiptItem.created_at, GoodsReceiptItem.id)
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
            "notes": receipt.notes,
            "items": [
                {
                    "id": item.id,
                    "medicine_id": item.medicine_id,
                    "medicine_name": names.get(item.medicine_id, ""),
                    "quantity": pricing_service.quantity_str(item.quantity),
                    "rejection_quantity": pricing_service.quantity_str(
                        item.rejection_quantity
                    ),
                    "net_quantity": pricing_service.quantity_str(
                        _net_quantity(item.quantity, item.rejection_quantity)
                    ),
                    "unit_price": pricing_service.money_str(item.unit_cost),
                    "line_total": pricing_service.money_str(
                        item.unit_cost
                        * _net_quantity(item.quantity, item.rejection_quantity)
                    ),
                    "batch_number": item.batch_number,
                    "expiry_date": item.expiry_date,
                    "manufactured_batch_id": item.manufactured_batch_id,
                    "purchase_item_id": item.purchase_item_id,
                    "notes": item.notes,
                }
                for item in items
            ],
        }
    )
    return payload


async def create_goods_receipt(
    session: AsyncSession,
    *,
    supplier_id: uuid.UUID,
    purchase_order_id: uuid.UUID | None,
    purchase_id: uuid.UUID | None,
    receipt_date: date | None,
    notes: str | None,
    items: list[LineInput],
    created_by: uuid.UUID,
) -> GoodsReceipt:
    """Create a draft goods receipt.

    Creating the receipt does **not** create the batches. Nothing enters
    stock until the receipt is posted — a draft is a note that goods are
    expected, and the batches appear when the goods are counted in.
    """
    supplier = await supplier_service.get_active_supplier(session, supplier_id)

    business_date_value = receipt_date or purchase_order_service.business_date()

    location_id = await _default_location_id(session)

    order: PurchaseOrder | None = None
    if purchase_order_id is not None:
        order = await _get_order(session, purchase_order_id)
        if order.supplier_id != supplier.id:
            raise ApiError(
                "validation.failed",
                "That purchase order belongs to a different supplier.",
                params={"field": "purchase_order_id"},
            )

    if purchase_id is not None:
        from app.models.purchases import (
            PURCHASE_STATUS_CANCELLED,
            PURCHASE_STATUS_DRAFT,
            Purchase,
        )

        purchase = (
            await session.execute(select(Purchase).where(Purchase.id == purchase_id))
        ).scalar_one_or_none()
        if purchase is None:
            raise ApiError(
                "purchase.not_found",
                "That purchase does not exist.",
                params={"purchase_id": str(purchase_id)},
            )
        if purchase.status in (PURCHASE_STATUS_DRAFT, PURCHASE_STATUS_CANCELLED):
            raise ApiError(
                "purchase.not_posted",
                "That purchase has not been posted yet.",
                params={"purchase_id": str(purchase_id)},
            )
        if purchase.supplier_id != supplier.id:
            raise ApiError(
                "validation.failed",
                "That purchase belongs to a different supplier.",
                params={"field": "purchase_id"},
            )

    prepared = await _prepare_lines(session, items, business_date_value)

    grn_number = await number_sequence_service.next_number(
        session, GOODS_RECEIPT_SEQUENCE_KEY
    )

    receipt = GoodsReceipt(
        grn_number=grn_number,
        supplier_id=supplier.id,
        purchase_order_id=purchase_order_id,
        purchase_id=purchase_id,
        location_id=location_id,
        status=GRN_STATUS_DRAFT,
        receipt_date=business_date_value,
        total_quantity=pricing_service.quantity(
            sum((line["quantity"] for line in prepared), Decimal("0"))
        ),
        total_value=pricing_service.money(
            sum((line["line_total"] for line in prepared), Decimal("0"))
        ),
        notes=notes,
        created_by=created_by,
    )
    session.add(receipt)
    await session.flush()
    await session.refresh(receipt)

    for line in prepared:
        session.add(
            GoodsReceiptItem(
                goods_receipt_id=receipt.id,
                medicine_id=line["medicine_id"],
                purchase_item_id=line["purchase_item_id"],
                batch_number=line["batch_number"],
                manufacture_date=line["manufacture_date"],
                expiry_date=line["expiry_date"],
                quantity=line["quantity"],
                unit_id=line["unit_id"],
                unit_cost=line["unit_cost"],
                selling_price=line["selling_price"],
                mrp=line["mrp"],
                rejection_quantity=line["rejection_quantity"],
                notes=line["notes"],
            )
        )

    await session.flush()
    return receipt


async def _prepare_lines(
    session: AsyncSession,
    items: list[LineInput],
    business_date_value: date,
) -> list[dict[str, Any]]:
    """Price and validate the lines of a goods receipt.

    The expiry is checked here, at the point the goods are described, so a
    pack that has already expired is refused before anything is written.
    """
    prepared: list[dict[str, Any]] = []
    today = business_date_value

    for sort_order, item in enumerate(items):
        medicine = await _get_medicine(session, item.medicine_id)

        unit_id = item.unit_id if item.unit_id is not None else medicine.base_unit_id
        await _get_unit(session, unit_id)

        quantity = _parse_quantity(item.quantity, "quantity")
        rejection = pricing_service.quantity(
            _parse_money(item.rejection_quantity or "0", "rejection_quantity")
        )
        if rejection < 0:
            raise ApiError(
                "validation.failed",
                "The rejection_quantity cannot be negative.",
                params={"field": "rejection_quantity"},
            )
        if rejection > quantity:
            raise ApiError(
                "validation.failed",
                "The rejection_quantity cannot exceed the quantity.",
                params={"field": "rejection_quantity"},
            )

        net = _net_quantity(quantity, rejection)
        if net <= 0:
            raise ApiError(
                "validation.failed",
                "A goods receipt line must have a net quantity above zero.",
                params={"field": "quantity"},
            )

        if item.expiry_date <= today:
            raise ApiError(
                "validation.failed",
                "The expiry_date must be in the future.",
                params={
                    "field": "expiry_date",
                    "expiry_date": item.expiry_date.isoformat(),
                    "today": today.isoformat(),
                },
            )

        if (
            item.manufacture_date is not None
            and item.expiry_date <= item.manufacture_date
        ):
            raise ApiError(
                "validation.failed",
                "The expiry_date must be after the manufacture_date.",
                params={"field": "expiry_date"},
            )

        unit_cost = _parse_money(item.unit_price, "unit_price")

        prepared.append(
            {
                "medicine_id": medicine.id,
                "purchase_item_id": item.purchase_item_id,
                "batch_number": item.batch_number.strip(),
                "manufacture_date": item.manufacture_date,
                "expiry_date": item.expiry_date,
                "quantity": quantity,
                "rejection_quantity": rejection,
                "net_quantity": net,
                "unit_id": unit_id,
                "unit_cost": unit_cost,
                "selling_price": pricing_service.money(medicine.default_selling_price),
                "mrp": pricing_service.money(medicine.default_mrp),
                "line_total": pricing_service.money(unit_cost * net),
                "notes": item.notes,
                "sort_order": sort_order,
            }
        )

    return prepared


async def post_goods_receipt(
    session: AsyncSession,
    receipt: GoodsReceipt,
    *,
    posted_by: uuid.UUID,
    purchase_id: uuid.UUID | None = None,
) -> GoodsReceipt:
    """Post a goods receipt — the moment the batches are created.

    Everything below happens in **one** transaction, and the caller
    commits it:

    1. The receipt is locked and must still be a draft.
    2. The order it settles, if any, must be approved; the purchase it
       settles, if any, must be posted.
    3. Per line: the batch is created, the stock level is created, the
       stock movement is written, and the line is linked back to its
       batch.
    4. The order's `received_quantity` is recomputed from the posted
       receipts, and the order's status follows from it.
    5. The purchase's `goods_receipt_status` is recomputed.
    6. The receipt is marked posted.

    A duplicate batch number aborts the whole thing: the unique
    constraint on `medicine_batches` fires, and because the transaction is
    rolled back, **zero** rows remain.
    """
    receipt = await _get_receipt(session, receipt.id, for_update=True)

    if receipt.status != GRN_STATUS_DRAFT:
        raise ApiError(
            "purchase.not_posted",
            "Only a draft goods receipt can be posted.",
            params={
                "goods_receipt_id": str(receipt.id),
                "current_status": receipt.status,
            },
        )

    order: PurchaseOrder | None = None
    if receipt.purchase_order_id is not None:
        order = await _get_order(session, receipt.purchase_order_id, for_update=True)
        if order.status not in (PO_STATUS_APPROVED, PO_STATUS_IN_TRANSIT):
            raise ApiError(
                "purchase.approval_required",
                "That purchase order must be approved before goods are received.",
                params={
                    "purchase_order_id": str(order.id),
                    "current_status": order.status,
                },
            )

    target_purchase_id = purchase_id or receipt.purchase_id
    purchase = None
    if target_purchase_id is not None:
        from app.models.purchases import PURCHASE_STATUS_DRAFT, Purchase

        purchase = (
            await session.execute(
                select(Purchase)
                .where(Purchase.id == target_purchase_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if purchase is None:
            raise ApiError(
                "purchase.not_found",
                "That purchase does not exist.",
                params={"purchase_id": str(target_purchase_id)},
            )
        if purchase.status == PURCHASE_STATUS_DRAFT:
            raise ApiError(
                "purchase.not_posted",
                "That purchase has not been posted yet.",
                params={"purchase_id": str(purchase.id)},
            )

    items = list(
        (
            await session.execute(
                select(GoodsReceiptItem)
                .where(GoodsReceiptItem.goods_receipt_id == receipt.id)
                .order_by(GoodsReceiptItem.created_at, GoodsReceiptItem.id)
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )

    if not items:
        raise ApiError(
            "validation.failed",
            "A goods receipt needs at least one line.",
            params={"field": "items"},
        )

    total_quantity = pricing_service.quantity(Decimal("0"))
    total_value = pricing_service.money(Decimal("0"))

    for item in items:
        medicine = await _get_medicine(session, item.medicine_id)

        duplicate = await _existing_batch(
            session,
            medicine_id=item.medicine_id,
            supplier_id=receipt.supplier_id,
            batch_number=item.batch_number,
        )
        if duplicate is not None:
            raise ApiError(
                "batch.duplicate",
                "That batch number already exists for this medicine and supplier.",
                params={
                    "medicine_id": str(item.medicine_id),
                    "supplier_id": str(receipt.supplier_id),
                    "batch_number": item.batch_number,
                },
            )

        net = _net_quantity(item.quantity, item.rejection_quantity)

        batch = MedicineBatch(
            medicine_id=medicine.id,
            supplier_id=receipt.supplier_id,
            manufacturer_id=medicine.manufacturer_id,
            batch_number=item.batch_number,
            manufacture_date=item.manufacture_date,
            expiry_date=item.expiry_date,
            status=STATUS_ACTIVE,
            unit_cost=item.unit_cost,
            selling_price=item.selling_price,
            mrp=item.mrp,
            purchase_id=target_purchase_id,
            goods_receipt_item_id=item.id,
            notes=item.notes,
            is_active=True,
            created_by=posted_by,
        )
        session.add(batch)
        await session.flush()
        await session.refresh(batch)

        # The link that proves the posting created the batch (ACC-13).
        item.manufactured_batch_id = batch.id

        level = StockLevel(
            batch_id=batch.id,
            location_id=receipt.location_id,
            quantity_on_hand=net,
            quantity_reserved=pricing_service.quantity(None),
            quantity_available=net,
            version=1,
        )
        session.add(level)
        await session.flush()

        movement = StockMovement(
            movement_type=MOVEMENT_PURCHASE_RECEIPT,
            batch_id=batch.id,
            location_id=receipt.location_id,
            quantity_delta=net,
            quantity_before=pricing_service.quantity(None),
            quantity_after=net,
            unit_cost_snapshot=item.unit_cost,
            reference_type=REFERENCE_GOODS_RECEIPT,
            reference_id=receipt.id,
            reference_number=receipt.grn_number,
            occurred_at=purchase_order_service.now(),
            actor_id=posted_by,
            idempotency_key=f"grn:{receipt.id}:{item.id}",
            notes=None,
        )
        session.add(movement)
        await session.flush()

        level.last_movement_id = movement.id

        total_quantity = pricing_service.quantity(total_quantity + net)
        total_value = pricing_service.money(total_value + item.unit_cost * net)

    receipt.total_quantity = total_quantity
    receipt.total_value = total_value
    receipt.status = GRN_STATUS_POSTED
    receipt.posted_at = purchase_order_service.now()
    receipt.posted_by = posted_by

    await session.flush()
    await session.refresh(receipt)

    # --- the order's received state, recomputed from the receipts -------
    if order is not None:
        await _apply_received_to_order(session, order, receipt)

    # --- the purchase's receipt axis -------------------------------------
    if purchase is not None:
        await _apply_receipt_status_to_purchase(session, purchase)

    return receipt


async def _apply_received_to_order(
    session: AsyncSession,
    order: PurchaseOrder,
    receipt: GoodsReceipt,
) -> None:
    """Recompute the order's `received_quantity` from the posted receipts.

    The quantity is **never** taken from the client: it is the sum of the
    net quantities of every **posted** goods receipt against this order,
    matched by medicine. Over-receipt is refused, and the order's status
    follows from the recomputed figures.

    Matching by medicine is deliberate. A receipt line may point at a
    purchase line (`goods_receipt_items.purchase_item_id`), but a receipt
    raised straight against an order has no purchase line to point at —
    the order line is what the ordered quantity lives on, and the
    medicine is what both sides agree on.
    """
    order_items = list(
        (
            await session.execute(
                select(PurchaseOrderItem)
                .where(PurchaseOrderItem.purchase_order_id == order.id)
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )

    if not order_items:
        return

    received_by_medicine = await _received_by_medicine(
        session, GoodsReceipt.purchase_order_id == order.id
    )

    for order_item in order_items:
        total_received = received_by_medicine.get(order_item.medicine_id, Decimal("0"))
        if total_received > order_item.quantity:
            raise ApiError(
                "purchase.receipt_exceeds_ordered",
                "The goods received exceed the quantity ordered.",
                params={
                    "purchase_order_item_id": str(order_item.id),
                    "ordered_quantity": pricing_service.quantity_str(
                        order_item.quantity
                    ),
                    "received_quantity": pricing_service.quantity_str(total_received),
                },
            )

    for order_item in order_items:
        order_item.received_quantity = pricing_service.quantity(
            received_by_medicine.get(order_item.medicine_id, Decimal("0"))
        )

    await session.flush()

    fully_received = all(
        item.received_quantity >= item.quantity for item in order_items
    )
    if fully_received:
        order.status = PO_STATUS_RECEIVED
    elif order.status in (PO_STATUS_APPROVED, PO_STATUS_IN_TRANSIT):
        order.status = PO_STATUS_IN_TRANSIT

    await session.flush()
    await session.refresh(order)


async def _received_by_medicine(
    session: AsyncSession,
    receipt_filter: Any,
) -> dict[uuid.UUID, Decimal]:
    """The net quantity received, per medicine, from the posted receipts.

    Only **posted** receipts count — a draft receipt has moved nothing.
    The rejected quantity is excluded, because those packs never reached
    the shelf.
    """
    posted_ids = list(
        (
            await session.execute(
                select(GoodsReceipt.id).where(
                    receipt_filter,
                    GoodsReceipt.status == GRN_STATUS_POSTED,
                )
            )
        )
        .scalars()
        .all()
    )
    if not posted_ids:
        return {}

    lines = list(
        (
            await session.execute(
                select(GoodsReceiptItem).where(
                    GoodsReceiptItem.goods_receipt_id.in_(posted_ids)
                )
            )
        )
        .scalars()
        .all()
    )

    received: dict[uuid.UUID, Decimal] = {}
    for line in lines:
        net = _net_quantity(line.quantity, line.rejection_quantity)
        received[line.medicine_id] = pricing_service.quantity(
            received.get(line.medicine_id, Decimal("0")) + net
        )
    return received


async def _apply_receipt_status_to_purchase(
    session: AsyncSession, purchase: Any
) -> None:
    """Recompute the purchase's received quantities and receipt status.

    This is the **independent** axis of F-45: it is driven by the goods
    receipts posted against the purchase, and never by the purchase's own
    state. A fully-paid, half-received purchase is
    `payment_status='paid'` and `goods_receipt_status='partial'` — and
    that combination must remain expressible.
    """
    from app.models.purchase_items import PurchaseItem
    from app.models.purchases import (
        GOODS_RECEIPT_STATUS_PARTIAL,
        GOODS_RECEIPT_STATUS_RECEIVED,
    )

    purchase_items = list(
        (
            await session.execute(
                select(PurchaseItem).where(PurchaseItem.purchase_id == purchase.id)
            )
        )
        .scalars()
        .all()
    )

    if not purchase_items:
        return

    received_by_medicine = await _received_by_medicine(
        session, GoodsReceipt.purchase_id == purchase.id
    )

    for item in purchase_items:
        item.received_quantity = pricing_service.quantity(
            received_by_medicine.get(item.medicine_id, Decimal("0"))
        )

    await session.flush()

    fully_received = all(
        item.received_quantity >= item.quantity for item in purchase_items
    )
    anything_received = any(item.received_quantity > 0 for item in purchase_items)

    if fully_received:
        purchase.goods_receipt_status = GOODS_RECEIPT_STATUS_RECEIVED
    elif anything_received:
        purchase.goods_receipt_status = GOODS_RECEIPT_STATUS_PARTIAL

    await session.flush()
    await session.refresh(purchase)


async def cancel_goods_receipt(
    session: AsyncSession, receipt: GoodsReceipt
) -> GoodsReceipt:
    """Cancel a draft goods receipt.

    Only a draft can be cancelled — a posted receipt has moved stock, and
    the correction for that is a purchase return, not a cancellation.
    """
    if receipt.status != GRN_STATUS_DRAFT:
        raise ApiError(
            "validation.failed",
            "Only a draft goods receipt can be cancelled.",
            params={
                "field": "status",
                "current_status": receipt.status,
            },
        )

    receipt.status = "cancelled"
    await session.flush()
    await session.refresh(receipt)
    return receipt


__all__ = [
    "GOODS_RECEIPT_SEQUENCE_KEY",
    "LineInput",
    "cancel_goods_receipt",
    "create_goods_receipt",
    "get_goods_receipt",
    "list_goods_receipts",
    "post_goods_receipt",
    "receipt_detail_payload",
]
