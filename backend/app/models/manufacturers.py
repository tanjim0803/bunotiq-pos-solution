"""`manufacturers` — the manufacturing companies.

A batch references its manufacturer, so the same medicine may be supplied by
different manufacturers under different batch numbers
(data-dictionary §5.5).
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class Manufacturer(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "manufacturers"

    __table_args__ = (
        Index(
            "uq_manufacturers_one_code",
            "code",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_manufacturers_name", "name"),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    country: Mapped[str | None] = mapped_column(String(80))
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
