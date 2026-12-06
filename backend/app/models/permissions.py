"""`permissions` — the canonical permission catalogue.

Seeded from `app/core/permissions.py`, which is the single source of truth.
The `permission_key` is the contract with the frontend and with the
`RequirePermission` dependency.

`group_key` is the first dotted segment of the key, stored so that the
settings screen can group permissions without parsing every key.
"""

from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class Permission(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "permissions"

    permission_key: Mapped[str] = mapped_column(
        String(80), nullable=False, unique=True, index=True
    )
    group_key: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    # Sensitive permissions are audited on grant and revoke.
    is_sensitive: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
