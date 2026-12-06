"""`purchase_orders` — the header of an order placed with a supplier.

The lifecycle is `draft` → `pending_approval` → `approved` → `in_transit` →
`received`, with `cancelled` reachable from any of the first four states.

Two of those states are **derived**, never hand-set:

- `in_transit` — the first goods receipt posted against the PO. It is a
  physical state, and the only event that proves goods moved is a receipt
  being posted.
- `received` — every line's `received_quantity` has reached its ordered
  `quantity`.

Only an **approved** PO may be received against (F-41). Approval is
permission-gated and writes an audit row.

`approved_by` is a **single** column, not a workflow table: one approver
signs a PO. A two-person rule would need its own table and is deferred.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The purchase-order lifecycle (data-dictionary §6.2).
PO_STATUS_DRAFT = "draft"
PO_STATUS_PENDING_APPROVAL = "pending_approval"
PO_STATUS_APPROVED = "approved"
PO_STATUS_IN_TRANSIT = "in_transit"
PO_STATUS_RECEIVED = "received"
PO_STATUS_CANCELLED = "cancelled"

PO_STATUSES = (
    PO_STATUS_DRAFT,
    PO_STATUS_PENDING_APPROVAL,
    PO_STATUS_APPROVED,
    PO_STATUS_IN_TRANSIT,
    PO_STATUS_RECEIVED,
    PO_STATUS_CANCELLED,
)

#: The states a PO may be edited in. A line of an approved PO is a promise.
PO_EDITABLE_STATUSES = (PO_STATUS_DRAFT,)


class PurchaseOrder(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "purchase_orders"

    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','pending_approval','approved','in_transit',"
            "'received','cancelled')",
            name="status",
        ),
        CheckConstraint("total_amount >= 0", name="total_amount"),
        CheckConstraint("subtotal >= 0", name="subtotal"),
        CheckConstraint("tax_total >= 0", name="tax_total"),
        Index("uq_purchase_orders_po_number", "po_number", unique=True),
        Index("ix_purchase_orders_supplier_id", "supplier_id"),
        Index("ix_purchase_orders_status", "status"),
        Index("ix_purchase_orders_created_at", "created_at"),
    )

    #: `PO-{YYYY}-{NNNN}`. Server-minted.
    po_number: Mapped[str] = mapped_column(String(30), nullable=False)
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=PO_STATUS_DRAFT
    )

    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_delivery_date: Mapped[date | None] = mapped_column(Date)
    currency_code: Mapped[str] = mapped_column(
        CHAR(3), nullable=False, server_default="BDT"
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    tax_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    notes: Mapped[str | None] = mapped_column(Text)

    approved_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
