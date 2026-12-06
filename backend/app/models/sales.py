"""`sales` — the posted invoice.

**Money is never edited.** A posted sale is immutable; a correction is a
sale return or a void with a reversing movement. Every line and payment
carries a snapshot of what was shown to the customer, so a later price
change never rewrites history (ACC-9).

`payment_status` is **derived** from `SUM(sale_payments.amount)`. It is
stored for query performance and recomputed on every payment write, never
accepted from a client (data-dictionary §9.1).

Three things guard against a duplicate sale, and they are separate on
purpose:

- `idempotency_key` — the checkout key, generated **once per logical
  operation** and reused on every retry.
- `local_sale_id` — the offline client's UUID. The primary duplicate guard
  for a sale that was created offline and replayed.
- `sale_number` — the server-minted invoice number, unique by definition.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The sale vocabulary (data-dictionary §9.1).
STATUS_PENDING = "pending"
STATUS_POSTED = "posted"
STATUS_PARTIALLY_RETURNED = "partially_returned"
STATUS_RETURNED = "returned"
STATUS_VOIDED = "voided"

SALE_STATUSES = (
    STATUS_PENDING,
    STATUS_POSTED,
    STATUS_PARTIALLY_RETURNED,
    STATUS_RETURNED,
    STATUS_VOIDED,
)

#: The payment-status vocabulary.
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

#: The source vocabulary.
SOURCE_ONLINE = "online"
SOURCE_OFFLINE = "offline"

SOURCES = (SOURCE_ONLINE, SOURCE_OFFLINE)


class Sale(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "sales"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','posted','partially_returned','returned','voided')",
            name="status",
        ),
        CheckConstraint(
            "payment_status IN ('unpaid','partial','paid','refunded')",
            name="payment_status",
        ),
        CheckConstraint("source IN ('online','offline')", name="source"),
        CheckConstraint("grand_total >= 0", name="grand_total"),
        CheckConstraint("paid_amount >= 0", name="paid_amount"),
        Index("uq_sales_sale_number", "sale_number", unique=True),
        # A partial unique index, so that many rows may leave the key NULL
        # while the one that sets it stays unique.
        Index(
            "uq_sales_one_local_sale_id",
            "local_sale_id",
            unique=True,
            postgresql_where=text("local_sale_id IS NOT NULL"),
        ),
        Index(
            "uq_sales_one_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
        Index("ix_sales_customer_id_created_at", "customer_id", "created_at"),
        Index("ix_sales_status_created_at", "status", "created_at"),
        Index("ix_sales_created_by_created_at", "created_by", "created_at"),
        Index("ix_sales_created_at", "created_at"),
    )

    #: Server-minted from `number_sequences`. The client never sends one.
    sale_number: Mapped[str] = mapped_column(String(30), nullable=False)
    #: The offline client's UUID, carried through the sync.
    local_sale_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True))

    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )
    cash_register_session_id: Mapped[str | None] = mapped_column(
        ForeignKey("cash_register_sessions.id", ondelete="SET NULL"), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="pending"
    )
    payment_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="unpaid"
    )
    source: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="online"
    )
    device_id: Mapped[str | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL"), nullable=True
    )
    #: When the client created the sale. NULL for an online sale.
    client_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    #: Sum of line totals before tax and before the invoice discount.
    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    line_discount_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    #: Applied after tax.
    invoice_discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    tax_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    #: The single rounding adjustment.
    rounding_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    grand_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    paid_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    change_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    balance_due: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    currency_code: Mapped[str] = mapped_column(
        CHAR(3), nullable=False, server_default="BDT"
    )

    #: The prescription this sale dispensed against, when it did.
    prescription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("prescriptions.id", ondelete="SET NULL"), nullable=True
    )
    customer_note: Mapped[str | None] = mapped_column(Text)

    idempotency_key: Mapped[str | None] = mapped_column(String(128))

    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    void_reason: Mapped[str | None] = mapped_column(Text)

    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
