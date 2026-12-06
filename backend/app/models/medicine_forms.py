"""`medicine_forms` — the dosage forms.

This table exists to break a naming collision. `generic_name` (the INN name,
"Amoxicillin") and `form_id` (the dosage form, "Capsule") are different
things and must never share a field name. The POS today binds the generic
name to the dosage form and the inventory page binds it to the INN name
(F-29) — this table is what makes both impossible to get wrong
(data-dictionary §5.4).
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class MedicineForm(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "medicine_forms"

    __table_args__ = (
        Index(
            "uq_medicine_forms_one_code",
            "code",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_medicine_forms_name", "name"),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    is_unit_dispensed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
