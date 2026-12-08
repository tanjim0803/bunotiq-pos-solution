"""`stock_transfer_items` — the lines of a stock transfer.

One line per batch moving between the two locations. A transfer is
**batch-specific** — the same medicine in two batches is two lines, because
the batches have their own expiry and their own cost (F-36).

`quantity` is what is being sent and `quantity_received` is what arrived.
The `CHECK` holds the second within the first: you cannot receive more than
was dispatched, and never a negative amount.

The line is a **fact about one transfer**, written once and never edited
(data-dictionary §7.7).
"""

import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class StockTransferItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "stock_transfer_items"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint(
            "quantity_received >= 0 AND quantity_received <= quantity",
            name="quantity_received",
        ),
        CheckConstraint("unit_cost >= 0", name="unit_cost"),
        Index("ix_stock_transfer_items_stock_transfer_id", "stock_transfer_id"),
        Index("ix_stock_transfer_items_batch_id", "batch_id"),
    )

    #: The transfer this line belongs to.
    stock_transfer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stock_transfers.id", ondelete="CASCADE"), nullable=False
    )

    #: The medicine the line is about.
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )

    #: The batch moving.
    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicine_batches.id", ondelete="RESTRICT"), nullable=False
    )

    #: The quantity being sent.
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)

    #: The quantity that arrived. Zero until the transfer is received.
    quantity_received: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )

    #: The unit the quantity is expressed in.
    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )

    #: The batch's unit cost, snapshotted.
    unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: `quantity x unit_cost`.
    line_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
