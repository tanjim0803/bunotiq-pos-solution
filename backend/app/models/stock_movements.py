"""`stock_movements` — the append-only stock ledger.

Every receipt, sale, return, adjustment, transfer and count writes one row
here. **Never edited** — a mistake is a correcting movement, not an edit.

Each row carries the balance before and after the movement, so the ledger
reconstructs the history of a batch without reference to any other table.
That is what makes the movement history trustworthy: the quantity is in the
row, not derived from a projection that may have drifted.

The `CHECK (quantity_after = quantity_before + quantity_delta)` constraint
means the ledger cannot contradict itself.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

#: The movement vocabulary (data-dictionary §7.3).
MOVEMENT_SALE = "sale"
MOVEMENT_SALE_RETURN = "sale_return"
MOVEMENT_PURCHASE_RECEIPT = "purchase_receipt"
MOVEMENT_PURCHASE_RETURN = "purchase_return"
MOVEMENT_ADJUSTMENT_ADDITION = "adjustment_addition"
MOVEMENT_ADJUSTMENT_SUBTRACTION = "adjustment_subtraction"
MOVEMENT_ADJUSTMENT_EXPIRY = "adjustment_expiry"
MOVEMENT_ADJUSTMENT_DAMAGE = "adjustment_damage"
MOVEMENT_ADJUSTMENT_RESTOCK = "adjustment_restock"
MOVEMENT_TRANSFER_OUT = "transfer_out"
MOVEMENT_TRANSFER_IN = "transfer_in"
MOVEMENT_STOCK_COUNT = "stock_count"
MOVEMENT_OPENING_BALANCE = "opening_balance"
MOVEMENT_EXPIRY_WRITEOFF = "expiry_writeoff"

#: The reference vocabulary — what document caused the movement.
REFERENCE_SALE = "sale"
REFERENCE_PURCHASE = "purchase"
REFERENCE_GOODS_RECEIPT = "goods_receipt"
REFERENCE_PURCHASE_RETURN = "purchase_return"
REFERENCE_STOCK_ADJUSTMENT = "stock_adjustment"
REFERENCE_STOCK_TRANSFER = "stock_transfer"
REFERENCE_STOCK_COUNT = "stock_count"
REFERENCE_MANUAL = "manual"


class StockMovement(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "stock_movements"

    __table_args__ = (
        CheckConstraint("quantity_delta <> 0", name="quantity_delta"),
        CheckConstraint(
            "quantity_after = quantity_before + quantity_delta",
            name="quantity_arithmetic",
        ),
        Index("ix_stock_movements_batch_id_occurred_at", "batch_id", "occurred_at"),
        Index(
            "ix_stock_movements_reference_type_reference_id",
            "reference_type",
            "reference_id",
        ),
        Index(
            "ix_stock_movements_movement_type_occurred_at",
            "movement_type",
            "occurred_at",
        ),
        # A retried write must not post the movement twice.
        Index(
            "uq_stock_movements_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    movement_type: Mapped[str] = mapped_column(String(30), nullable=False)

    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicine_batches.id", ondelete="CASCADE"), nullable=False
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="CASCADE"), nullable=False
    )

    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    quantity_before: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    quantity_after: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)

    unit_cost_snapshot: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    reference_type: Mapped[str] = mapped_column(String(30), nullable=False)
    # `reference_id` points at whichever document caused the movement — a
    # sale, a goods receipt, a count. It is deliberately **not** a foreign
    # key: the document tables live in several different modules, and the
    # type here is the reference that ties them together.
    reference_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True))
    reference_number: Mapped[str | None] = mapped_column(String(30))

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    actor_id: Mapped[str | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    device_id: Mapped[str | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL"), nullable=True
    )

    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    notes: Mapped[str | None] = mapped_column(Text)
