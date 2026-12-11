"""`stock_transfers` — the header of a transfer between two locations.

A transfer is one document that says a quantity left one shelf and arrived
at another. It is the second of the **three stock writes**.

**The transfer is two-phase.** The contract (§4.5-§4.6) models the
in-transit period explicitly, because a transfer is not instantaneous in a
pharmacy:

- `POST /stock-transfers` creates the document in `draft`, and the source
  must be able to cover the quantity.
- `POST /stock-transfers/{id}/dispatch` writes the `transfer_out` movement
  at the source. The quantity leaves the source's on-hand and sits in
  transit.
- `POST /stock-transfers/{id}/receive` writes the `transfer_in` movement at
  the destination.

The two movements are **equal and opposite**, so the total across the two
locations is conserved, and the transfer document is the single thing that
says so.

**The two locations must differ.** A transfer from a location to itself is
not a transfer, and the `CHECK` says so in the database rather than in a
service that might be bypassed (data-dictionary §7.6, spec F-36).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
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

#: The transfer lifecycle.
TRANSFER_STATUS_DRAFT = "draft"
TRANSFER_STATUS_DISPATCHED = "dispatched"
TRANSFER_STATUS_IN_TRANSIT = "in_transit"
TRANSFER_STATUS_RECEIVED = "received"
TRANSFER_STATUS_CANCELLED = "cancelled"

TRANSFER_STATUSES = (
    TRANSFER_STATUS_DRAFT,
    TRANSFER_STATUS_DISPATCHED,
    TRANSFER_STATUS_IN_TRANSIT,
    TRANSFER_STATUS_RECEIVED,
    TRANSFER_STATUS_CANCELLED,
)


class StockTransfer(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "stock_transfers"

    __table_args__ = (
        CheckConstraint("from_location_id <> to_location_id", name="locations_differ"),
        CheckConstraint(
            "status IN ('draft','dispatched','in_transit','received','cancelled')",
            name="status",
        ),
        CheckConstraint("total_quantity >= 0", name="total_quantity"),
        Index("uq_stock_transfers_transfer_number", "transfer_number", unique=True),
        Index(
            "uq_stock_transfers_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
        Index("ix_stock_transfers_status", "status"),
        Index("ix_stock_transfers_from_location_id", "from_location_id"),
        Index("ix_stock_transfers_to_location_id", "to_location_id"),
    )

    #: `TRF-{YYYY}-{NNNN}`. Server-minted.
    transfer_number: Mapped[str] = mapped_column(String(30), nullable=False)

    #: Where the stock leaves from.
    from_location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )

    #: Where the stock arrives.
    to_location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=TRANSFER_STATUS_DRAFT
    )

    #: The business day the transfer belongs to (Asia/Dhaka).
    transfer_date: Mapped[date] = mapped_column(Date, nullable=False)

    #: When the outgoing movement was written.
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    #: When the incoming movement was written.
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    #: The quantity moving, summed over the lines.
    total_quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )

    #: The value moving, summed over the lines.
    total_value: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: Free text about the transfer.
    notes: Mapped[str | None] = mapped_column(Text)

    #: The retry guard. A repeat of the same key returns the original
    #: transfer rather than creating a second one.
    idempotency_key: Mapped[str | None] = mapped_column(String(128))

    #: Who raised the transfer.
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
