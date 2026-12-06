"""`prescription_items` — the prescribed medicines and their instructions.

The line editor carries the clinical detail: dosage, frequency, duration and
the full instruction text printed on the prescription. There is **no
`route` column** — the data dictionary lists fifteen columns and a route is
not one of them.

`dispensed_quantity` is the authority on a partial dispense (ACC-12). It
accumulates; only what left the shelf is deducted from stock, and the
remainder stays owed. It is never client-writable.

A removed line is `status = 'cancelled'`, never deleted. A prescription
that has been dispensed against is a record of what happened.
"""

import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The per-line dispense lifecycle.
ITEM_STATUS_PENDING = "pending"
ITEM_STATUS_PARTIALLY_DISPENSED = "partially_dispensed"
ITEM_STATUS_DISPENSED = "dispensed"
ITEM_STATUS_CANCELLED = "cancelled"

PRESCRIPTION_ITEM_STATUSES = (
    ITEM_STATUS_PENDING,
    ITEM_STATUS_PARTIALLY_DISPENSED,
    ITEM_STATUS_DISPENSED,
    ITEM_STATUS_CANCELLED,
)


class PrescriptionItem(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "prescription_items"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint(
            "dispensed_quantity >= 0 AND dispensed_quantity <= quantity",
            name="dispensed_quantity",
        ),
        CheckConstraint(
            "status IN ('pending','partially_dispensed','dispensed','cancelled')",
            name="status",
        ),
        Index("ix_prescription_items_prescription_id", "prescription_id"),
        Index("ix_prescription_items_medicine_id", "medicine_id"),
        Index("ix_prescription_items_status", "status"),
    )

    prescription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("prescriptions.id", ondelete="CASCADE"), nullable=False
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )

    #: e.g. "1 tablet".
    dosage: Mapped[str | None] = mapped_column(String(120))
    #: e.g. "twice daily".
    frequency: Mapped[str | None] = mapped_column(String(120))
    #: e.g. "7 days".
    duration: Mapped[str | None] = mapped_column(String(120))
    #: The full instruction text printed on the prescription.
    instructions: Mapped[str | None] = mapped_column(Text)

    #: Quantity dispensed so far. Never client-writable.
    dispensed_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=ITEM_STATUS_PENDING
    )
    notes: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
