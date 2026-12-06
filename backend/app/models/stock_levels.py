"""`stock_levels` — the current stock projection per (batch, location).

This is a **projection**, not the truth. The truth is the append-only
`stock_movements` ledger; this table is the running total that the screens
read. A nightly reconciliation job compares the two and alerts on
divergence.

Three quantities are kept apart, and they are three distinct figures:

- `quantity_on_hand` — what is physically held.
- `quantity_reserved` — committed to a sale but not yet deducted.
- `quantity_available` — on-hand minus reserved. **This** is the sellable
  figure, and it is the one the POS must honour. The Stock Levels page
  shows a Reserved column the POS ignores today (F-32).

The `CHECK` constraints make negative stock impossible at the database
level (F-34) — not merely prevented by the application.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class StockLevel(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "stock_levels"

    __table_args__ = (
        CheckConstraint("quantity_on_hand >= 0", name="quantity_on_hand"),
        CheckConstraint("quantity_reserved >= 0", name="quantity_reserved"),
        CheckConstraint("quantity_available >= 0", name="quantity_available"),
        UniqueConstraint(
            "batch_id",
            "location_id",
            name="uq_stock_levels_batch_location",
        ),
        Index("ix_stock_levels_location_id", "location_id"),
        Index("ix_stock_levels_quantity_available", "quantity_available"),
    )

    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicine_batches.id", ondelete="CASCADE"), nullable=False
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="CASCADE"), nullable=False
    )

    quantity_on_hand: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )
    quantity_reserved: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )
    quantity_available: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )

    # The optimistic concurrency token. Checkout bumps it on every write, so
    # two terminals cannot both sell the last unit.
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")

    last_movement_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("stock_movements.id", ondelete="SET NULL"), nullable=True
    )
    last_counted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
