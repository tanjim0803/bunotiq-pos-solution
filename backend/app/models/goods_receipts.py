"""`goods_receipts` — the header of a goods received note.

**Posting a GRN creates the batches.** That is the moment stock physically
arrives: the receipt, the `medicine_batches` rows, the `stock_levels` rows
and the `stock_movements` rows are written together in one transaction, or
none of them are. A half-received receipt is not a receipt.

A GRN may be raised against a PO, against a purchase invoice, or against
neither — a direct delivery from a supplier that was not ordered.

The header carries **three distinct numbers** and never conflates them:
`grn_number` is its own, `purchase_order_id` resolves to a `po_number` and
`purchase_id` resolves to a `purchase_number`.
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
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The goods-receipt lifecycle.
GRN_STATUS_DRAFT = "draft"
GRN_STATUS_POSTED = "posted"
GRN_STATUS_CANCELLED = "cancelled"

GRN_STATUSES = (GRN_STATUS_DRAFT, GRN_STATUS_POSTED, GRN_STATUS_CANCELLED)


class GoodsReceipt(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "goods_receipts"

    __table_args__ = (
        CheckConstraint("status IN ('draft','posted','cancelled')", name="status"),
        CheckConstraint("total_quantity >= 0", name="total_quantity"),
        CheckConstraint("total_value >= 0", name="total_value"),
        Index("uq_goods_receipts_grn_number", "grn_number", unique=True),
        Index("ix_goods_receipts_purchase_order_id", "purchase_order_id"),
        Index("ix_goods_receipts_purchase_id", "purchase_id"),
        Index("ix_goods_receipts_status", "status"),
        Index("ix_goods_receipts_supplier_id", "supplier_id"),
    )

    #: `GRN-{YYYY}-{NNNN}`. Server-minted.
    grn_number: Mapped[str] = mapped_column(String(30), nullable=False)
    #: The PO received against, when the receipt settles an order.
    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True
    )
    #: The purchase invoice this receipt settles, when there is one.
    purchase_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("purchases.id", ondelete="SET NULL"), nullable=True
    )
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=GRN_STATUS_DRAFT
    )
    receipt_date: Mapped[date] = mapped_column(Date, nullable=False)
    supplier_delivery_note_number: Mapped[str | None] = mapped_column(String(60))

    total_quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    total_value: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    notes: Mapped[str | None] = mapped_column(Text)

    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    posted_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
