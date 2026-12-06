"""`medicine_unit_conversions` — how many of one unit make one of another.

Conversions are **per medicine, never global**. A box of one medicine may
hold 20 tablets and a box of another 10, so a global conversion table would
be wrong the moment it was used (data-dictionary §5.8).

Cart validation rejects a line whose unit has no defined conversion for that
medicine (`unit_conversion.missing`).
"""

from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class MedicineUnitConversion(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "medicine_unit_conversions"

    __table_args__ = (
        CheckConstraint("factor > 0", name="factor"),
        CheckConstraint("from_unit_id <> to_unit_id", name="distinct_units"),
        UniqueConstraint(
            "medicine_id",
            "from_unit_id",
            "to_unit_id",
            name="uq_medicine_unit_conversions_medicine_from_to",
        ),
        Index("ix_medicine_unit_conversions_medicine_id", "medicine_id"),
    )

    medicine_id: Mapped[str] = mapped_column(
        ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False
    )
    from_unit_id: Mapped[str] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )
    to_unit_id: Mapped[str] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )
    factor: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    is_purchase_unit: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_sale_unit: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
