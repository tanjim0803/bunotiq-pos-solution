"""`number_sequences` — the server-side business-number allocator.

Every business document number is minted here, never by the client. The
offline client receives its number after sync (data-dictionary §3.5).

Allocation takes a row lock (`SELECT ... FOR UPDATE`) so that two terminals
never mint the same invoice number.
"""

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class NumberSequence(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "number_sequences"

    __table_args__ = (
        CheckConstraint("next_value > 0", name="next_value"),
        CheckConstraint("padding_width BETWEEN 1 AND 12", name="padding_width"),
        CheckConstraint(
            "period_format IN ('none','year','yearmonth')", name="period_format"
        ),
        UniqueConstraint("sequence_key", name="uq_number_sequences_sequence_key"),
    )

    sequence_key: Mapped[str] = mapped_column(String(60), nullable=False)
    prefix: Mapped[str] = mapped_column(String(20), nullable=False)
    period_format: Mapped[str] = mapped_column(String(20), nullable=False)
    current_value: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default="0"
    )
    period_key: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default=""
    )
    next_value: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default="1"
    )
    padding_width: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="4"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
