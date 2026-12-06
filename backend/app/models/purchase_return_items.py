"""`purchase_return_items` — the lines of a purchase return.

Each line names the **batch** being returned, because a return is physical
goods, not a quantity.

`disposition` says what happens to the stock:

| Value | Effect |
|---|---|
| `supplier` | Goes back to the supplier. No stock movement. |
| `restock` | Returns to sellable stock. A `purchase_return` movement with a **positive** delta. |
| `quarantine` | Held but not sellable. The batch's `status` becomes `quarantined`. |
| `dispose` | Destroyed. No stock movement. |

`restock_quantity` is **per item** (DEC-18) and may be less than
`quantity`: part of a returned line may go back on the shelf while the rest
goes back to the supplier.
"""

import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

#: The dispositions (data-dictionary §6.9).
DISPOSITION_SUPPLIER = "supplier"
DISPOSITION_RESTOCK = "restock"
DISPOSITION_QUARANTINE = "quarantine"
DISPOSITION_DISPOSE = "dispose"

RETURN_DISPOSITIONS = (
    DISPOSITION_SUPPLIER,
    DISPOSITION_RESTOCK,
    DISPOSITION_QUARANTINE,
    DISPOSITION_DISPOSE,
)


class PurchaseReturnItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "purchase_return_items"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("unit_cost >= 0", name="unit_cost"),
        CheckConstraint("line_total >= 0", name="line_total"),
        CheckConstraint(
            "restock_quantity >= 0 AND restock_quantity <= quantity",
            name="restock_quantity",
        ),
        CheckConstraint(
            "disposition IN ('supplier','restock','quarantine','dispose')",
            name="disposition",
        ),
        Index("ix_purchase_return_items_purchase_return_id", "purchase_return_id"),
        Index("ix_purchase_return_items_batch_id", "batch_id"),
    )

    purchase_return_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("purchase_returns.id", ondelete="CASCADE"), nullable=False
    )
    purchase_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("purchase_items.id", ondelete="SET NULL"), nullable=True
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )
    #: The batch being returned.
    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicine_batches.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: The quantity going back into sellable stock.
    restock_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, server_default="0"
    )
    disposition: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=DISPOSITION_SUPPLIER
    )
