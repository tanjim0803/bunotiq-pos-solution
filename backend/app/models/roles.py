"""`roles` — the role definitions.

Five roles ship: `administrator`, `pharmacist`, `cashier`, `inventory-clerk`
and `manager`.

`role_key` is the kebab-case identifier the rest of the system uses. The
display label lives in the frontend's message catalogue, not in the
database, so that it follows the UI language while the key does not
(data-dictionary §4.2).
"""

from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class Role(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "roles"

    role_key: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    # System roles cannot be deleted.
    is_system: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
