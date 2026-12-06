"""`customers` — the people a sale can be attached to.

A sale may have **no customer** (a walk-in) — `customer_id` on `sales` is
nullable for exactly that reason. The POS defaults to the seeded walk-in
customer, but **never creates a row per sale** (F-56).

`current_balance` is **not a column**. It is derived from
`customer_transactions`, never edited (F-58), because a stored balance is a
balance that can drift away from the ledger that produced it.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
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

#: The customer vocabulary (data-dictionary §8.1).
CUSTOMER_TYPE_WALK_IN = "walk_in"
CUSTOMER_TYPE_CUSTOMER = "customer"
CUSTOMER_TYPE_PATIENT = "patient"

CUSTOMER_TYPES = (CUSTOMER_TYPE_WALK_IN, CUSTOMER_TYPE_CUSTOMER, CUSTOMER_TYPE_PATIENT)


class Customer(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "customers"

    __table_args__ = (
        CheckConstraint(
            "customer_type IN ('walk_in','customer','patient')",
            name="customer_type",
        ),
        CheckConstraint("credit_limit >= 0", name="credit_limit"),
        # A soft-deleted customer releases its code, so a new customer may
        # take it once the old record is gone.
        Index(
            "uq_customers_one_code",
            "customer_code",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_customers_name", "name"),
        Index("ix_customers_phone", "phone"),
        Index("ix_customers_customer_group_id", "customer_group_id"),
    )

    customer_code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    customer_type: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="customer"
    )
    customer_group_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("customer_groups.id", ondelete="SET NULL"), nullable=True
    )

    phone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text)
    #: Only recorded when a legal need is documented (DEC-8).
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[str | None] = mapped_column(String(20))

    #: Overrides the group's credit limit when set.
    credit_limit: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    created_by: Mapped[str | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
