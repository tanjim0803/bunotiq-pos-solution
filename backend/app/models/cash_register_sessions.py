"""`cash_register_sessions` — one drawer session.

A session runs from the opening float to the counted close. It carries the
expected cash and the variance, so a manager can see what the drawer should
have held against what it did hold.

**One open session per register.** A second open attempt on the same
register is `409 register.session_already_open` (DEC-15).

`expected_cash` and `variance_amount` are written by the close, which is
Phase 7. The Phase 4 checkout writes the session's running totals.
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
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The session vocabulary (data-dictionary §11.2).
STATUS_OPEN = "open"
STATUS_CLOSED = "closed"
STATUS_REVIEWED = "reviewed"


class CashRegisterSession(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "cash_register_sessions"

    __table_args__ = (
        CheckConstraint(
            "status IN ('open','closed','reviewed')",
            name="status",
        ),
        CheckConstraint("opening_float >= 0", name="opening_float"),
        Index("ix_cash_register_sessions_cash_register_id", "cash_register_id"),
        Index("ix_cash_register_sessions_status", "status"),
        Index("ix_cash_register_sessions_opened_at", "opened_at"),
    )

    cash_register_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cash_registers.id", ondelete="CASCADE"), nullable=False
    )
    opened_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
    closed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="open"
    )

    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    opening_float: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    closing_counted: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    expected_cash: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    variance_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    variance_note: Mapped[str | None] = mapped_column(Text)

    total_sales_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    total_cash_in: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    total_cash_out: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
