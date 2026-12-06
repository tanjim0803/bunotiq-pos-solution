"""`customer_groups` — the customer segments and their discount rules.

Two discounts live here, and they are not the same thing:

- `discount_percent` is the **automatic** group discount. It is a customer
  benefit, applied by the system at line level **before tax**, capped by
  `max_discount_percent`. Every role that can sell may apply it — it is not
  a privilege (DEC-6).
- `max_discount_percent` is the **ceiling**. A cashier may not exceed it;
  a manager may, up to a configured maximum that is **unset until the pilot
  pharmacy sets it** (DEC-6).

`credit_limit` is a fallback ceiling. The customer's **outstanding balance**
is what actually bounds a credit tender (DEC-4).
"""

from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Index,
    Numeric,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class CustomerGroup(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "customer_groups"

    __table_args__ = (
        CheckConstraint(
            "discount_percent >= 0 AND discount_percent <= 100",
            name="discount_percent",
        ),
        CheckConstraint(
            "max_discount_percent >= 0 AND max_discount_percent <= 100",
            name="max_discount_percent",
        ),
        CheckConstraint(
            "max_discount_percent >= discount_percent",
            name="max_covers_discount",
        ),
        CheckConstraint("credit_limit >= 0", name="credit_limit"),
        Index("uq_customer_groups_one_code", "code", unique=True),
        Index("ix_customer_groups_name", "name"),
        # Exactly one group may be the default for new customers.
        Index(
            "uq_customer_groups_one_default",
            "is_default",
            unique=True,
            postgresql_where=text("is_default"),
        ),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)

    #: The automatic discount applied at line level, before tax.
    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(7, 4), nullable=False, server_default="0"
    )
    #: The ceiling a cashier may not exceed.
    max_discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(7, 4), nullable=False, server_default="0"
    )
    credit_limit: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
