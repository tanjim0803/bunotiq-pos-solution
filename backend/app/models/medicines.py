"""`medicines` — the medicine master record.

The centre of the catalogue. Two things about it are easy to get wrong and
are worth stating plainly:

- `generic_name` is the **INN name** ("Amoxicillin"). `form_id` is the
  **dosage form** ("Capsule"). They are different things and never share a
  field (F-29).
- `medicine_code` is **server-minted** from `number_sequences`
  (`MED-{NNNN}`). The client never sends one.

`search_text` is a generated `TSVECTOR` over the name, the generic name,
the SKU, the brand and the category, so the POS search covers every field
the contract names — not the three it happens to cover today (F-10). The
barcode side is an exact unique lookup on `medicine_barcodes`, not a
text match.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class Medicine(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "medicines"

    __table_args__ = (
        CheckConstraint("pack_size > 0", name="pack_size"),
        CheckConstraint("default_purchase_price >= 0", name="default_purchase_price"),
        CheckConstraint("default_selling_price >= 0", name="default_selling_price"),
        CheckConstraint("reorder_level >= 0", name="reorder_level"),
        # A soft-deleted medicine keeps its code reserved, so the same SKU
        # cannot be handed to a different medicine later.
        Index(
            "uq_medicines_one_code",
            "medicine_code",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_medicines_name", "name"),
        Index("ix_medicines_generic_name", "generic_name"),
        Index("ix_medicines_category_id", "category_id"),
        Index("ix_medicines_brand_id", "brand_id"),
        Index("ix_medicines_is_active", "is_active"),
        # The GIN index over the generated search vector. The trigger that
        # fills `search_text` is created by the migration; the index is
        # declared here so that autogenerate sees it.
        Index(
            "ix_medicines_search_text",
            "search_text",
            postgresql_using="gin",
        ),
    )

    medicine_code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    generic_name: Mapped[str | None] = mapped_column(String(250))
    strength: Mapped[str | None] = mapped_column(String(60))

    form_id: Mapped[str | None] = mapped_column(
        ForeignKey("medicine_forms.id", ondelete="SET NULL"), nullable=True
    )
    brand_id: Mapped[str | None] = mapped_column(
        ForeignKey("brands.id", ondelete="SET NULL"), nullable=True
    )
    category_id: Mapped[str | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    manufacturer_id: Mapped[str | None] = mapped_column(
        ForeignKey("manufacturers.id", ondelete="SET NULL"), nullable=True
    )

    base_unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )
    sale_unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )

    pack_size: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="1"
    )
    requires_prescription: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_controlled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_narcotic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    reorder_level: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )
    default_purchase_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    default_selling_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    default_mrp: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    tax_rule_id: Mapped[str | None] = mapped_column(
        ForeignKey("tax_rules.id", ondelete="SET NULL"), nullable=True
    )

    # The generated search vector. The migration creates the trigger that
    # fills it; the model only declares the column.
    search_text: Mapped[Any] = mapped_column(TSVECTOR, nullable=True)

    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    created_by: Mapped[str | None] = mapped_column(
        ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
