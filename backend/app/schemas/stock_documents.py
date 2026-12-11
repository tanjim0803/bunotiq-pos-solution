"""The request and response bodies for the three stock write documents.

**The quantities and the money travel as strings**, the way every other
figure in this API travels. A money-shaped number that goes through
`JSON.parse` is a float, and a float does not survive the round trip
through a database that holds `NUMERIC(14,2)`. A quantity is a whole
number of units — `10`, never `10.000`.

**The request bodies are `extra="forbid"`.** A request naming a field the
server does not have — a typo like `batch` instead of `batch_id`, or a
client trying to send `quantity_before` — is refused at the edge with a
`422`, rather than being silently dropped. A silently-dropped field is
the worst outcome available: the caller is told the change was applied
and it was not.

**`quantity_before` and `quantity_after` are not in the request.** They
are recomputed server-side from the locked `stock_levels` row, and a
client that sent its own would be asking the server to believe a number
it can check (api-contracts §4.3).
"""

import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

# --- adjustments ---------------------------------------------------------


class StockAdjustmentItemCreate(BaseModel):
    """One line of an adjustment.

    `quantity` is the **magnitude** of the change and is positive. The
    direction comes from the adjustment's `adjustment_type`: `addition`
    and `restock` increase the quantity, `subtraction`, `expiry` and
    `damage` decrease it.

    A client that sent a negative quantity would be asking the server to
    work out whether it means "remove two" or "add minus two", and the
    answer would depend on the type. Two readings of one field is how a
    sign error becomes a stock error.
    """

    model_config = ConfigDict(extra="forbid")

    medicine_id: uuid.UUID
    batch_id: uuid.UUID
    quantity: int = Field(gt=0, description="The magnitude of the change.")
    reason_note: str | None = Field(default=None, max_length=500)


class StockAdjustmentCreate(BaseModel):
    """Post a stock adjustment."""

    model_config = ConfigDict(extra="forbid")

    location_id: uuid.UUID
    #: One of `addition`, `subtraction`, `expiry`, `damage`, `restock`.
    adjustment_type: str = Field(
        min_length=1,
        max_length=30,
        description="The kind of adjustment. It decides the direction.",
    )
    #: One of the six controlled reasons. Mandatory — an adjustment
    #: without a reason is a silent change to a stock figure.
    reason_code: str = Field(min_length=1, max_length=40)
    reason_note: str | None = Field(default=None, max_length=500)
    business_date: date | None = Field(
        default=None,
        description="The business day. Defaults to today in Asia/Dhaka.",
    )
    items: list[StockAdjustmentItemCreate] = Field(min_length=1)


class StockAdjustmentItemSummary(BaseModel):
    """One line of a posted adjustment."""

    medicine_id: uuid.UUID
    medicine_name: str | None = None
    batch_id: uuid.UUID
    quantity: str
    quantity_before: str
    quantity_after: str
    unit_cost: str
    total_value: str
    reason_note: str | None = None


class StockAdjustmentSummary(BaseModel):
    """One adjustment, without its lines."""

    id: uuid.UUID
    adjustment_number: str
    status: str
    adjustment_type: str
    reason_code: str
    reason_note: str | None = None
    location_id: uuid.UUID
    location_name: str | None = None
    business_date: str
    total_quantity: str
    total_value: str
    created_by: uuid.UUID
    approved_by: uuid.UUID | None = None
    created_at: str


class StockAdjustmentDetail(StockAdjustmentSummary):
    """One adjustment, with its lines."""

    items: list[StockAdjustmentItemSummary] = Field(default_factory=list)


# --- transfers -----------------------------------------------------------


class StockTransferItemCreate(BaseModel):
    """One line of a transfer."""

    model_config = ConfigDict(extra="forbid")

    medicine_id: uuid.UUID
    batch_id: uuid.UUID
    quantity: int = Field(gt=0)
    unit_id: uuid.UUID


class StockTransferCreate(BaseModel):
    """Create a stock transfer."""

    model_config = ConfigDict(extra="forbid")

    from_location_id: uuid.UUID
    to_location_id: uuid.UUID
    transfer_date: date | None = Field(
        default=None,
        description="The business day. Defaults to today in Asia/Dhaka.",
    )
    items: list[StockTransferItemCreate] = Field(min_length=1)
    notes: str | None = Field(default=None, max_length=500)


class StockTransferItemSummary(BaseModel):
    """One line of a transfer."""

    medicine_id: uuid.UUID
    medicine_name: str | None = None
    batch_id: uuid.UUID
    quantity: str
    quantity_received: str
    unit_id: uuid.UUID
    unit_cost: str
    line_total: str


class StockTransferSummary(BaseModel):
    """One transfer, without its lines."""

    id: uuid.UUID
    transfer_number: str
    status: str
    from_location_id: uuid.UUID
    from_location_name: str | None = None
    to_location_id: uuid.UUID
    to_location_name: str | None = None
    transfer_date: str
    dispatched_at: str | None = None
    received_at: str | None = None
    total_quantity: str
    total_value: str
    notes: str | None = None
    created_by: uuid.UUID
    created_at: str


class StockTransferDetail(StockTransferSummary):
    """One transfer, with its lines."""

    items: list[StockTransferItemSummary] = Field(default_factory=list)


# --- counts --------------------------------------------------------------


class StockCountItemCreate(BaseModel):
    """One line of a count.

    `counted_quantity` is **optional on purpose**. A line the operator
    never reached carries `null`, and posting it leaves the shelf's stock
    alone. A line counted as zero carries `0`, and posting it takes the
    stock off the shelf.
    """

    model_config = ConfigDict(extra="forbid")

    medicine_id: uuid.UUID
    batch_id: uuid.UUID
    counted_quantity: int | None = Field(
        default=None,
        ge=0,
        description="What was physically counted. Null means not counted.",
    )
    note: str | None = Field(default=None, max_length=500)


class StockCountCreate(BaseModel):
    """Open a stock count."""

    model_config = ConfigDict(extra="forbid")

    location_id: uuid.UUID
    count_date: date | None = Field(
        default=None,
        description="The business day. Defaults to today in Asia/Dhaka.",
    )
    items: list[StockCountItemCreate] = Field(min_length=1)
    notes: str | None = Field(default=None, max_length=500)


class StockCountItemSummary(BaseModel):
    """One line of a count."""

    medicine_id: uuid.UUID
    medicine_name: str | None = None
    batch_id: uuid.UUID
    #: The system's quantity, snapshotted when the count was posted.
    expected_quantity: str
    #: What was physically counted. **Null means not counted.**
    counted_quantity: str | None = None
    variance_quantity: str
    unit_cost: str
    variance_value: str
    note: str | None = None


class StockCountSummary(BaseModel):
    """One count, without its lines."""

    id: uuid.UUID
    count_number: str
    status: str
    location_id: uuid.UUID
    location_name: str | None = None
    count_date: str
    counted_by: uuid.UUID | None = None
    posted_by: uuid.UUID | None = None
    posted_at: str | None = None
    total_variance_quantity: str
    total_variance_value: str
    notes: str | None = None
    created_at: str


class StockCountDetail(StockCountSummary):
    """One count, with its lines."""

    items: list[StockCountItemSummary] = Field(default_factory=list)
