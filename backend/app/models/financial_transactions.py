"""`financial_transactions` — the financial ledger.

This is a **traceable register over** the source records, not a replacement
for them. A sale is still the authority on the sale's own money; the
financial ledger is the unified view the reports read, and every row says
which document it came from.

That is why `source_type` and `source_id` are the load-bearing columns: the
ledger row is a *pointer* to the document that carries the real figures.
Deleting the ledger would not lose the money — the sale is still there —
but losing the ledger would lose the ability to answer "what came in, and
from what".

The **financial** ledger uses the `TXN-` series. The **customer** ledger
uses `CTX-`, and reusing one series for the other was a defect
(spec §16 gap 12).

`direction` is `in` or `out`, and the amount is **unsigned**: the direction
says which way the money went, so the sign and the direction can never
disagree the way a signed amount and a direction column can.
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

#: The transaction-type vocabulary (data-dictionary §11.6).
TRANSACTION_SALE = "sale"
TRANSACTION_SALE_RETURN = "sale_return"
TRANSACTION_PURCHASE = "purchase"
TRANSACTION_PURCHASE_RETURN = "purchase_return"
TRANSACTION_EXPENSE = "expense"
TRANSACTION_INCOME = "income"
TRANSACTION_PAYMENT = "payment"
TRANSACTION_REFUND = "refund"
TRANSACTION_CREDIT = "credit"
TRANSACTION_ADJUSTMENT = "adjustment"

FINANCIAL_TRANSACTION_TYPES: tuple[str, ...] = (
    TRANSACTION_SALE,
    TRANSACTION_SALE_RETURN,
    TRANSACTION_PURCHASE,
    TRANSACTION_PURCHASE_RETURN,
    TRANSACTION_EXPENSE,
    TRANSACTION_INCOME,
    TRANSACTION_PAYMENT,
    TRANSACTION_REFUND,
    TRANSACTION_CREDIT,
    TRANSACTION_ADJUSTMENT,
)

#: The direction vocabulary.
DIRECTION_IN = "in"
DIRECTION_OUT = "out"

FINANCIAL_DIRECTIONS: tuple[str, ...] = (DIRECTION_IN, DIRECTION_OUT)

#: The source vocabulary — which kind of document the row came from.
SOURCE_SALE = "sale"
SOURCE_PURCHASE = "purchase"
SOURCE_EXPENSE = "expense"
SOURCE_INCOME = "income"
SOURCE_CUSTOMER_TRANSACTION = "customer_transaction"
SOURCE_CASH_MOVEMENT = "cash_movement"

FINANCIAL_SOURCE_TYPES: tuple[str, ...] = (
    SOURCE_SALE,
    SOURCE_PURCHASE,
    SOURCE_EXPENSE,
    SOURCE_INCOME,
    SOURCE_CUSTOMER_TRANSACTION,
    SOURCE_CASH_MOVEMENT,
)

#: The party vocabulary — who the money moved to or from.
PARTY_CUSTOMER = "customer"
PARTY_SUPPLIER = "supplier"
PARTY_CASH_REGISTER = "cash_register"
PARTY_NONE = "none"

FINANCIAL_PARTY_TYPES: tuple[str, ...] = (
    PARTY_CUSTOMER,
    PARTY_SUPPLIER,
    PARTY_CASH_REGISTER,
    PARTY_NONE,
)


class FinancialTransaction(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "financial_transactions"

    __table_args__ = (
        CheckConstraint("direction IN ('in','out')", name="direction"),
        CheckConstraint("amount <> 0", name="amount"),
        Index(
            "uq_financial_transactions_transaction_code",
            "transaction_code",
            unique=True,
        ),
        Index(
            "ix_financial_transactions_source_type_source_id",
            "source_type",
            "source_id",
        ),
        Index(
            "ix_financial_transactions_transaction_type_transaction_date",
            "transaction_type",
            "transaction_date",
        ),
        Index("ix_financial_transactions_transaction_date", "transaction_date"),
        Index(
            "ix_financial_transactions_party_type_party_id", "party_type", "party_id"
        ),
    )

    #: Server-minted from `number_sequences` (`TXN-{YYYY}-{NNNN}`). The
    #: cross-module join key.
    transaction_code: Mapped[str] = mapped_column(String(30), nullable=False)
    transaction_type: Mapped[str] = mapped_column(String(30), nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    #: The business date the money moved on.
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency_code: Mapped[str] = mapped_column(
        CHAR(3), nullable=False, server_default="BDT"
    )

    #: Which kind of document the row came from.
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    #: The document's id — the pointer back to the authority.
    source_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    #: The document's number, for display.
    source_number: Mapped[str | None] = mapped_column(String(30))

    party_type: Mapped[str | None] = mapped_column(String(20))
    party_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True))

    payment_method_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("payment_methods.id", ondelete="SET NULL"), nullable=True
    )
    cash_register_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cash_register_sessions.id", ondelete="SET NULL"), nullable=True
    )

    description: Mapped[str | None] = mapped_column(String(250))
