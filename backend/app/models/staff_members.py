"""`staff_members` — the staff accounts.

A disabled member keeps their history but cannot authenticate. Deletion is a
soft delete (`deleted_at`), so a sale posted by someone who has since left
still points at a real row.

`password_hash` never leaves the server. The bootstrap owner account is
created through the CLI (`python -m app.cli create-owner`), so there is no
hardcoded password in source control (F-84).
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class StaffMember(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "staff_members"

    __table_args__ = (
        CheckConstraint(
            "status IN ('active','inactive','disabled')",
            name="status",
        ),
        CheckConstraint(
            "language IN ('en','bn')",
            name="language",
        ),
        # A soft-deleted account releases its email and username, so the same
        # person can be re-created later. The partial indexes are named apart
        # from the plain unique constraints, which enforce the same
        # uniqueness over the whole table.
        Index(
            "uq_staff_members_one_email",
            "email",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_staff_members_one_username",
            "username",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND username IS NOT NULL"),
        ),
        Index("ix_staff_members_status", "status"),
    )

    staff_code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    username: Mapped[str | None] = mapped_column(String(80), unique=True)
    phone: Mapped[str | None] = mapped_column(String(30))

    # Argon2id hash. Never returned by any endpoint.
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    password_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    language: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="en"
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="active"
    )

    # The bootstrap owner. Cannot be demoted away entirely.
    is_owner: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    # Mirrors `staff_2fa` for cheap reads.
    two_factor_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    notification_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default="{}"
    )

    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_by: Mapped[Any] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )

    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
