"""`dispensings` — the header of a dispense event.

**A dispensing is always tied to a sale.** The dispense and the invoice are
written in one transaction, so there is no window in which stock has left
the shelf without an invoice, or an invoice exists without stock having
left the shelf.

The table is **append-only**. A dispense that has to be undone is a
reversal — a new row with `status = 'reversed'` — never an edit. A row
that says a pack left the shelf is evidence, and evidence is not edited.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

#: The dispense lifecycle.
DISPENSING_STATUS_COMPLETED = "completed"
DISPENSING_STATUS_REVERSED = "reversed"

DISPENSING_STATUSES = (DISPENSING_STATUS_COMPLETED, DISPENSING_STATUS_REVERSED)


class Dispensing(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "dispensings"

    __table_args__ = (
        CheckConstraint("status IN ('completed','reversed')", name="status"),
        Index("ix_dispensings_prescription_id", "prescription_id"),
        Index("ix_dispensings_sale_id", "sale_id"),
        Index("ix_dispensings_dispensed_at", "dispensed_at"),
    )

    prescription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("prescriptions.id", ondelete="RESTRICT"), nullable=False
    )
    #: The sale that settled it.
    sale_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sales.id", ondelete="RESTRICT"), nullable=False
    )
    dispensed_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
    dispensed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=DISPENSING_STATUS_COMPLETED
    )
    note: Mapped[str | None] = mapped_column(Text)
