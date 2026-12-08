"""`quotations` and `quotation_items` — a priced offer that is not a sale.

**A quotation is a priced draft. It reserves no stock and posts nothing to
the ledger** (DEC-14). The two are told apart deliberately:

- a **quotation** records a price offered to a customer who has not bought;
- an **invoice** records a sale that happened.

A month of unanswered quotations must not hold the shop's shelves, so
nothing here touches `stock_levels` or `stock_movements`. The line's
`available_quantity` is a **display snapshot** taken at quote time — it is
not a reservation and not a live figure.

**The lines carry snapshots.** The medicine name, the unit price, the tax
rate and the discount are recorded on the line, because the printed quote
must render what the customer was told. A price change tomorrow must not
rewrite yesterday's quote.

**The money is the server's.** `subtotal`, `discount_total`, `tax_total`
and `grand_total` are computed by `pricing_service` from the batch's
price and the resolved tax rule. A client-sent total is ignored and
recomputed, never compared (ACC-16).

**A quotation is not append-only.** Its status moves — `draft → sent →
accepted` — so it cannot carry the blanket `bunotiq_append_only()` guard
that the stock documents carry. It carries a **restricted** trigger
instead: the money columns are immutable once the quotation has left
`draft`, and only the documented status transitions are permitted. The
rule is stated in the migration's own comment.

**The status vocabulary** is the data dictionary's (§9.6):

| Status | Meaning |
|---|---|
| `draft` | Being written. Editable. |
| `sent` | Offered to the customer. Awaiting an answer. |
| `accepted` | The customer took it. Convertible to a sale. |
| `rejected` | The customer declined it. |
| `expired` | Its `valid_until` has passed. |
| `converted` | It became a sale. `converted_sale_id` names the sale. |

**`converted` is in the dictionary's `CHECK` but not in the plan's list.**
The plan enumerated five statuses; the table needs a sixth, because a
quotation that has been converted has left the accepted state and the
record has to say where it went. `converted_sale_id` already exists for
exactly that, so the status follows it.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import (
    Base,
    CreatedAtMixin,
    TimestampAndUpdateMixin,
    UUIDPrimaryKeyMixin,
)

#: The quotation lifecycle.
STATUS_DRAFT = "draft"
STATUS_SENT = "sent"
STATUS_ACCEPTED = "accepted"
STATUS_REJECTED = "rejected"
STATUS_EXPIRED = "expired"
STATUS_CONVERTED = "converted"

QUOTATION_STATUSES = (
    STATUS_DRAFT,
    STATUS_SENT,
    STATUS_ACCEPTED,
    STATUS_REJECTED,
    STATUS_EXPIRED,
    STATUS_CONVERTED,
)

#: The statuses a quotation may be **edited** in. A draft is a document
#: being written; anything else is a statement the shop has made.
EDITABLE_STATUSES = (STATUS_DRAFT,)

#: The statuses a quotation may be **converted** to a sale from. An
#: accepted quote is the customer saying yes; the rest are not.
CONVERTIBLE_STATUSES = (STATUS_ACCEPTED,)


class Quotation(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "quotations"

    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','sent','accepted','rejected','expired','converted')",
            name="status",
        ),
        CheckConstraint("grand_total >= 0", name="grand_total"),
        CheckConstraint("subtotal >= 0", name="subtotal"),
        CheckConstraint("discount_total >= 0", name="discount_total"),
        CheckConstraint("tax_total >= 0", name="tax_total"),
        Index("uq_quotations_quotation_number", "quotation_number", unique=True),
        Index("ix_quotations_customer_id", "customer_id"),
        Index("ix_quotations_status_quotation_date", "status", "quotation_date"),
    )

    #: `QUO-{YYYY}-{NNNN}`. Server-minted from `number_sequences`.
    quotation_number: Mapped[str] = mapped_column(String(30), nullable=False)

    #: The customer the quote is for. Nullable — a walk-in quote has no
    #: customer record yet.
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )

    #: Where the quote was raised.
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=STATUS_DRAFT
    )

    #: The business day the quotation belongs to (Asia/Dhaka).
    quotation_date: Mapped[date] = mapped_column(Date, nullable=False)

    #: The last day the quote is good for. Past this it is `expired`.
    valid_until: Mapped[date | None] = mapped_column(Date)

    #: The currency the quote was priced in.
    currency_code: Mapped[str] = mapped_column(
        CHAR(3), nullable=False, server_default="BDT"
    )

    #: Sum of the line totals before tax and before the quote discount.
    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    #: The discount, line and quote level together.
    discount_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    #: The tax, resolved from `tax_rules`.
    tax_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    #: The total the customer was quoted.
    grand_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: The sale this quotation became. Null until it is converted.
    converted_sale_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sales.id", ondelete="SET NULL"), nullable=True
    )

    notes: Mapped[str | None] = mapped_column(Text)
    #: The terms printed on the quote.
    terms: Mapped[str | None] = mapped_column(Text)
    #: Why the customer declined, when they did.
    #:
    #: This is **not** part of the quoted terms, so it has its own
    #: column rather than being written into `notes`. `notes` is
    #: frozen once the quotation leaves `draft` — it is one of the
    #: things the customer was told — while the rejection reason is
    #: the record of what the customer said afterwards. Freezing the
    #: customer's answer would lose it, and letting it write into
    #: `notes` would let a rejection rewrite the quoted terms.
    rejection_reason: Mapped[str | None] = mapped_column(Text)

    #: Who raised the quotation.
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )

    #: When the quote was sent to the customer.
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    #: When the customer answered.
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    #: When the quote was converted into a sale.
    converted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QuotationItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "quotation_items"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("unit_price >= 0", name="unit_price"),
        CheckConstraint(
            "discount_percent >= 0 AND discount_percent <= 100",
            name="discount_percent",
        ),
        CheckConstraint("tax_rate >= 0 AND tax_rate <= 1", name="tax_rate"),
        CheckConstraint("discount_amount >= 0", name="discount_amount"),
        CheckConstraint("tax_amount >= 0", name="tax_amount"),
        CheckConstraint("line_total >= 0", name="line_total"),
        Index("ix_quotation_items_quotation_id", "quotation_id"),
        Index("ix_quotation_items_medicine_id", "medicine_id"),
        Index("ix_quotation_items_batch_id", "batch_id"),
    )

    quotation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quotations.id", ondelete="CASCADE"), nullable=False
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )
    #: The batch quoted, when one was named. A quote may be raised for a
    #: medicine without pinning a batch.
    batch_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("medicine_batches.id", ondelete="RESTRICT"), nullable=True
    )

    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False
    )

    #: The price the customer was quoted. The server's figure.
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    #: The discount, as a **percentage number** — `10.0000` is 10%.
    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(7, 4), nullable=False, server_default="0"
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: The rate applied, as a **ratio** — `0.1500` is 15%. A snapshot of
    #: the rule at quote time.
    tax_rate: Mapped[Decimal] = mapped_column(
        Numeric(7, 4), nullable=False, server_default="0"
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )

    #: quantity x unit_price - discount + tax
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    #: The name as quoted. A later rename does not rewrite the quote.
    medicine_name_snapshot: Mapped[str] = mapped_column(String(250), nullable=False)

    #: What the shelf held when the quote was raised. **A display
    #: snapshot, not a reservation and not a live figure.** A quotation
    #: reserves no stock (DEC-14).
    available_quantity: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 3), server_default="0"
    )

    notes: Mapped[str | None] = mapped_column(Text)
    #: The original position in the quote.
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
