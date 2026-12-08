"""`stock_adjustment_items` — the lines of a stock adjustment.

One line per (batch, location) touched. The line records **what the shelf
held before** and **what it holds after**, both recomputed server-side from
the locked `stock_levels` row — they are never accepted from a client.

`quantity` is **signed**: a negative quantity is a decrease, a positive one
is an increase. The adjustment's `adjustment_type` decides the direction;
the line does not contradict it, and the service enforces that it does not.

The line is a **fact about one posting**, so it is written once and never
edited (data-dictionary §7.5).
"""

import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class StockAdjustmentItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "stock_adjustment_items"

    __table_args__ = (
        CheckConstraint("quantity <> 0", name="quantity"),
        CheckConstraint("quantity_after >= 0", name="quantity_after"),
        CheckConstraint("unit_cost >= 0", name="unit_cost"),
        Index("ix_stock_adjustment_items_stock_adjustment_id", "stock_adjustment_id"),
        Index("ix_stock_adjustment_items_batch_id", "batch_id"),
    )

    #: The adjustment this line belongs to.
    stock_adjustment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stock_adjustments.id", ondelete="CASCADE"), nullable=False
    )

    #: The medicine the line is about.
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )

    #: The batch the line is about. An adjustment is **batch-specific**:
    #: the same medicine in two batches is two lines (F-35).
    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicine_batches.id", ondelete="RESTRICT"), nullable=False
    )

    #: The signed quantity change.
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)

    #: What the level held before the adjustment. Server-recomputed.
    quantity_before: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)

    #: What the level holds after the adjustment. Server-recomputed.
    quantity_after: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)

    #: The batch's unit cost, snapshotted.
    unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: `|quantity| x unit_cost`.
    total_value: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: A note for this line alone.
    reason_note: Mapped[str | None] = mapped_column(Text)
