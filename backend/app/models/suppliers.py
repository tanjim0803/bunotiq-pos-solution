"""`suppliers` — the trading partners the pharmacy buys from.

A supplier is reference data, not a transaction. It carries the terms the
business deals on — net payment days, credit limit — and the licence that
proves it may sell the regulated goods it sells.

There is **no DELETE endpoint**. A supplier that has been used is retired
with `is_active = false`, which keeps its history readable: the purchase
orders, goods receipts and returns that name it must still resolve to
something meaningful. The soft-delete column exists for the same reason
`customers` has one.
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
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class Supplier(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "suppliers"

    __table_args__ = (
        CheckConstraint("payment_terms_days >= 0", name="payment_terms_days"),
        CheckConstraint("credit_limit >= 0", name="credit_limit"),
        # A retired supplier releases its code, so a new supplier may take
        # it once the old record is gone.
        Index(
            "uq_suppliers_one_code",
            "supplier_code",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_suppliers_name", "name"),
        Index("ix_suppliers_is_active", "is_active"),
    )

    #: `SUP-{NNNN}`. Server-minted — the client never sends one.
    supplier_code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    legal_name: Mapped[str | None] = mapped_column(String(200))
    contact_person: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text)
    license_number: Mapped[str | None] = mapped_column(String(100))

    #: Net payment days — how long the pharmacy may take to pay.
    payment_terms_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    #: Maximum outstanding payable to this supplier.
    credit_limit: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
