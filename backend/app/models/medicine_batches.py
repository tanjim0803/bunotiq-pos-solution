"""`medicine_batches` — a specific quantity of one medicine with its own expiry.

A batch is the unit that stock is actually held against. The same medicine
may sit in several batches with different expiry dates and prices, which is
why the POS batch picker exists at all.

**Expiry status is computed from `expiry_date`, never stored.** The
`status` column carries only the manually-set states — `recalled` and
`quarantined` — plus `expired` as a cached marker a nightly job writes. A
batch is sellable only when `status = 'active'` and
`expiry_date > today` (Asia/Dhaka) (data-dictionary §7.1).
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
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The batch status vocabulary (data-dictionary §7.1).
STATUS_ACTIVE = "active"
STATUS_EXPIRED = "expired"
STATUS_RECALLED = "recalled"
STATUS_QUARANTINED = "quarantined"

#: The statuses that make a batch unsellable.
UNSELLABLE_STATUSES = (STATUS_EXPIRED, STATUS_RECALLED, STATUS_QUARANTINED)


class MedicineBatch(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "medicine_batches"

    __table_args__ = (
        CheckConstraint(
            "status IN ('active','expired','recalled','quarantined')",
            name="status",
        ),
        CheckConstraint(
            "manufacture_date IS NULL OR expiry_date > manufacture_date",
            name="expiry_after_manufacture",
        ),
        CheckConstraint("unit_cost >= 0", name="unit_cost"),
        CheckConstraint("selling_price >= 0", name="selling_price"),
        CheckConstraint("mrp >= 0", name="mrp"),
        # Batch numbers are unique per (medicine, supplier), never globally:
        # two suppliers may both ship a batch called "B-2214".
        UniqueConstraint(
            "medicine_id",
            "supplier_id",
            "batch_number",
            name="uq_medicine_batches_medicine_supplier_batch_number",
        ),
        # FEFO: the batch picker reads these in expiry order.
        Index(
            "ix_medicine_batches_medicine_id_expiry_date", "medicine_id", "expiry_date"
        ),
        # The expiry report reads the batches that are still marked active.
        Index(
            "ix_medicine_batches_expiry_date",
            "expiry_date",
            postgresql_where="status = 'active'",
        ),
        Index("ix_medicine_batches_batch_number", "batch_number"),
        Index("ix_medicine_batches_status", "status"),
    )

    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False
    )
    # `supplier_id`, `purchase_id` and `goods_receipt_item_id` point at the
    # Purchasing tables, added in Phase 6. The batch carries its supplier
    # because a batch number is unique per (medicine, supplier) — two
    # suppliers may both ship a batch called "B-2214".
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    manufacturer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("manufacturers.id", ondelete="SET NULL"), nullable=True
    )

    batch_number: Mapped[str] = mapped_column(String(80), nullable=False)
    manufacture_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="active"
    )

    unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    selling_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    mrp: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    purchase_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("purchases.id", ondelete="SET NULL"), nullable=True
    )
    goods_receipt_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("goods_receipt_items.id", ondelete="SET NULL", use_alter=True),
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
