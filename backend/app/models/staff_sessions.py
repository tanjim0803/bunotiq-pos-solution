"""`staff_sessions` — opaque server-side sessions.

The stored value is a **hash**, never the raw token. The raw token lives
only in the client's `HttpOnly` cookie and is never written to a log line
or returned in a response body.

Both timeouts are enforced server-side against `last_seen_at` and
`expires_at`, not by a cookie lifetime — a cookie expiry is a hint to the
browser, not a guarantee (api-contracts §2.1, data-dictionary §4.6).
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class StaffSession(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "staff_sessions"

    __table_args__ = (
        CheckConstraint("expires_at > issued_at", name="expires_at"),
        Index("ix_staff_sessions_staff_member_id", "staff_member_id"),
        Index("ix_staff_sessions_expires_at", "expires_at"),
    )

    staff_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=False
    )

    # SHA-256 hex digest of the session token.
    token_hash: Mapped[str] = mapped_column(
        String(128), nullable=False, unique=True, index=True
    )

    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # The previous session, for the rotation lineage.
    rotated_from_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_sessions.id", ondelete="SET NULL"), nullable=True
    )

    # Personal data. Never logged, never returned by an endpoint.
    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(Text)

    device_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL"), nullable=True
    )

    # NULL = a live session.
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_reason: Mapped[str | None] = mapped_column(String(80))
