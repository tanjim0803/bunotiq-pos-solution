"""The reports' response shapes.

Each report kind returns **its own `data` shape**, so the schema for a
report is a discriminated union on the kind rather than one wide model
with every field optional. A field that is present for `sales` and absent
for `tax` is not "maybe null" — it does not exist for that kind, and
saying so in the schema means the client cannot read a field that is not
there.

The figures are **strings**. A JSON number is a double, and a double
cannot hold `0.01 + 0.02`; the reports are money and money is exact.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

#: The report kinds, in the order the report kind table lists them.
ReportKind = Literal[
    "sales",
    "purchases",
    "inventory",
    "expiry",
    "profit-loss",
    "tax",
    "customers",
]


class ReportMeta(BaseModel):
    """The envelope every report carries."""

    from_: date = Field(alias="from")
    to: date
    generated_at: datetime
    currency_code: str
    location_id: str | None = None
    kind: str

    model_config = {"populate_by_name": True}


class TrendSeries(BaseModel):
    """A chart series: labels and the values that go with them."""

    labels: list[str]
    values: list[str]


class CashierRow(BaseModel):
    """One cashier's row in the sales report."""

    staff_id: str
    name: str
    sale_count: int
    amount: str
    net_amount: str


class TopMedicineRow(BaseModel):
    """One medicine's row in the sales report."""

    rank: int
    medicine_id: str
    name: str
    quantity: str
    revenue: str


class DailyRow(BaseModel):
    """One day's row in the sales report."""

    date: str
    amount: str


class SalesReportData(BaseModel):
    """The `sales` report's data."""

    gross_sales: str
    returns_total: str
    net_sales: str
    total_orders: int
    average_order_value: str
    sale_count: int
    by_cashier: list[CashierRow]
    top_medicines: list[TopMedicineRow]
    daily: list[DailyRow]
    trend: TrendSeries


class PurchaseCategoryRow(BaseModel):
    """One category's row in the purchases report."""

    category: str
    quantity: str
    amount: str


class TopSupplierRow(BaseModel):
    """One supplier's row in the purchases report."""

    supplier_id: str
    name: str
    purchase_count: int
    amount: str
    paid: str
    due: str


class PurchasesReportData(BaseModel):
    """The `purchases` report's data."""

    ordered_total: str
    received_total: str
    paid_total: str
    outstanding_total: str
    purchase_count: int
    received_quantity: str
    by_category: list[PurchaseCategoryRow]
    top_suppliers: list[TopSupplierRow]
    trend: TrendSeries


class InventoryCategoryRow(BaseModel):
    """One category's row in the inventory report.

    On-hand, reserved and available are **three distinct figures** and are
    never collapsed into one.
    """

    category: str
    item_count: int
    quantity_on_hand: str
    quantity_reserved: str
    quantity_available: str
    value: str


class StockRow(BaseModel):
    """One batch's row in the inventory report's low and out-of-stock lists."""

    medicine_id: str
    name: str
    batch_number: str
    category: str
    quantity_on_hand: str
    quantity_reserved: str
    quantity_available: str
    unit_cost: str
    value: str


class InventoryReportData(BaseModel):
    """The `inventory` report's data."""

    quantity_on_hand: str
    quantity_reserved: str
    quantity_available: str
    total_value: str
    batch_count: int
    medicine_count: int
    by_category: list[InventoryCategoryRow]
    low_stock: list[StockRow]
    out_of_stock: list[StockRow]


class ExpiryGroupRow(BaseModel):
    """One expiry date's row in the expiry report."""

    expiry_date: str
    days_remaining: int
    batch_count: int
    quantity: str
    value: str


class ExpiryItemRow(BaseModel):
    """One batch's row in the expiry report's item lists."""

    medicine_id: str
    name: str
    batch_number: str
    category: str
    quantity: str
    unit_cost: str
    value: str
    expiry_date: str
    days_remaining: int


class ExpiryReportData(BaseModel):
    """The `expiry` report's data."""

    value_at_risk: str
    expiring_soon_count: int
    expired_count: int
    expiring_soon_days: int
    grouped: list[ExpiryGroupRow]
    expiring_soon: list[ExpiryItemRow]
    expired: list[ExpiryItemRow]


class ProfitLossReportData(BaseModel):
    """The `profit-loss` report's data.

    `cogs` is the **snapshot** cost at the time of the sale, never a
    current purchase price.
    """

    gross_sales: str
    returns_total: str
    discounts_total: str
    revenue: str
    cogs: str
    gross_profit: str
    expenses_total: str
    income_total: str
    net_profit: str
    gross_margin_percent: str
    sale_count: int
    return_count: int
    expense_count: int
    income_count: int
    quantity_sold: str


class TaxRateRow(BaseModel):
    """One tax rate's row in the tax report."""

    rate: str
    taxable_amount: str
    tax_amount: str
    purchase_taxable_amount: str
    purchase_tax_amount: str


class TaxReportData(BaseModel):
    """The `tax` report's data."""

    sales_tax_collected: str
    returns_tax: str
    net_sales_tax: str
    purchase_tax_paid: str
    net_liability: str
    taxable_sales: str
    taxable_returns: str
    taxable_purchases: str
    sale_count: int
    purchase_count: int
    by_rate: list[TaxRateRow]


class CustomerGroupRow(BaseModel):
    """One customer group's row in the customers report.

    Revenue and outstanding balance are **separate figures** — money
    received and money owed are not the same thing.
    """

    group: str
    customer_count: int
    revenue: str
    outstanding_balance: str


class TopCustomerRow(BaseModel):
    """One customer's row in the customers report."""

    customer_id: str
    name: str
    customer_code: str
    group: str
    order_count: int
    revenue: str
    outstanding_balance: str


class NewCustomerRow(BaseModel):
    """One month's new-customer row in the customers report."""

    month: str
    month_key: str
    count: int


class CustomersReportData(BaseModel):
    """The `customers` report's data."""

    total_revenue: str
    total_outstanding: str
    customer_count: int
    order_count: int
    average_order_value: str
    by_group: list[CustomerGroupRow]
    top_customers: list[TopCustomerRow]
    new_customers: list[NewCustomerRow]
    trend: TrendSeries
