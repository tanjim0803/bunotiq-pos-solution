"""`sale_payments` — the tenders taken against a sale.

Change is computed **server-side** from `sum(payments) - grand_total`; the
client never says how much change to give.

Store credit is a supported tender, bounded by the customer's outstanding
balance (DEC-4). Overpayment beyond change follows an explicit policy and is
**never silently absorbed** — the amount either becomes change or is
rejected.

`idempotency_key` lives in its own namespace, separate from `sales`'s: a
checkout key and a payment key are different operations and must not
collide (api-contracts §1.6).
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

#: The payment vocabulary (data-dictionary §9.3).
STATUS_CAPTURED = "captured"
STATUS_PENDING = "pending"
STATUS_FAILED = "failed"
STATUS_REVERSED = "reversed"

PAYMENT_STATUSES = (STATUS_CAPTURED, STATUS_PENDING, STATUS_FAILED, STATUS_REVERSED)


class SalePayment(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "sale_payments"

    __table_args__ = (
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint("applied_amount >= 0", name="applied_amount"),
        CheckConstraint(
            "status IN ('captured','pending','failed','reversed')",
            name="status",
        ),
        Index("ix_sale_payments_sale_id", "sale_id"),
        Index("ix_sale_payments_payment_method_id", "payment_method_id"),
        Index("ix_sale_payments_status", "status"),
        Index(
            "uq_sale_payments_one_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    sale_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"), nullable=False
    )
    payment_method_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_methods.id", ondelete="RESTRICT"), nullable=False
    )

    #: The amount tendered. May exceed the total — that excess is change.
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    #: The amount applied to the sale. `amount` minus `change_amount`.
    applied_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    #: The change attributable to this tender.
    change_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    reference_number: Mapped[str | None] = mapped_column(String(120))
    is_store_credit: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    #: The portion paid from the customer's store credit.
    credit_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="captured"
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
