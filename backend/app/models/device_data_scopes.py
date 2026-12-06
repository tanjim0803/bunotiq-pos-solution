"""`device_data_scopes` — what a device is permitted to pull.

The scope is the **enforcement point** for the offline data rules. Pull is
scoped by the caller's permissions anyway, and the scope narrows that
further:

- `full` — the whole resource type.
- `minimal` — only the fields the offline workflows need.
- `none` — the device may not pull this resource type at all.

`include_phi` is the enforcement point for F-110: **clinical notes,
attachments and prescription images are never cached offline in v1.** It
defaults to `false`, and turning it on requires a role that holds
`prescriptions.clinical_notes.view`.

The unique key is `(device_id, resource_type, staff_member_id)`. The
staff member is part of the key because a device may be bound to a specific
member — a shared till serves whoever signs in on it, but a tablet bound to
the pharmacist may carry a wider scope.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

#: The three scope levels (data-dictionary §13.4).
SCOPE_FULL = "full"
SCOPE_MINIMAL = "minimal"
SCOPE_NONE = "none"

SCOPE_LEVELS = (SCOPE_FULL, SCOPE_MINIMAL, SCOPE_NONE)


class DeviceDataScope(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "device_data_scopes"

    __table_args__ = (
        CheckConstraint(
            "scope_level IN ('full','minimal','none')",
            name="scope_level",
        ),
        UniqueConstraint(
            "device_id",
            "resource_type",
            "staff_member_id",
            name="uq_device_data_scopes_device_id_resource_type_staff_member_id",
        ),
    )

    device_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"), nullable=False
    )

    resource_type: Mapped[str] = mapped_column(String(40), nullable=False)

    scope_level: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=SCOPE_FULL
    )

    #: The bound staff member, when the device is bound to one.
    staff_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=True
    )

    #: Whether PHI may be pulled. **False by default** and never true in v1
    #: without a role holding the clinical-notes permission (F-110).
    include_phi: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    granted_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
