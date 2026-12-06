"""`sync_cursors` — the per-(device, resource) pull position.

A cursor records the highest **version** the device has pulled for one
resource type. The client sends its cursor on the next pull and the server
returns only what changed since.

The client records the new cursor **only after a successful apply**. If the
apply fails halfway, the cursor stays where it was and the next pull
re-delivers the same changes — which is the safe direction to fail.

One row per `(device_id, resource_type)`.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The resource types a device may pull (data-dictionary §13.3).
RESOURCE_MEDICINES = "medicines"
RESOURCE_BATCHES = "batches"
RESOURCE_STOCK = "stock"
RESOURCE_CUSTOMERS = "customers"
RESOURCE_SETTINGS = "settings"
RESOURCE_PERMISSIONS = "permissions"

RESOURCE_TYPES = (
    RESOURCE_MEDICINES,
    RESOURCE_BATCHES,
    RESOURCE_STOCK,
    RESOURCE_CUSTOMERS,
    RESOURCE_SETTINGS,
    RESOURCE_PERMISSIONS,
)


class SyncCursor(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "sync_cursors"

    __table_args__ = (
        UniqueConstraint(
            "device_id", "resource_type", name="uq_sync_cursors_device_id_resource_type"
        ),
    )

    device_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"), nullable=False
    )

    resource_type: Mapped[str] = mapped_column(String(40), nullable=False)

    #: The highest version pulled for this resource. Zero means nothing has
    #: been pulled yet.
    last_version: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default="0"
    )

    last_pulled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
