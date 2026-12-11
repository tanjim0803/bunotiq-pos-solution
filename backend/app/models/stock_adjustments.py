"""`stock_adjustments` — the header of a stock adjustment.

An adjustment is the shop saying "the shelf does not hold what the system
thinks it holds, and here is why". It is one of the **three stock writes**
(alongside a transfer and a count), and all three append to the same
append-only `stock_movements` ledger.

**The type decides the direction.** `addition` and `restock` increase the
quantity; `subtraction`, `expiry` and `damage` decrease it. The type is
`CHECK`-constrained, so an unknown value cannot be written by a migration, a
console or a hand-edited row.

**The reason code is mandatory and controlled.** An adjustment without a
reason is a silent change to a stock figure nobody can defend later. The
six codes are the ones the contract fixes, and they are `CHECK`-constrained
for the same reason the type is.

**`quantity_before` and `quantity_after` are recomputed server-side** and are
never accepted from a client. The lines live in `stock_adjustment_items`;
this table carries the totals, which are recomputed from the lines rather
than accepted (data-dictionary §7.4, spec F-35).
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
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

#: The adjustment lifecycle.
ADJUSTMENT_STATUS_DRAFT = "draft"
ADJUSTMENT_STATUS_POSTED = "posted"
ADJUSTMENT_STATUS_CANCELLED = "cancelled"

ADJUSTMENT_STATUSES = (
    ADJUSTMENT_STATUS_DRAFT,
    ADJUSTMENT_STATUS_POSTED,
    ADJUSTMENT_STATUS_CANCELLED,
)

#: The five adjustment types (api-contracts §4.3, F-35).
ADJUSTMENT_TYPE_ADDITION = "addition"
ADJUSTMENT_TYPE_SUBTRACTION = "subtraction"
ADJUSTMENT_TYPE_EXPIRY = "expiry"
ADJUSTMENT_TYPE_DAMAGE = "damage"
ADJUSTMENT_TYPE_RESTOCK = "restock"

ADJUSTMENT_TYPES = (
    ADJUSTMENT_TYPE_ADDITION,
    ADJUSTMENT_TYPE_SUBTRACTION,
    ADJUSTMENT_TYPE_EXPIRY,
    ADJUSTMENT_TYPE_DAMAGE,
    ADJUSTMENT_TYPE_RESTOCK,
)

#: The two types that **increase** the quantity.
ADJUSTMENT_TYPE_INCREASING = (
    ADJUSTMENT_TYPE_ADDITION,
    ADJUSTMENT_TYPE_RESTOCK,
)

#: The three types that **decrease** the quantity.
ADJUSTMENT_TYPE_DECREASING = (
    ADJUSTMENT_TYPE_SUBTRACTION,
    ADJUSTMENT_TYPE_EXPIRY,
    ADJUSTMENT_TYPE_DAMAGE,
)

#: The six controlled reasons (api-contracts §4.3).
REASON_DAMAGED_IN_TRANSIT = "damaged_in_transit"
REASON_EXPIRED_IN_STORAGE = "expired_in_storage"
REASON_COUNT_CORRECTION = "count_correction"
REASON_RETURNED_TO_SUPPLIER = "returned_to_supplier"
REASON_FOUND_IN_STOCK = "found_in_stock"
REASON_OTHER = "other"

ADJUSTMENT_REASON_CODES = (
    REASON_DAMAGED_IN_TRANSIT,
    REASON_EXPIRED_IN_STORAGE,
    REASON_COUNT_CORRECTION,
    REASON_RETURNED_TO_SUPPLIER,
    REASON_FOUND_IN_STOCK,
    REASON_OTHER,
)

#: The SQL text of the reason-code CHECK, built from the vocabulary above so
#: the constraint and the constant cannot drift.
_REASON_CODES_SQL = ",".join(f"'{code}'" for code in ADJUSTMENT_REASON_CODES)


class StockAdjustment(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "stock_adjustments"

    __table_args__ = (
        CheckConstraint(
            "adjustment_type IN ('addition','subtraction','expiry','damage','restock')",
            name="adjustment_type",
        ),
        CheckConstraint(
            "status IN ('draft','posted','cancelled')",
            name="status",
        ),
        CheckConstraint(
            f"reason_code IN ({_REASON_CODES_SQL})",
            name="reason_code",
        ),
        CheckConstraint("total_quantity IS NOT NULL", name="total_quantity"),
        Index(
            "uq_stock_adjustments_adjustment_number", "adjustment_number", unique=True
        ),
        Index(
            "uq_stock_adjustments_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
        Index("ix_stock_adjustments_adjustment_type", "adjustment_type"),
        Index("ix_stock_adjustments_location_id", "location_id"),
    )

    #: `ADJ-{YYYY}-{NNNN}`. Server-minted.
    adjustment_number: Mapped[str] = mapped_column(String(30), nullable=False)

    #: The location whose stock is being adjusted.
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )

    #: Which of the five kinds of adjustment this is.
    adjustment_type: Mapped[str] = mapped_column(String(30), nullable=False)

    #: The controlled reason. Mandatory — an adjustment without a reason is a
    #: silent change to a stock figure.
    reason_code: Mapped[str] = mapped_column(String(40), nullable=False)

    #: Additional detail about the reason.
    reason_note: Mapped[str | None] = mapped_column(Text)

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=ADJUSTMENT_STATUS_POSTED
    )

    #: The business day the adjustment belongs to (Asia/Dhaka).
    business_date: Mapped[date] = mapped_column(Date, nullable=False)

    #: The net quantity change across every line. Recomputed from the lines.
    total_quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )

    #: The value of the change across every line. Recomputed from the lines.
    total_value: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: The retry guard. A repeat of the same key returns the original
    #: adjustment rather than posting a second one.
    idempotency_key: Mapped[str | None] = mapped_column(String(128))

    #: Who made the adjustment.
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )

    #: The approver, when the workflow has one.
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
