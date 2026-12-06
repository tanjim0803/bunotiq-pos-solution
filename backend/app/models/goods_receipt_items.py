"""`goods_receipt_items` — the lines of a goods receipt.

Each posted line produces **exactly one** batch, and
`manufactured_batch_id` is the link proving that it did (ACC-13). The link
runs both ways: `medicine_batches.goods_receipt_item_id` points back here.

`expiry_date` is **required**. A batch with no expiry cannot be sold
safely — FEFO has nothing to order by, and the expiry report cannot warn
about it. Receiving an already-expired pack is a data-entry error, not a
stock event, so the posting service refuses it.

`rejection_quantity` is the quantity the supplier rejected on arrival. It
enters **no** stock and writes **no** movement — those packs never existed
on the shelf.
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class GoodsReceiptItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "goods_receipt_items"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("unit_cost >= 0", name="unit_cost"),
        CheckConstraint("selling_price >= 0", name="selling_price"),
        CheckConstraint("mrp >= 0", name="mrp"),
        CheckConstraint("rejection_quantity >= 0", name="rejection_quantity"),
        CheckConstraint(
            "manufacture_date IS NULL OR expiry_date > manufacture_date",
            name="expiry_after_manufacture",
        ),
        Index("ix_goods_receipt_items_goods_receipt_id", "goods_receipt_id"),
        Index("ix_goods_receipt_items_medicine_id", "medicine_id"),
        Index("ix_goods_receipt_items_manufactured_batch_id", "manufactured_batch_id"),
    )

    goods_receipt_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("goods_receipts.id", ondelete="CASCADE"), nullable=False
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )
    #: The purchase line this receipt line matches, when it matches one.
    purchase_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("purchase_items.id", ondelete="SET NULL"), nullable=True
    )

    batch_number: Mapped[str] = mapped_column(String(80), nullable=False)
    manufacture_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    selling_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    mrp: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: The batch created when this line was posted.
    manufactured_batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicine_batches.id", ondelete="SET NULL"),
        nullable=True,
    )
    rejection_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )
    notes: Mapped[str | None] = mapped_column(Text)
