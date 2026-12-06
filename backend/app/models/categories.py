"""`categories` — the medicine categories.

A category may sit under a parent, so the list is a tree. Rows are
**soft-deleted**, never dropped: a historical sale line snapshots the
category name, and the sale must keep pointing at something real
(data-dictionary §5.1).
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class Category(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "categories"

    __table_args__ = (
        # A soft-deleted category releases its code, so the same code can be
        # re-used later for a different category.
        Index(
            "uq_categories_one_code",
            "code",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_categories_name", "name"),
        Index("ix_categories_parent_id", "parent_id"),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    parent_id: Mapped[str | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
