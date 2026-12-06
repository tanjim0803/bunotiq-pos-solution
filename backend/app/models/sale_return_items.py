"""`sale_return_items` — the lines of a return.

Every field is a **copy of the original sale line**, not a fresh price:
the unit price, the cost, the discount share and the tax share are read
from the `sale_items` snapshots. A return priced at today's price would not
be a refund of what the customer actually paid (ACC-7).

`restock_quantity` is approved **per item** (DEC-18). An item that is not
restocked is written off, and the two outcomes stay distinguishable in the
ledger: only a restocked item writes a `stock_movements` row.
"""

import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

#: The disposition vocabulary (data-dictionary §9.5).
DISPOSITION_RETURN_TO_STOCK = "return_to_stock"
DISPOSITION_QUARANTINE = "quarantine"
DISPOSITION_DISPOSE = "dispose"

DISPOSITIONS = (
    DISPOSITION_RETURN_TO_STOCK,
    DISPOSITION_QUARANTINE,
    DISPOSITION_DISPOSE,
)


class SaleReturnItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "sale_return_items"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint(
            "restock_quantity >= 0 AND restock_quantity <= quantity",
            name="restock_quantity",
        ),
        Index("ix_sale_return_items_sale_return_id", "sale_return_id"),
        Index("ix_sale_return_items_sale_item_id", "sale_item_id"),
    )

    sale_return_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sale_returns.id", ondelete="CASCADE"), nullable=False
    )
    sale_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sale_items.id", ondelete="RESTRICT"), nullable=False
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )
    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicine_batches.id", ondelete="RESTRICT"), nullable=False
    )

    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )

    #: The original unit price, copied from the sale line.
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    unit_cost_snapshot: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    #: The original discount share.
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    #: The original tax share.
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    #: The portion returning to sellable stock.
    restock_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )
    disposition: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="return_to_stock"
    )
    reason_note: Mapped[str | None] = mapped_column(Text)
