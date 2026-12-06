"""`sale_items` — the lines of a sale.

Every line names a **batch**. There is no "no batch" sale: `batch_id` is
NOT NULL, because the whole point of a pharmacy POS is that the customer
receives a specific batch with a specific expiry date.

The name, the generic name, the batch number, the expiry date, the
manufacturer, the unit name, the unit cost and the tax rate are all
**snapshots**. A medicine renamed tomorrow does not rewrite yesterday's
receipt (ACC-9).

The generic name snapshot and the dosage form never share a field — the
generic name is the INN name (F-29).
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class SaleItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "sale_items"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("unit_price >= 0", name="unit_price"),
        CheckConstraint(
            "discount_percent >= 0 AND discount_percent <= 100",
            name="discount_percent",
        ),
        CheckConstraint(
            "tax_rate_snapshot >= 0 AND tax_rate_snapshot <= 1",
            name="tax_rate_snapshot",
        ),
        Index("ix_sale_items_sale_id", "sale_id"),
        Index("ix_sale_items_medicine_id", "medicine_id"),
        Index("ix_sale_items_batch_id", "batch_id"),
    )

    sale_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"), nullable=False
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )
    #: Every sale line names the batch it was taken from.
    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicine_batches.id", ondelete="RESTRICT"), nullable=False
    )

    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )

    #: The price the cashier was shown.
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    #: The cost at sale time. The COGS basis.
    unit_cost_snapshot: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(7, 4), nullable=False, server_default="0"
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    tax_rule_id: Mapped[str | None] = mapped_column(
        ForeignKey("tax_rules.id", ondelete="SET NULL"), nullable=True
    )
    #: The rate applied. A later change to the rule never alters this line.
    tax_rate_snapshot: Mapped[Decimal] = mapped_column(
        Numeric(7, 4), nullable=False, server_default="0"
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: quantity x unit_price - discount + tax
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    # --- the snapshots that make the receipt reproducible -------------------
    medicine_name_snapshot: Mapped[str] = mapped_column(String(250), nullable=False)
    generic_name_snapshot: Mapped[str | None] = mapped_column(String(250))
    batch_number_snapshot: Mapped[str] = mapped_column(String(80), nullable=False)
    expiry_date_snapshot: Mapped[date] = mapped_column(Date, nullable=False)
    manufacturer_snapshot: Mapped[str | None] = mapped_column(String(200))
    unit_name_snapshot: Mapped[str] = mapped_column(String(80), nullable=False)

    is_prescription_item: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    #: The original position in the cart.
    line_index: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
