"""Supplier, purchase-order, goods-receipt, purchase and return bodies.

This module holds the whole Purchasing group's request and response
shapes, mirroring how `sales.py` holds the Sales group. Every money field
crosses the wire as a **string**, because a JSON number is a float and a
float is never money.

Three rules run through all of it:

- **`supplier_code` is never client-writable.** The server mints it from
  the `supplier` sequence; the client never sends one.
- **No client-sent total is ever trusted.** `total_amount`, `paid_amount`
  and `payment_status` are **absent** from the create and update bodies —
  the server recomputes them from the lines at post time. A field the
  client cannot send cannot be tampered with.
- **The receipted quantity is never client-sent.** `received_quantity` is
  derived from the posted goods receipts, never from a request.
"""

import uuid
from datetime import date
from typing import Any

from pydantic import BaseModel, EmailStr, Field

# --- suppliers ---------------------------------------------------------------


class SupplierSummary(BaseModel):
    """One supplier, as the supplier list shows it."""

    id: uuid.UUID
    supplier_code: str
    name: str
    legal_name: str | None
    contact_person: str | None
    phone: str | None
    email: str | None
    address: str | None
    license_number: str | None
    payment_terms_days: int
    credit_limit: str
    is_active: bool
    created_at: str
    updated_at: str


class SupplierDetail(SupplierSummary):
    """One supplier, in full."""

    deleted_at: str | None


class SupplierCreate(BaseModel):
    """A new supplier.

    `supplier_code` is **absent by design** — the server mints it.
    """

    name: str = Field(min_length=1, max_length=200)
    legal_name: str | None = Field(default=None, max_length=200)
    contact_person: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = None
    license_number: str | None = Field(default=None, max_length=100)
    payment_terms_days: int = Field(default=0, ge=0)
    credit_limit: str = Field(default="0")
    is_active: bool = True


class SupplierUpdate(BaseModel):
    """A change to a supplier. Every field is optional.

    `supplier_code` is **not** here — a code is minted once and never
    changed.
    """

    name: str | None = Field(default=None, min_length=1, max_length=200)
    legal_name: str | None = Field(default=None, max_length=200)
    contact_person: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = None
    license_number: str | None = Field(default=None, max_length=100)
    payment_terms_days: int | None = Field(default=None, ge=0)
    credit_limit: str | None = None
    is_active: bool | None = None


# --- purchase orders ---------------------------------------------------------


class PurchaseOrderLineCreate(BaseModel):
    """One line of a purchase order."""

    medicine_id: uuid.UUID
    quantity: str = Field(min_length=1)
    unit_price: str = Field(min_length=1)
    unit_id: uuid.UUID | None = None
    notes: str | None = None


class PurchaseOrderLineUpdate(BaseModel):
    """A change to one line of a purchase order."""

    quantity: str | None = Field(default=None, min_length=1)
    unit_price: str | None = Field(default=None, min_length=1)
    unit_id: uuid.UUID | None = None
    notes: str | None = None


class PurchaseOrderCreate(BaseModel):
    """A new purchase order.

    The **lines** are the only thing the client sends about money. The
    total is computed from them.
    """

    supplier_id: uuid.UUID
    expected_delivery_date: date | None = None
    notes: str | None = None
    items: list[PurchaseOrderLineCreate] = Field(min_length=1)


class PurchaseOrderUpdate(BaseModel):
    """A change to a purchase order. Every field is optional.

    The lines are **replaced**, not merged: a line the client omits is
    removed. A purchase order is editable only while it is a draft.
    """

    expected_delivery_date: date | None = None
    notes: str | None = None
    items: list[PurchaseOrderLineCreate] | None = None


class PurchaseOrderLineSummary(BaseModel):
    """One line of a purchase order."""

    id: uuid.UUID
    medicine_id: uuid.UUID
    medicine_name: str
    quantity: str
    received_quantity: str
    unit_price: str
    tax_amount: str
    line_total: str
    unit_id: uuid.UUID | None
    notes: str | None


class PurchaseOrderSummary(BaseModel):
    """One purchase order, as the purchase-order list shows it."""

    id: uuid.UUID
    po_number: str
    supplier_id: uuid.UUID
    supplier_name: str
    status: str
    expected_delivery_date: date | None
    subtotal: str
    tax_total: str
    total_amount: str
    item_count: int
    created_by: uuid.UUID | None
    approved_by: uuid.UUID | None
    approved_at: str | None
    created_at: str
    updated_at: str


class PurchaseOrderDetail(PurchaseOrderSummary):
    """One purchase order, in full, with its lines."""

    notes: str | None
    items: list[PurchaseOrderLineSummary]


# --- goods receipts ----------------------------------------------------------


class GoodsReceiptLineCreate(BaseModel):
    """One line of a goods receipt."""

    medicine_id: uuid.UUID
    quantity: str = Field(min_length=1)
    rejection_quantity: str = Field(default="0")
    unit_price: str = Field(min_length=1)
    batch_number: str = Field(min_length=1, max_length=60)
    expiry_date: date
    unit_id: uuid.UUID | None = None
    #: The purchase line this receipt line matches, when it matches one.
    purchase_item_id: uuid.UUID | None = None
    notes: str | None = None


class GoodsReceiptCreate(BaseModel):
    """A new goods receipt.

    A receipt may stand alone, or point at a purchase order, or at a
    purchase. The linkage is **mutually exclusive** — a receipt is posted
    against one of the three, never two.
    """

    supplier_id: uuid.UUID
    purchase_order_id: uuid.UUID | None = None
    purchase_id: uuid.UUID | None = None
    receipt_date: date | None = None
    notes: str | None = None
    items: list[GoodsReceiptLineCreate] = Field(min_length=1)


class GoodsReceiptLineSummary(BaseModel):
    """One line of a goods receipt."""

    id: uuid.UUID
    medicine_id: uuid.UUID
    medicine_name: str
    quantity: str
    rejection_quantity: str
    net_quantity: str
    unit_price: str
    line_total: str
    batch_number: str
    expiry_date: date
    manufactured_batch_id: uuid.UUID | None
    purchase_item_id: uuid.UUID | None
    notes: str | None


class GoodsReceiptSummary(BaseModel):
    """One goods receipt, as the goods-receipt list shows it."""

    id: uuid.UUID
    grn_number: str
    supplier_id: uuid.UUID
    supplier_name: str
    status: str
    receipt_date: date
    #: The purchase order this receipt was posted against, when it was.
    purchase_order_id: uuid.UUID | None
    #: The purchase this receipt was posted against, when it was.
    purchase_id: uuid.UUID | None
    #: The **purchase order's** number. Never conflated with `grn_number`
    #: and never conflated with `purchase_number` (defect #13).
    po_number: str | None
    #: The **purchase's** number. Never conflated with `po_number`.
    purchase_number: str | None
    total_amount: str
    item_count: int
    posted_at: str | None
    posted_by: uuid.UUID | None
    created_at: str
    updated_at: str


class GoodsReceiptDetail(GoodsReceiptSummary):
    """One goods receipt, in full, with its lines."""

    notes: str | None
    items: list[GoodsReceiptLineSummary]


# --- purchases ---------------------------------------------------------------


class PurchaseLineCreate(BaseModel):
    """One line of a purchase.

    The `batch_number` and `expiry_date` are what the supplier
    **declared** on the invoice. The batch that actually enters stock is
    created when the goods receipt is posted — a purchase line is an
    invoice, not a receipt.
    """

    medicine_id: uuid.UUID
    quantity: str = Field(min_length=1)
    unit_price: str = Field(min_length=1)
    unit_id: uuid.UUID | None = None
    batch_number: str | None = Field(default=None, max_length=80)
    expiry_date: date | None = None
    notes: str | None = None


class PurchasePaymentCreate(BaseModel):
    """One payment applied to a purchase at post time.

    A purchase may be settled in part: a `paid_amount` below the total
    leaves a `balance_due` (F-45).
    """

    payment_method_id: uuid.UUID
    amount: str = Field(min_length=1)
    reference_number: str | None = None
    notes: str | None = None


class PurchaseCreate(BaseModel):
    """A new purchase.

    The total is **absent** — the server computes it from the lines. The
    same is true of `paid_amount` and `payment_status`; the payments are
    applied when the purchase is posted, not when it is drafted.
    """

    supplier_id: uuid.UUID
    purchase_order_id: uuid.UUID | None = None
    purchase_date: date | None = None
    notes: str | None = None
    items: list[PurchaseLineCreate] = Field(min_length=1)


class PurchaseUpdate(BaseModel):
    """A change to a purchase. Every field is optional."""

    purchase_date: date | None = None
    notes: str | None = None
    items: list[PurchaseLineCreate] | None = None


class PurchasePostRequest(BaseModel):
    """Post a purchase: apply the payments and freeze the money.

    The payments are optional — a purchase may be posted unpaid and
    settled later. (Settling it later is Phase 7: it needs the finance
    ledger.)
    """

    payments: list[PurchasePaymentCreate] = Field(default_factory=list)
    notes: str | None = None


class PurchaseLineSummary(BaseModel):
    """One line of a purchase."""

    id: uuid.UUID
    medicine_id: uuid.UUID
    medicine_name: str
    quantity: str
    received_quantity: str
    unit_price: str
    tax_amount: str
    line_total: str
    unit_id: uuid.UUID | None
    batch_number: str | None
    expiry_date: date | None
    notes: str | None


class PurchaseSummary(BaseModel):
    """One purchase, as the purchase list shows it."""

    id: uuid.UUID
    purchase_number: str
    supplier_id: uuid.UUID
    supplier_name: str
    purchase_order_id: uuid.UUID | None
    status: str
    purchase_date: date
    subtotal: str
    discount_total: str
    tax_total: str
    total_amount: str
    paid_amount: str
    balance_due: str
    #: The payment axis. Recomputed from `paid_amount` against
    #: `total_amount` — never accepted from a client.
    payment_status: str
    #: The receipt axis. **Independent** of `payment_status`: a purchase
    #: can be fully paid and half received (F-45).
    goods_receipt_status: str
    item_count: int
    posted_at: str | None
    posted_by: uuid.UUID | None
    created_by: uuid.UUID | None
    created_at: str
    updated_at: str


class PurchaseDetail(PurchaseSummary):
    """One purchase, in full, with its lines."""

    notes: str | None
    items: list[PurchaseLineSummary]


# --- purchase returns --------------------------------------------------------


class PurchaseReturnLineCreate(BaseModel):
    """One line of a purchase return."""

    medicine_id: uuid.UUID
    quantity: str = Field(min_length=1)
    unit_price: str = Field(min_length=1)
    #: Where the returned goods go. One of `supplier`, `restock`,
    #: `quarantine` or `dispose`.
    disposition: str = "supplier"
    #: How much of this line goes back on the shelf. Per line, not per
    #: return (DEC-18). Never above `quantity`.
    restock_quantity: str | None = None
    #: The batch being returned. A return is physical goods, not a
    #: quantity — the batch is what names them.
    batch_id: uuid.UUID
    unit_id: uuid.UUID | None = None
    notes: str | None = None


class PurchaseReturnCreate(BaseModel):
    """A new purchase return.

    `reason_code` is one of five: `expired`, `damaged`, `wrong_item`,
    `quality_issue` or `over_stock`.
    """

    purchase_id: uuid.UUID
    supplier_id: uuid.UUID
    reason_code: str = Field(min_length=1, max_length=30)
    return_date: date | None = None
    notes: str | None = None
    items: list[PurchaseReturnLineCreate] = Field(min_length=1)


class PurchaseReturnLineSummary(BaseModel):
    """One line of a purchase return."""

    id: uuid.UUID
    medicine_id: uuid.UUID
    medicine_name: str
    quantity: str
    unit_price: str
    line_total: str
    disposition: str
    restock_quantity: str
    batch_id: uuid.UUID | None
    unit_id: uuid.UUID | None
    notes: str | None


class PurchaseReturnSummary(BaseModel):
    """One purchase return, as the return list shows it."""

    id: uuid.UUID
    return_number: str
    purchase_id: uuid.UUID
    purchase_number: str | None
    supplier_id: uuid.UUID
    supplier_name: str
    status: str
    reason_code: str
    total_amount: str
    item_count: int
    credit_issued_at: str | None
    approved_by: uuid.UUID | None
    approved_at: str | None
    created_by: uuid.UUID | None
    created_at: str
    updated_at: str


class PurchaseReturnDetail(PurchaseReturnSummary):
    """One purchase return, in full, with its lines."""

    return_date: date
    notes: str | None
    rejection_reason: str | None
    items: list[PurchaseReturnLineSummary]


class PurchaseReturnRejectRequest(BaseModel):
    """Reject a purchase return.

    A rejection is an **approval act**, so it takes the approval
    permission — the person who raised the return is not the person who
    decides it. A reason is required: a rejected return with no reason
    is not an audit trail.
    """

    reason: str = Field(min_length=1, max_length=500)


# --- shared ------------------------------------------------------------------


class ActionResult(BaseModel):
    """The outcome of a lifecycle action.

    Used by the endpoints that change a status and nothing else — a
    submit, an approve, a cancel, a post.
    """

    id: uuid.UUID
    status: str
    updated_at: str

    @classmethod
    def of(cls, resource: Any) -> ActionResult:
        """Build the result from a resource carrying an id and a status."""
        return cls(
            id=resource.id,
            status=resource.status,
            updated_at=resource.updated_at.isoformat(),
        )
