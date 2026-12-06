"""`expenses` — money the shop spent.

An expense is a **document**, not a correction: it is written once and its
`status` moves from `draft` to `posted` to `cancelled`. It is never edited
into a different amount, because a ledger that can be rewritten is not a
ledger.

A **cash** expense also writes a `cash_movements` row of type `expense`,
inside the same transaction — a cash movement that is not recorded against
the drawer is cash the owner cannot reconcile (F-66).

`category` is a **controlled vocabulary**, not free text: the seven values
are the ones the reports group by, so a typo would split the rent category
in two.

`tax_amount` is the tax **paid** on the expense, and it feeds the tax
report. It is never recomputed from a rate — what the shop actually paid
is what the ledger says.
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The category vocabulary (data-dictionary §11.4).
CATEGORY_RENT = "rent"
CATEGORY_UTILITIES = "utilities"
CATEGORY_SALARY = "salary"
CATEGORY_TRANSPORT = "transport"
CATEGORY_MAINTENANCE = "maintenance"
CATEGORY_SUPPLIES = "supplies"
CATEGORY_OTHER = "other"

EXPENSE_CATEGORIES: tuple[str, ...] = (
    CATEGORY_RENT,
    CATEGORY_UTILITIES,
    CATEGORY_SALARY,
    CATEGORY_TRANSPORT,
    CATEGORY_MAINTENANCE,
    CATEGORY_SUPPLIES,
    CATEGORY_OTHER,
)

#: The status vocabulary.
STATUS_DRAFT = "draft"
STATUS_POSTED = "posted"
STATUS_CANCELLED = "cancelled"

EXPENSE_STATUSES: tuple[str, ...] = (STATUS_DRAFT, STATUS_POSTED, STATUS_CANCELLED)


class Expense(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "expenses"

    __table_args__ = (
        CheckConstraint(
            "category IN ('rent','utilities','salary','transport',"
            "'maintenance','supplies','other')",
            name="category",
        ),
        CheckConstraint(
            "status IN ('draft','posted','cancelled')",
            name="status",
        ),
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint("tax_amount >= 0", name="tax_amount"),
        Index("uq_expenses_expense_number", "expense_number", unique=True),
        Index("ix_expenses_category_expense_date", "category", "expense_date"),
        Index("ix_expenses_expense_date", "expense_date"),
        # A retried write must not record the expense twice.
        Index(
            "uq_expenses_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    #: Server-minted from `number_sequences` (`EXP-{YYYY}-{NNNN}`).
    expense_number: Mapped[str] = mapped_column(String(30), nullable=False)
    #: The business date the money went out on.
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str] = mapped_column(String(250), nullable=False)

    payment_method_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_methods.id", ondelete="RESTRICT"), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    #: The tax paid on the expense. Zero is the normal case.
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    vendor_name: Mapped[str | None] = mapped_column(String(200))
    receipt_number: Mapped[str | None] = mapped_column(String(60))

    #: The drawer session it affected, when it was paid in cash.
    cash_register_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cash_register_sessions.id", ondelete="SET NULL"), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="posted"
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    #: Why the expense was cancelled, when it was.
    notes: Mapped[str | None] = mapped_column(Text)

    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
