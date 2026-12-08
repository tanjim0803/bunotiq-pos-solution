"""`stock_count_items` — the lines of a physical stock count.

One line per batch on the shelf being counted.

**`counted_quantity IS NULL` means "not counted"**, which is a different
thing from "counted as zero". A line that was never reached leaves the
shelf's stock alone; a line counted as zero takes it off the shelf. The
distinction matters when posting, and the `CHECK` keeps the two apart.

**`expected_quantity` is a snapshot, not a live figure.** It is written when
the count is posted and holds what the system believed the shelf held at
that moment. `variance_quantity` is `counted - expected`, and it is never
edited afterwards (data-dictionary §7.9, spec F-37).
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


class StockCountItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "stock_count_items"

    __table_args__ = (
        CheckConstraint("expected_quantity >= 0", name="expected_quantity"),
        CheckConstraint(
            "counted_quantity IS NULL OR counted_quantity >= 0",
            name="counted_quantity",
        ),
        CheckConstraint("unit_cost >= 0", name="unit_cost"),
        Index("ix_stock_count_items_stock_count_id", "stock_count_id"),
        Index("ix_stock_count_items_batch_id", "batch_id"),
    )

    #: The count this line belongs to.
    stock_count_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stock_counts.id", ondelete="CASCADE"), nullable=False
    )

    #: The medicine the line is about.
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )

    #: The batch on the shelf.
    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicine_batches.id", ondelete="RESTRICT"), nullable=False
    )

    #: What the system believed the shelf held, snapshotted at posting.
    expected_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )

    #: What was physically counted. **NULL means not counted**, which is not
    #: the same as counted as zero.
    counted_quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))

    #: `counted - expected`. Zero until the count is posted.
    variance_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )

    #: The batch's unit cost, snapshotted.
    unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: `variance_quantity x unit_cost`.
    variance_value: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: A note for this line alone.
    note: Mapped[str | None] = mapped_column(Text)
