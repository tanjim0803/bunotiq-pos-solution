"""`cash_movements` — every movement of money through a drawer.

Append-only. A sale posts one movement **inside the checkout transaction**,
with the description `Sale - {invoice_number}` (F-64). It is not a
follow-up step that can fail separately from the sale it belongs to.

`amount` is **signed** and `direction` says which way it went, so the two
never have to be reconciled against each other.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

#: The movement vocabulary (data-dictionary §11.3).
MOVEMENT_SALE = "sale"
MOVEMENT_SALE_REFUND = "sale_refund"
MOVEMENT_EXPENSE = "expense"
MOVEMENT_WITHDRAWAL = "withdrawal"
MOVEMENT_DEPOSIT = "deposit"
MOVEMENT_OPENING_FLOAT = "opening_float"
MOVEMENT_CLOSING_ADJUSTMENT = "closing_adjustment"

DIRECTION_IN = "in"
DIRECTION_OUT = "out"


class CashMovement(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "cash_movements"

    __table_args__ = (
        CheckConstraint(
            "movement_type IN ('sale','sale_refund','expense','withdrawal',"
            "'deposit','opening_float','closing_adjustment')",
            name="movement_type",
        ),
        CheckConstraint("direction IN ('in','out')", name="direction"),
        CheckConstraint("amount <> 0", name="amount"),
        Index("ix_cash_movements_cash_register_session_id", "cash_register_session_id"),
        Index("ix_cash_movements_movement_type", "movement_type"),
        Index("ix_cash_movements_occurred_at", "occurred_at"),
        Index(
            "ix_cash_movements_reference_type_reference_id",
            "reference_type",
            "reference_id",
        ),
    )

    cash_register_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cash_register_sessions.id", ondelete="CASCADE"), nullable=False
    )
    movement_type: Mapped[str] = mapped_column(String(30), nullable=False)
    #: Signed: positive is into the drawer, negative is out of it.
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    description: Mapped[str] = mapped_column(String(250), nullable=False)

    reference_type: Mapped[str | None] = mapped_column(String(30))
    #: The document that moved the money — a sale, an expense or an income
    #: entry. Every one of those has a UUID primary key, so this is a UUID
    #: column and not a string that merely happens to hold one.
    reference_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True))
    reference_number: Mapped[str | None] = mapped_column(String(30))

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    balance_after: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_by: Mapped[str | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
