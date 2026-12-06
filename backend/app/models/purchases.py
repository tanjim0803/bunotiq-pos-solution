"""`purchases` — the header of a supplier invoice.

Payment status and goods-receipt status are **independent axes**, and the
reason they are two columns rather than one is F-45: *"partial payment with
received goods is a valid combination"*. A purchase may be fully paid and
half received, or half paid and fully received. Collapsing the two into one
status would make at least one of those states unrepresentable.

Neither axis is accepted from a client. `payment_status` is recomputed from
`paid_amount` against `total_amount` on every write; `goods_receipt_status`
is recomputed from the goods receipts posted against this purchase.

`purchase_number` and the PO's `po_number` are different documents and keep
different numbers. The GRN page once showed a `PUR-` value under a "PO #"
header — a label bug the schema makes impossible to repeat by keeping the
two columns apart.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The purchase lifecycle.
PURCHASE_STATUS_DRAFT = "draft"
PURCHASE_STATUS_POSTED = "posted"
PURCHASE_STATUS_PARTIALLY_PAID = "partially_paid"
PURCHASE_STATUS_PAID = "paid"
PURCHASE_STATUS_CANCELLED = "cancelled"

PURCHASE_STATUSES = (
    PURCHASE_STATUS_DRAFT,
    PURCHASE_STATUS_POSTED,
    PURCHASE_STATUS_PARTIALLY_PAID,
    PURCHASE_STATUS_PAID,
    PURCHASE_STATUS_CANCELLED,
)

#: The payment axis.
PAYMENT_STATUS_UNPAID = "unpaid"
PAYMENT_STATUS_PARTIAL = "partial"
PAYMENT_STATUS_PAID = "paid"
PAYMENT_STATUS_REFUNDED = "refunded"

PAYMENT_STATUSES = (
    PAYMENT_STATUS_UNPAID,
    PAYMENT_STATUS_PARTIAL,
    PAYMENT_STATUS_PAID,
    PAYMENT_STATUS_REFUNDED,
)

#: The receipt axis.
GOODS_RECEIPT_STATUS_PENDING = "pending"
GOODS_RECEIPT_STATUS_PARTIAL = "partial"
GOODS_RECEIPT_STATUS_RECEIVED = "received"

GOODS_RECEIPT_STATUSES = (
    GOODS_RECEIPT_STATUS_PENDING,
    GOODS_RECEIPT_STATUS_PARTIAL,
    GOODS_RECEIPT_STATUS_RECEIVED,
)


class Purchase(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "purchases"

    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','posted','partially_paid','paid','cancelled')",
            name="status",
        ),
        CheckConstraint(
            "payment_status IN ('unpaid','partial','paid','refunded')",
            name="payment_status",
        ),
        CheckConstraint(
            "goods_receipt_status IN ('pending','partial','received')",
            name="goods_receipt_status",
        ),
        CheckConstraint("total_amount >= 0", name="total_amount"),
        CheckConstraint("balance_due >= 0", name="balance_due"),
        CheckConstraint("paid_amount >= 0", name="paid_amount"),
        CheckConstraint("subtotal >= 0", name="subtotal"),
        CheckConstraint("tax_total >= 0", name="tax_total"),
        CheckConstraint("discount_total >= 0", name="discount_total"),
        Index("uq_purchases_purchase_number", "purchase_number", unique=True),
        Index(
            "uq_purchases_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
        Index("ix_purchases_supplier_id", "supplier_id"),
        Index("ix_purchases_status", "status"),
        Index("ix_purchases_payment_status", "payment_status"),
        Index("ix_purchases_created_at", "created_at"),
    )

    #: `PUR-{YYYY}-{NNNN}`. Server-minted.
    purchase_number: Mapped[str] = mapped_column(String(30), nullable=False)
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False
    )
    #: The PO this purchase settles, when it settles one.
    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=PURCHASE_STATUS_DRAFT
    )
    payment_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=PAYMENT_STATUS_UNPAID
    )
    goods_receipt_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=GOODS_RECEIPT_STATUS_PENDING
    )

    #: The supplier's own invoice number.
    invoice_number: Mapped[str | None] = mapped_column(String(60))
    invoice_date: Mapped[date | None] = mapped_column(Date)
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency_code: Mapped[str] = mapped_column(
        CHAR(3), nullable=False, server_default="BDT"
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    discount_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    tax_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    rounding_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    paid_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    balance_due: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    notes: Mapped[str | None] = mapped_column(Text)
    idempotency_key: Mapped[str | None] = mapped_column(String(128))

    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
