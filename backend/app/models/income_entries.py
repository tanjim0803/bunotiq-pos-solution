"""`income_entries` — money the shop received outside the till.

A **sale** is not an income entry: the sale's own document and the financial
ledger already carry it. An income entry is the other money — a service
fee, a refund received back from a supplier, a cash injection from the
owner.

`source` is a **controlled vocabulary** of four values, and the reports
group by it. The Income page's "Other" tile is **documented as** `Refunds +
Other` (F-67) — that is the intended definition, not an accident of the
layout.

Like an expense, an income entry is written once and its `status` moves;
its amount is never edited.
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
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The source vocabulary (data-dictionary §11.5).
SOURCE_SALES = "sales"
SOURCE_SERVICES = "services"
SOURCE_REFUNDS = "refunds"
SOURCE_OTHER = "other"

INCOME_SOURCES: tuple[str, ...] = (
    SOURCE_SALES,
    SOURCE_SERVICES,
    SOURCE_REFUNDS,
    SOURCE_OTHER,
)

#: The status vocabulary.
STATUS_DRAFT = "draft"
STATUS_POSTED = "posted"
STATUS_CANCELLED = "cancelled"

INCOME_STATUSES: tuple[str, ...] = (STATUS_DRAFT, STATUS_POSTED, STATUS_CANCELLED)


class IncomeEntry(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "income_entries"

    __table_args__ = (
        CheckConstraint(
            "source IN ('sales','services','refunds','other')",
            name="source",
        ),
        CheckConstraint(
            "status IN ('draft','posted','cancelled')",
            name="status",
        ),
        CheckConstraint("amount > 0", name="amount"),
        Index("uq_income_entries_income_number", "income_number", unique=True),
        Index("ix_income_entries_source_income_date", "source", "income_date"),
        Index("ix_income_entries_income_date", "income_date"),
        # A retried write must not record the income twice.
        Index(
            "uq_income_entries_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    #: Server-minted from `number_sequences` (`INC-{YYYY}-{NNNN}`).
    income_number: Mapped[str] = mapped_column(String(30), nullable=False)
    #: The business date the money came in on.
    income_date: Mapped[date] = mapped_column(Date, nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(String(250), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    payment_method_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("payment_methods.id", ondelete="RESTRICT"), nullable=True
    )

    #: The source document. It is a **soft reference**: the document tables
    #: live in several different modules, and the column is the reference
    #: that ties them together.
    reference_type: Mapped[str | None] = mapped_column(String(30))
    reference_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True))

    #: The drawer session it affected, when it was received in cash.
    cash_register_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cash_register_sessions.id", ondelete="SET NULL"), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="posted"
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    notes: Mapped[str | None] = mapped_column(Text)

    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
