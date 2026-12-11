"""`stock_counts` — the header of a physical stock count.

A count is the third of the **three stock writes**, and it is the one that
begins in `draft`: the operator opens a count, walks the shelves, enters
what they find, and only then posts it.

**The system quantity is snapshotted at posting.** When a count is posted,
the quantity the system believed the shelf held is written into the item
row (`stock_count_items.expected_quantity`) and the variance is the
difference between that snapshot and what was counted. It is **not**
recomputed later against a live quantity — a shelf that has since been
sold from must not silently rewrite what the count found.

**A posted count is immutable.** The header moves `draft → posted` once,
and the movement it produced stays in the ledger. A mistake is a correcting
count, never an edit (data-dictionary §7.8, spec F-37).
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

#: The count lifecycle.
COUNT_STATUS_DRAFT = "draft"
COUNT_STATUS_COUNTING = "counting"
COUNT_STATUS_POSTED = "posted"
COUNT_STATUS_CANCELLED = "cancelled"

COUNT_STATUSES = (
    COUNT_STATUS_DRAFT,
    COUNT_STATUS_COUNTING,
    COUNT_STATUS_POSTED,
    COUNT_STATUS_CANCELLED,
)


class StockCount(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "stock_counts"

    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','counting','posted','cancelled')",
            name="status",
        ),
        Index("uq_stock_counts_count_number", "count_number", unique=True),
        Index(
            "uq_stock_counts_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
        Index("ix_stock_counts_location_id", "location_id"),
        Index("ix_stock_counts_status", "status"),
    )

    #: `CNT-{YYYY}-{NNNN}`. Server-minted.
    count_number: Mapped[str] = mapped_column(String(30), nullable=False)

    #: The location being counted.
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=COUNT_STATUS_DRAFT
    )

    #: The business day the count belongs to (Asia/Dhaka).
    count_date: Mapped[date] = mapped_column(Date, nullable=False)

    #: Who counted the shelves.
    counted_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )

    #: Who posted the count.
    posted_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )

    #: When the count was posted.
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    #: The net variance across every line. Recomputed at posting.
    total_variance_quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )

    #: The value of the net variance. Recomputed at posting.
    total_variance_value: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: Free text about the count.
    notes: Mapped[str | None] = mapped_column(Text)

    #: The retry guard, on the **post** — the contract requires the key there
    #: (api-contracts §1.6).
    idempotency_key: Mapped[str | None] = mapped_column(String(128))
