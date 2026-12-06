"""`staff_password_resets` — single-use password reset tokens.

api-contracts §2.4 requires that a reset token is stored **hashed** with a
30-minute lifetime, and §2.5 that it is single-use. The data dictionary has
no table for it, so this one is added here and the dictionary and the ERD
are updated to match.

The raw token is returned to the caller once and never stored. There is no
SMTP in v1, so `POST /auth/password/forgot` always answers `200` and the
token is retrieved by the owner through the CLI.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class StaffPasswordReset(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "staff_password_resets"

    __table_args__ = (
        Index("ix_staff_password_resets_staff_member_id", "staff_member_id"),
    )

    staff_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=False
    )

    # SHA-256 hex digest of the reset token.
    token_hash: Mapped[str] = mapped_column(
        String(128), nullable=False, unique=True, index=True
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # Set when the token is spent. A token with a `used_at` is spent.
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
