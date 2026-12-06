"""`sale_returns` — the document a customer gets when goods come back.

A return is computed **from the original sale lines** — the original unit
price, the original discount share and the original tax share are read from
the `sale_items` snapshots, never recomputed from today's price (ACC-7).

The refund policy (DEC-18): refund to the original method or to store
credit. **A cash refund requires explicit approval** and is audited. The
refund amount is bounded by the amount actually paid on the original sale.

The status vocabulary is the same one the purchase returns use
(spec §16 gap 15) — `pending`, `approved`, `rejected`, `completed`.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The return vocabulary — the same as the purchase return's (spec §16 gap 15).
STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"
STATUS_COMPLETED = "completed"

RETURN_STATUSES = (STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED, STATUS_COMPLETED)


class SaleReturn(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "sale_returns"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','approved','rejected','completed')",
            name="status",
        ),
        CheckConstraint("refund_amount >= 0", name="refund_amount"),
        CheckConstraint("total_amount >= 0", name="total_amount"),
        Index("uq_sale_returns_return_number", "return_number", unique=True),
        Index(
            "uq_sale_returns_one_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
        Index("ix_sale_returns_sale_id", "sale_id"),
        Index("ix_sale_returns_status", "status"),
        Index("ix_sale_returns_created_at", "created_at"),
    )

    #: `RET-{YYYY}-{NNNN}`, minted server-side.
    return_number: Mapped[str] = mapped_column(String(30), nullable=False)
    sale_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sales.id", ondelete="RESTRICT"), nullable=False
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="pending"
    )
    return_date: Mapped[date] = mapped_column(Date, nullable=False)

    reason_code: Mapped[str] = mapped_column(String(40), nullable=False)
    reason_note: Mapped[str | None] = mapped_column(Text)

    #: The value returned, before tax.
    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    tax_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    discount_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    refund_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    refund_method_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("payment_methods.id", ondelete="SET NULL"), nullable=True
    )

    #: Whether stock goes back in. Restock is approved **per item**, not per
    #: return (DEC-18) — this column is the return-level summary.
    restock_approved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
