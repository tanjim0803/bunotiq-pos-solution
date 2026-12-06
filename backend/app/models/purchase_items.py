"""`purchase_items` — the lines of a supplier invoice.

`medicine_name_snapshot` keeps the printed purchase record readable after
the medicine is renamed. It is the same principle as the sale line
snapshots: the document records what was shown, not what the master data
happens to say today.

The `batch_number` and `expiry_date` on a purchase line are what the
supplier **declared**. The batch that actually enters stock is created when
the goods receipt is posted — a purchase line is an invoice, not a receipt.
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
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class PurchaseItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "purchase_items"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("unit_cost >= 0", name="unit_cost"),
        CheckConstraint("selling_price >= 0", name="selling_price"),
        CheckConstraint("mrp >= 0", name="mrp"),
        CheckConstraint("tax_amount >= 0", name="tax_amount"),
        CheckConstraint("discount_amount >= 0", name="discount_amount"),
        CheckConstraint("line_total >= 0", name="line_total"),
        CheckConstraint(
            "received_quantity >= 0 AND received_quantity <= quantity",
            name="received_quantity",
        ),
        Index("ix_purchase_items_purchase_id", "purchase_id"),
        Index("ix_purchase_items_medicine_id", "medicine_id"),
    )

    purchase_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("purchases.id", ondelete="CASCADE"), nullable=False
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )

    #: The batch the supplier shipped, as declared on the invoice.
    batch_number: Mapped[str | None] = mapped_column(String(80))
    expiry_date: Mapped[date | None] = mapped_column(Date)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    received_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )
    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    #: The price to list the created batch at.
    selling_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    #: The MRP to record on the created batch.
    mrp: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: A percentage number — `10.0000` is 10%.
    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(7, 4), nullable=False, server_default="0"
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    #: A ratio — `0.1500` is 15%.
    tax_rate: Mapped[Decimal] = mapped_column(
        Numeric(7, 4), nullable=False, server_default="0"
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    line_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: The name as it appeared at purchase time.
    medicine_name_snapshot: Mapped[str] = mapped_column(String(250), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
