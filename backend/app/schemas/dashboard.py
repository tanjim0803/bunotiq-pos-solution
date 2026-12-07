"""The dashboard's response bodies.

Every field is **explicitly named**. The dashboard returns a wide
object, and a blanket "return the ORM object" would put the audit
columns, the internal identifiers and whatever the models grow next
year onto the wire.
"""

import datetime as dt
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class DashboardStats(BaseModel):
    """The headline figures."""

    today_sales: Decimal = Field(description="Today's net sales.")
    today_sales_count: int = Field(description="Today's number of sales.")
    today_average_ticket: Decimal = Field(description="Today's average sale.")
    month_sales: Decimal = Field(description="The month's net sales.")
    month_sales_count: int = Field(description="The month's number of sales.")
    month_average_ticket: Decimal = Field(description="The month's average sale.")
    outstanding_balance: Decimal = Field(
        description=(
            "What the shop's customers still owe. This is **not** revenue "
            "— it is credit the shop has extended."
        )
    )
    payables: Decimal = Field(description="What the shop owes its suppliers.")
    inventory_value: Decimal = Field(description="The stock on hand, at cost.")
    inventory_items: int = Field(description="The number of items on the shelves.")
    low_stock_count: int = Field(
        description="The number of items at or below their reorder level."
    )
    out_of_stock_count: int = Field(description="The number of items out of stock.")
    pending_prescriptions: int = Field(
        description="The prescriptions waiting to be dispensed."
    )
    expiring_batches: int = Field(
        description="The batches expiring within thirty days."
    )
    expiring_soon: int = Field(description="The batches expiring within seven days.")
    expiring_value: Decimal = Field(
        description="The value, at cost, of what is about to expire."
    )
    pending_purchase_orders: int = Field(
        description="The purchase orders waiting for review."
    )


class TrendPoint(BaseModel):
    """One point on the sales trend."""

    date: dt.date = Field(description="The day.")
    sales: Decimal = Field(description="The net sales on that day.")
    count: int = Field(description="The number of sales on that day.")


class TopMedicine(BaseModel):
    """One medicine in the top-selling list."""

    medicine_id: str
    name: str
    generic_name: str | None = None
    quantity_sold: Decimal
    total_sales: Decimal


class LowStockItem(BaseModel):
    """One item at or below its reorder level."""

    medicine_id: str
    name: str
    generic_name: str | None = None
    quantity_on_hand: Decimal
    quantity_available: Decimal
    reorder_level: Decimal


class ExpiringBatch(BaseModel):
    """One batch that is about to expire."""

    batch_id: str
    medicine_id: str
    medicine_name: str
    batch_number: str
    expiry_date: dt.date
    days_remaining: int
    quantity_on_hand: Decimal


class RecentSale(BaseModel):
    """One recent sale."""

    sale_id: str
    sale_number: str
    customer_name: str | None = None
    grand_total: Decimal
    payment_status: str
    posted_at: datetime | None = None


class PendingPrescription(BaseModel):
    """One prescription waiting to be dispensed."""

    prescription_id: str
    prescription_number: str
    patient_name: str
    status: str
    priority: str
    issue_date: dt.date
    valid_until: dt.date


class CategoryStock(BaseModel):
    """The stock on hand, in one category."""

    name: str = Field(description="The category's name, or `Uncategorised`.")
    quantity: Decimal = Field(description="The quantity on hand.")
    value: Decimal = Field(description="The value of the stock, at cost.")


class DashboardResponse(BaseModel):
    """The whole dashboard."""

    generated_at: datetime = Field(description="When the figures were computed.")
    business_date: dt.date = Field(description="The business date the figures are for.")
    stats: DashboardStats
    trend: list[TrendPoint] = Field(
        description="The sales trend, oldest first, with the empty days present."
    )
    top_medicines: list[TopMedicine]
    low_stock: list[LowStockItem]
    expiring: list[ExpiringBatch]
    recent_sales: list[RecentSale]
    pending_prescriptions: list[PendingPrescription]
    stock_by_category: list[CategoryStock] = Field(
        description="The stock on hand, grouped by category, biggest first."
    )
