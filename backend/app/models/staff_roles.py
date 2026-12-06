"""`staff_roles` — which roles a staff member holds.

Changing a role revokes the member's sessions (F-03), so the change takes
effect immediately rather than at their next login.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPrimaryKeyMixin


class StaffRole(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "staff_roles"

    __table_args__ = (
        UniqueConstraint(
            "staff_member_id",
            "role_id",
            name="uq_staff_roles_staff_member_id_role_id",
        ),
        Index("ix_staff_roles_role_id", "role_id"),
    )

    staff_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=False
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="CASCADE"), nullable=False
    )
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
