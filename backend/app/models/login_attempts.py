"""`login_attempts` — every login attempt, successful or not.

The table feeds rate limiting and the security log. The response for a
wrong password and an unknown identifier is identical to the caller; the
distinction recorded here is for the owner, not the attacker
(data-dictionary §4.7).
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
    text,
)
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPrimaryKeyMixin


class LoginAttempt(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "login_attempts"

    __table_args__ = (
        CheckConstraint(
            "outcome IN ('success','invalid_credentials','locked',"
            "'unknown_user','two_factor_required','inactive')",
            name="outcome",
        ),
        Index(
            "ix_login_attempts_identifier_attempted_at",
            "identifier",
            text("attempted_at DESC"),
        ),
        Index(
            "ix_login_attempts_ip_address_attempted_at",
            "ip_address",
            text("attempted_at DESC"),
        ),
    )

    # NULL when the identifier named no account.
    staff_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )

    # The email or username that was submitted.
    identifier: Mapped[str] = mapped_column(String(255), nullable=False)

    outcome: Mapped[str] = mapped_column(String(20), nullable=False)

    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(Text)
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL"), nullable=True
    )

    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
