"""`units` — the units of measure.

A unit is either a **base unit** (the countable one — piece, tablet) or a
**packaging unit** (box, strip, bottle). `base_unit` and `is_packaging` are
separate flags because a bottle is packaging but a sachet is neither
(data-dictionary §5.3).

Conversions between units are **per medicine**, never global — see
`medicine_unit_conversions`.
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class Unit(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "units"

    __table_args__ = (
        Index(
            "uq_units_one_code",
            "code",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_units_name", "name"),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    base_unit: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_packaging: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
