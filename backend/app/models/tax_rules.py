"""`tax_rules` — the tax configuration.

Tax resolves from here server-side, and the **rate** is configuration,
never a constant. The POS's old hardcoded `TAX_RATE = 0.1` is gone
(F-33): the browser sends no tax at all, and `pricing_service` reads the
active rule when it prices a sale.

The default rate is provisional pending the pilot pharmacy (DEC-7), so the
seed **creates the table and leaves it empty**. An empty table resolves to
zero tax, which is a valid, tested configuration (database-planning §6).

The rate is stored as a **ratio**: `0.1500` is 15%.
"""

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class TaxRule(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "tax_rules"

    __table_args__ = (
        CheckConstraint("rate >= 0 AND rate <= 1", name="rate"),
        CheckConstraint(
            "tax_type IN ('sales','exempt','purchase')",
            name="tax_type",
        ),
        CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL "
            "OR effective_to >= effective_from",
            name="effective_window",
        ),
        # A deactivated rule releases its code so a new one can reuse it.
        Index(
            "uq_tax_rules_one_code",
            "code",
            unique=True,
            postgresql_where=text("is_active"),
        ),
        Index("ix_tax_rules_is_active_tax_type", "is_active", "tax_type"),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False)
    tax_type: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="sales"
    )
    tax_included_in_price: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    applies_to_medicine_category_id: Mapped[str | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    effective_from: Mapped[date | None] = mapped_column(Date)
    effective_to: Mapped[date | None] = mapped_column(Date)
    created_by: Mapped[Any] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
