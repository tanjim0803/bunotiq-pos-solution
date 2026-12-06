"""`cash_registers` — the physical drawers a sale can be rung up against.

One register per terminal, one open session per register at a time (DEC-15).

A **cash** sale with no open session is rejected with
`sale.register_session_required` — it is not silently untracked. A cash
movement that is never recorded against a drawer is cash the owner cannot
reconcile.
"""

from sqlalchemy import Boolean, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class CashRegister(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "cash_registers"

    __table_args__ = (
        Index("uq_cash_registers_one_code", "code", unique=True),
        Index("ix_cash_registers_location_id", "location_id"),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    location_id: Mapped[str] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
