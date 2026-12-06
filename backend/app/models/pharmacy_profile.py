"""`pharmacy_profile` — the identity printed on receipts and invoices.

Single-row table, seeded by the migration. `nid_number` is PII and is
excluded from every response schema (data-dictionary §3.1).
"""

from sqlalchemy import CHAR, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class PharmacyProfile(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "pharmacy_profile"

    __table_args__ = (
        # Only one profile row is permitted.
        UniqueConstraint("pharmacy_name", name="uq_pharmacy_profile_pharmacy_name"),
    )

    pharmacy_name: Mapped[str] = mapped_column(String(200), nullable=False)
    trade_name: Mapped[str | None] = mapped_column(String(200))
    address_line1: Mapped[str | None] = mapped_column(String(200))
    address_line2: Mapped[str | None] = mapped_column(String(200))
    area: Mapped[str | None] = mapped_column(String(120))
    city: Mapped[str | None] = mapped_column(String(120))
    postal_code: Mapped[str | None] = mapped_column(String(20))
    country_code: Mapped[str] = mapped_column(
        CHAR(2), nullable=False, server_default="BD"
    )
    phone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(255))
    license_number: Mapped[str | None] = mapped_column(String(100))
    logo_url: Mapped[str | None] = mapped_column(String(500))
    owner_name: Mapped[str | None] = mapped_column(String(200))
    owner_signature_url: Mapped[str | None] = mapped_column(String(500))
    nid_number: Mapped[str | None] = mapped_column(String(50))
