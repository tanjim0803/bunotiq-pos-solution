"""`devices` — the registered terminals.

A device is registered by a staff member, then approved by another
(permission `devices.approve`) before it may operate. Only an approved
device may operate offline.

Device identity is a **hashed credential**, never a browser fingerprint —
fingerprints are spoofable and unstable across browser updates
(data-dictionary §13.1).
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class Device(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "devices"

    __table_args__ = (
        CheckConstraint(
            "device_type IN ('pos','tablet','printer','other')",
            name="device_type",
        ),
        CheckConstraint(
            "status IN ('pending','active','revoked')",
            name="status",
        ),
        Index("ix_devices_status", "status"),
        Index("ix_devices_registered_by", "registered_by"),
    )

    device_name: Mapped[str] = mapped_column(String(120), nullable=False)
    device_type: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default="pos"
    )

    # Hash of the device credential. Never a browser fingerprint.
    device_key_hash: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True
    )

    serial_number: Mapped[str | None] = mapped_column(String(80))

    registered_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="pending", index=True
    )

    # Whether the device may operate offline.
    is_offline_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    revocation_reason: Mapped[str | None] = mapped_column(Text)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
