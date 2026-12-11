"""`dispensing_items` — the lines of a dispense, each naming its batch.

`batch_id` and `sale_item_id` are both populated: the batch says **where**
the pack came from, the sale line says **what was charged for it**.

A line split across two batches produces two rows here and two `sale_items`
in the sale — the FEFO splitter already produces one allocation per batch,
so the mapping is one-to-one.

The row records only what left the shelf. A partial dispense is a
first-class outcome: the prescription item's `dispensed_quantity` reflects
the remainder still owed (ACC-12).
"""

import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class DispensingItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "dispensing_items"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("unit_price >= 0", name="unit_price"),
        CheckConstraint("unit_cost_snapshot >= 0", name="unit_cost_snapshot"),
        CheckConstraint("tax_amount >= 0", name="tax_amount"),
        CheckConstraint("line_total >= 0", name="line_total"),
        Index("ix_dispensing_items_dispensing_id", "dispensing_id"),
        Index("ix_dispensing_items_prescription_item_id", "prescription_item_id"),
        Index("ix_dispensing_items_batch_id", "batch_id"),
    )

    dispensing_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dispensings.id", ondelete="CASCADE"), nullable=False
    )
    prescription_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("prescription_items.id", ondelete="RESTRICT"), nullable=False
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )
    #: The batch the pack was dispensed from.
    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicine_batches.id", ondelete="RESTRICT"), nullable=False
    )
    #: The corresponding sale line.
    sale_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sale_items.id", ondelete="SET NULL"), nullable=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )
    #: The price charged.
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    #: The cost at dispense time.
    unit_cost_snapshot: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    line_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
