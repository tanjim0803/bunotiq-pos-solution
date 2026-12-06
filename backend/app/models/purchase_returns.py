"""`purchase_returns` — the header of a return to a supplier.

**Credit is not issued until the return is approved.** A credit note is a
promise by the supplier to refund the pharmacy; it is not money until
someone with the authority to accept the return has accepted it. So
`credit_note_number` and `credit_issued_at` stay null while the return is
`pending`, and are written only on approval.

`reason_code` is one of five controlled values — `expired`, `damaged`,
`wrong_item`, `quality_issue`, `over_stock`. It is a controlled list in the
schema, not free text, because the reason drives which disposition each
line may take and what the supplier is told.

The status vocabulary is shared with sales returns (DEC-18): `pending`,
`approved`, `rejected`, `completed`.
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
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The return lifecycle.
RETURN_STATUS_PENDING = "pending"
RETURN_STATUS_APPROVED = "approved"
RETURN_STATUS_REJECTED = "rejected"
RETURN_STATUS_COMPLETED = "completed"

RETURN_STATUSES = (
    RETURN_STATUS_PENDING,
    RETURN_STATUS_APPROVED,
    RETURN_STATUS_REJECTED,
    RETURN_STATUS_COMPLETED,
)

#: The five controlled reasons (data-dictionary §6.8).
REASON_EXPIRED = "expired"
REASON_DAMAGED = "damaged"
REASON_WRONG_ITEM = "wrong_item"
REASON_QUALITY_ISSUE = "quality_issue"
REASON_OVER_STOCK = "over_stock"

RETURN_REASON_CODES = (
    REASON_EXPIRED,
    REASON_DAMAGED,
    REASON_WRONG_ITEM,
    REASON_QUALITY_ISSUE,
    REASON_OVER_STOCK,
)


class PurchaseReturn(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "purchase_returns"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','approved','rejected','completed')", name="status"
        ),
        CheckConstraint(
            "reason_code IN ('expired','damaged','wrong_item','quality_issue',"
            "'over_stock')",
            name="reason_code",
        ),
        CheckConstraint("total_amount >= 0", name="total_amount"),
        Index("uq_purchase_returns_return_number", "return_number", unique=True),
        Index(
            "uq_purchase_returns_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
        Index("ix_purchase_returns_purchase_id", "purchase_id"),
        Index("ix_purchase_returns_status", "status"),
    )

    #: `PR-{YYYY}-{NNNN}`. Server-minted.
    return_number: Mapped[str] = mapped_column(String(30), nullable=False)
    purchase_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("purchases.id", ondelete="RESTRICT"), nullable=False
    )
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=RETURN_STATUS_PENDING
    )
    return_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason_code: Mapped[str] = mapped_column(String(40), nullable=False)
    reason_note: Mapped[str | None] = mapped_column(Text)
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: The supplier's credit note reference. Null until approval.
    credit_note_number: Mapped[str | None] = mapped_column(String(60))
    #: When the credit was actually issued. Null until approval.
    credit_issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    approved_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
