"""`medicine_barcodes` — the barcode numbers a medicine answers to.

A barcode is **unique server-wide** across all medicines, not per medicine,
so a scan can resolve straight to one row without knowing the medicine
first.

The frontend's barcode SVG is decorative — FNV-1a plus an LCG, which no
scanner can read (F-39). The server stores the real value; the UI renders
the stored value or generates a genuinely scannable code
(data-dictionary §5.7).
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class MedicineBarcode(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "medicine_barcodes"

    __table_args__ = (
        CheckConstraint(
            "barcode_type IN ('ean13','ean8','upc_a','code128','qr')",
            name="barcode_type",
        ),
        # A soft-deleted barcode releases its value, so the same printed code
        # can be attached to a different medicine later.
        Index(
            "uq_medicine_barcodes_one_barcode",
            "barcode",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_medicine_barcodes_medicine_id", "medicine_id"),
    )

    medicine_id: Mapped[str] = mapped_column(
        ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False
    )
    barcode: Mapped[str] = mapped_column(String(100), nullable=False)
    barcode_type: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="ean13"
    )
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
