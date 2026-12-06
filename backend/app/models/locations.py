"""`locations` — the stock locations.

The schema supports many; the UI ships single-location (DEC-11). One location
is seeded as the default (data-dictionary §3.6).
"""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class Location(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "locations"

    __table_args__ = (
        CheckConstraint("type IN ('store','warehouse')", name="type"),
        # At most one default location, so that the POS always has exactly one
        # place to sell from.
        Index(
            "uq_locations_one_default",
            "is_default",
            unique=True,
            postgresql_where=text("is_default"),
        ),
    )

    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    type: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="store"
    )
    address: Mapped[str | None] = mapped_column(Text)
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
