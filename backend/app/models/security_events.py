"""`security_events` — the authentication and security event log.

Append-only, like `audit_logs`, but kept separate because the two carry
different retention and alerting rules: a security event should page
someone, an audit row is evidence (data-dictionary §13.6).
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class SecurityEvent(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "security_events"

    __table_args__ = (
        CheckConstraint(
            "severity IN ('info','warning','critical')",
            name="severity",
        ),
        Index(
            "ix_security_events_event_type_occurred_at",
            "event_type",
            text("occurred_at DESC"),
        ),
        Index(
            "ix_security_events_staff_member_id_occurred_at",
            "staff_member_id",
            text("occurred_at DESC"),
        ),
        Index(
            "ix_security_events_ip_address_occurred_at",
            "ip_address",
            text("occurred_at DESC"),
        ),
    )

    # The composite index above covers `event_type`.
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)

    # The subject of the event.
    #
    # Soft references, deliberately not foreign keys: this table is
    # append-only, and an FK's `ON DELETE SET NULL` would implement a
    # staff-member delete as an UPDATE here — which the append-only
    # trigger forbids, and which would rewrite evidence besides. A
    # security event must survive its subject exactly as it was written.
    staff_member_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    # Who triggered it, when that is somebody else.
    actor_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)

    severity: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="info"
    )

    # The identifier submitted, for a failed login.
    identifier: Mapped[str | None] = mapped_column(String(255))

    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(Text)

    device_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)

    # The column is named `metadata` in the data dictionary, but `metadata` is
    # reserved by SQLAlchemy's declarative base. The attribute is therefore
    # `event_metadata` and the column name is stated explicitly.
    event_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, server_default="{}"
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
