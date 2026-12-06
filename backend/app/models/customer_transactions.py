"""`customer_transactions` — the customer ledger.

Append-only. Every movement of a customer's balance is one row: a debit when
they owe more, a credit when they pay or something is returned.

`balance_after` is written on every row, so the history reconstructs without
reference to the projection — the same discipline `stock_movements` follows.

The **customer** ledger uses the `CTX-` series. The `TXN-` series belongs to
the **financial** ledger, and reusing one for the other was a defect
(spec §16 gap 12).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

#: The transaction vocabulary (data-dictionary §8.3).
TRANSACTION_SALE = "sale"
TRANSACTION_SALE_RETURN = "sale_return"
TRANSACTION_PAYMENT = "payment"
TRANSACTION_CREDIT_ADJUSTMENT = "credit_adjustment"
TRANSACTION_OPENING_BALANCE = "opening_balance"
TRANSACTION_WRITEOFF = "writeoff"

#: The reference vocabulary — what document caused the entry.
REFERENCE_SALE = "sale"
REFERENCE_SALE_RETURN = "sale_return"
REFERENCE_PAYMENT = "payment"
REFERENCE_MANUAL = "manual"


class CustomerTransaction(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "customer_transactions"

    __table_args__ = (
        CheckConstraint(
            "debit_amount >= 0 AND credit_amount >= 0", name="non_negative"
        ),
        # An entry must move something. A zero-and-zero row is noise.
        CheckConstraint(
            "NOT (debit_amount = 0 AND credit_amount = 0)",
            name="not_empty",
        ),
        Index(
            "uq_customer_transactions_transaction_number",
            "transaction_number",
            unique=True,
        ),
        Index(
            "ix_customer_transactions_customer_id_occurred_at",
            "customer_id",
            "occurred_at",
        ),
        Index(
            "ix_customer_transactions_reference_type_reference_id",
            "reference_type",
            "reference_id",
        ),
        Index("ix_customer_transactions_transaction_type", "transaction_type"),
    )

    transaction_number: Mapped[str] = mapped_column(String(30), nullable=False)

    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), nullable=False
    )
    transaction_type: Mapped[str] = mapped_column(String(30), nullable=False)

    debit_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    credit_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    balance_after: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    reference_type: Mapped[str] = mapped_column(String(30), nullable=False)
    reference_id: Mapped[str | None] = mapped_column(String(36))
    reference_number: Mapped[str | None] = mapped_column(String(30))

    business_date: Mapped[date] = mapped_column(Date, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
