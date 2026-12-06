"""`staff_2fa` — TOTP two-factor enrolment.

The secret is stored **encrypted** at rest, not hashed: the server has to
read it back to generate and verify codes. `app.core.crypto.seal` does the
encryption, keyed from the `SECRET` setting.

2FA is disabled by default and toggled per member from settings (F-06).
`secret_encrypted` and `recovery_codes_hash` never appear in a response
schema.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class StaffTwoFactor(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "staff_2fa"

    __table_args__ = (
        UniqueConstraint(
            "staff_member_id",
            name="uq_staff_2fa_staff_member_id",
        ),
    )

    staff_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=False
    )

    # The encrypted TOTP secret. Never returned by an endpoint.
    secret_encrypted: Mapped[str] = mapped_column(Text, nullable=False)

    algorithm: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="SHA1"
    )
    digits: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="6"
    )
    period_seconds: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="30"
    )

    # Activated only after a successful verification.
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    # Hashed single-use recovery codes.
    recovery_codes_hash: Mapped[str | None] = mapped_column(Text)

    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
