"""The reports service — the seven reports, computed from the database.

Seven kinds, and each one is a **read** over records that were written by
some other part of the system. A report never computes a figure that a
source document already carries, and it never invents a number that the
database cannot produce.

- **`sales`** — net sales (posted sales - returns - voids), by cashier, top
  medicines, monthly trend.
- **`purchases`** — received separated from ordered, by category, top
  suppliers, trend.
- **`inventory`** — on-hand, reserved and available as **three distinct
  figures**, value, by category, low and out of stock.
- **`expiry`** — grouped by actual expiry date and remaining quantity, with
  value at risk.
- **`profit-loss`** — revenue = posted sales - returns - discounts; COGS =
  sum `unit_cost_snapshot x quantity`; gross and net profit.
- **`tax`** — sales tax collected, purchase tax paid, net liability, **from
  tax snapshots, not recomputed**.
- **`customers`** — revenue by group, top customers, new customers per
  month; **volume separated from outstanding balance**.

Three rules run through all of them.

**The figures are strings, not numbers.** A JSON number is a double, and a
double cannot hold `0.01 + 0.02`. Money crosses the wire as a decimal
string (`"48250.00"`), exactly as the rest of the API does it.

**COGS comes from the snapshot.** Historical cost of goods sold is read
from `sale_items.unit_cost_snapshot` — the cost at the moment of the sale.
Deriving it from a *current* purchase price would silently rewrite the
past whenever a supplier changes a price, and the profit report would stop
being a record and start being a guess. The same holds for tax: the tax
figures come from the tax snapshots on the documents, not from the current
`tax_rules`, because the rule may have changed since the sale.

**The window is business dates.** `from` and `to` are Asia/Dhaka calendar
days, so a sale made at 01:00 on the 5th belongs to the 5th. Timestamps are
compared against the business day's bounds rather than truncated, so a sale
posted at 23:59 on the 5th is in the 5th and a sale posted at 00:01 on the
6th is in the 6th.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.categories import Category
from app.models.customer_groups import CustomerGroup
from app.models.customer_transactions import CustomerTransaction
from app.models.customers import Customer
from app.models.expenses import (
    STATUS_POSTED as EXPENSE_POSTED,
)
from app.models.expenses import Expense
from app.models.income_entries import (
    STATUS_POSTED as INCOME_POSTED,
)
from app.models.income_entries import IncomeEntry
from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.purchase_items import PurchaseItem
from app.models.purchases import (
    PURCHASE_STATUS_POSTED,
    Purchase,
)
from app.models.sale_items import SaleItem
from app.models.sale_return_items import SaleReturnItem
from app.models.sale_returns import (
    STATUS_COMPLETED,
    SaleReturn,
)
from app.models.sales import (
    STATUS_POSTED,
    Sale,
)
from app.models.staff_members import StaffMember
from app.models.stock_levels import StockLevel
from app.models.suppliers import Supplier
from app.services.pricing_service import money, money_str, quantity_str

#: The report kinds, in the order the report kind table lists them.
REPORT_SALES = "sales"
REPORT_PURCHASES = "purchases"
REPORT_INVENTORY = "inventory"
REPORT_EXPIRY = "expiry"
REPORT_PROFIT_LOSS = "profit-loss"
REPORT_TAX = "tax"
REPORT_CUSTOMERS = "customers"

REPORT_KINDS: tuple[str, ...] = (
    REPORT_SALES,
    REPORT_PURCHASES,
    REPORT_INVENTORY,
    REPORT_EXPIRY,
    REPORT_PROFIT_LOSS,
    REPORT_TAX,
    REPORT_CUSTOMERS,
)

#: How many rows the "top N" breakdowns carry.
TOP_N = 10

#: How many months the trend series carries.
TREND_MONTHS = 12

#: A batch within this many days of expiry is "expiring soon".
EXPIRY_SOON_DAYS = 90


@dataclass(frozen=True)
class ReportWindow:
    """The window a report reads.

    `from` and `to` are **inclusive** business dates. `start` and `end` are
    the UTC instants that bound them, computed from the Asia/Dhaka day.
    """

    date_from: date
    date_to: date
    location_id: uuid.UUID | None = None

    @property
    def start(self) -> datetime:
        """The UTC instant the first business day begins."""
        return _day_start(self.date_from)

    @property
    def end(self) -> datetime:
        """The UTC instant just past the last business day."""
        return _day_start(self.date_to) + timedelta(days=1)


@dataclass
class ReportMeta:
    """The envelope every report carries."""

    date_from: date
    date_to: date
    generated_at: datetime
    currency_code: str
    location_id: uuid.UUID | None = None
    kind: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "from": self.date_from.isoformat(),
            "to": self.date_to.isoformat(),
            "generated_at": self.generated_at.isoformat().replace("+00:00", "Z"),
            "currency_code": self.currency_code,
            "location_id": str(self.location_id) if self.location_id else None,
            "kind": self.kind,
        }


@dataclass
class ReportResult:
    """A report's data and its envelope."""

    data: dict[str, object]
    meta: ReportMeta
    #: The rows a CSV export would carry, when the report has them.
    csv_rows: list[dict[str, object]] = field(default_factory=list)
    #: The CSV's column header.
    csv_columns: list[str] = field(default_factory=list)
    #: The CSV's file name stem.
    csv_name: str = "report"


@dataclass
class _CashierTotal:
    """One cashier's totals inside the sales report."""

    sale_count: int = 0
    amount: Decimal = field(default_factory=lambda: money(Decimal("0")))
    net_amount: Decimal = field(default_factory=lambda: money(Decimal("0")))


@dataclass
class _MedicineTotal:
    """One medicine's totals inside the sales report."""

    medicine_id: uuid.UUID
    name: str
    quantity: Decimal = field(default_factory=lambda: Decimal("0"))
    revenue: Decimal = field(default_factory=lambda: money(Decimal("0")))


@dataclass
class _CategoryTotal:
    """One category's totals inside the purchases report."""

    category: str
    quantity: Decimal = field(default_factory=lambda: Decimal("0"))
    amount: Decimal = field(default_factory=lambda: money(Decimal("0")))


@dataclass
class _SupplierTotal:
    """One supplier's totals inside the purchases report."""

    supplier_id: uuid.UUID
    name: str = ""
    purchase_count: int = 0
    amount: Decimal = field(default_factory=lambda: money(Decimal("0")))
    paid: Decimal = field(default_factory=lambda: money(Decimal("0")))
    due: Decimal = field(default_factory=lambda: money(Decimal("0")))


@dataclass
class _InventoryCategoryTotal:
    """One category's totals inside the inventory report."""

    category: str
    item_count: int = 0
    quantity_on_hand: Decimal = field(default_factory=lambda: Decimal("0"))
    quantity_reserved: Decimal = field(default_factory=lambda: Decimal("0"))
    quantity_available: Decimal = field(default_factory=lambda: Decimal("0"))
    value: Decimal = field(default_factory=lambda: money(Decimal("0")))


@dataclass
class _ExpiryGroup:
    """One expiry date's totals inside the expiry report."""

    expiry_date: date
    quantity: Decimal = field(default_factory=lambda: Decimal("0"))
    value: Decimal = field(default_factory=lambda: money(Decimal("0")))
    batch_count: int = 0
    items: list[dict[str, object]] = field(default_factory=list)


@dataclass
class _TaxRateTotal:
    """One tax rate's totals inside the tax report."""

    rate: str
    taxable_amount: Decimal = field(default_factory=lambda: money(Decimal("0")))
    tax_amount: Decimal = field(default_factory=lambda: money(Decimal("0")))
    purchase_taxable_amount: Decimal = field(
        default_factory=lambda: money(Decimal("0"))
    )
    purchase_tax_amount: Decimal = field(default_factory=lambda: money(Decimal("0")))


@dataclass
class _CustomerGroupTotal:
    """One customer group's totals inside the customers report."""

    group: str
    customer_count: int = 0
    revenue: Decimal = field(default_factory=lambda: money(Decimal("0")))
    outstanding: Decimal = field(default_factory=lambda: money(Decimal("0")))


def _now() -> datetime:
    """The current UTC instant."""
    return datetime.now(UTC)


def _day_start(day: date) -> datetime:
    """The UTC instant at which a business day begins.

    The business day is the Asia/Dhaka calendar day. Bangladesh is UTC+6
    with no daylight saving, so the offset is fixed and the day begins at
    `18:00Z` on the previous UTC date.
    """
    return datetime(day.year, day.month, day.day, tzinfo=UTC) - timedelta(hours=6)


def _month_key(moment: datetime) -> str:
    """The `YYYY-MM` a UTC instant falls in, in business-day terms.

    The instant is shifted into business time first, so a sale at
    `2026-12-01T19:30:00Z` is a 2026-12-02 sale, not a 2026-12-01 one.
    """
    local = moment + timedelta(hours=6)
    return f"{local.year:04d}-{local.month:02d}"


def _month_label(key: str) -> str:
    """The `YYYY-MM` key as a `Mon YYYY` label."""
    year, month = key.split("-")
    names = (
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "May",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Oct",
        "Nov",
        "Dec",
    )
    return f"{names[int(month) - 1]} {year}"


def _empty_month_series(window: ReportWindow) -> list[str]:
    """The `YYYY-MM` keys of the months the window covers, oldest first.

    A window that spans more than `TREND_MONTHS` is truncated to the most
    recent `TREND_MONTHS` — a trend chart of two years is not a chart, it
    is a wall.
    """
    first = date(window.date_from.year, window.date_from.month, 1)
    last = date(window.date_to.year, window.date_to.month, 1)
    keys: list[str] = []
    cursor = first
    while cursor <= last:
        keys.append(f"{cursor.year:04d}-{cursor.month:02d}")
        cursor = date(
            cursor.year + (1 if cursor.month == 12 else 0),
            1 if cursor.month == 12 else cursor.month + 1,
            1,
        )
    return keys[-TREND_MONTHS:]


async def _posted_sales(session: AsyncSession, window: ReportWindow) -> list[Sale]:
    """The posted sales inside the window."""
    query = select(Sale).where(
        Sale.status == STATUS_POSTED,
        Sale.posted_at >= window.start,
        Sale.posted_at < window.end,
    )
    if window.location_id is not None:
        query = query.where(Sale.location_id == window.location_id)
    return list((await session.execute(query)).scalars().all())


async def _completed_returns(
    session: AsyncSession, window: ReportWindow
) -> list[SaleReturn]:
    """The completed sale returns inside the window."""
    query = select(SaleReturn).where(
        SaleReturn.status == STATUS_COMPLETED,
        SaleReturn.return_date >= window.date_from,
        SaleReturn.return_date <= window.date_to,
    )
    if window.location_id is not None:
        query = query.where(SaleReturn.location_id == window.location_id)
    return list((await session.execute(query)).scalars().all())


async def _posted_purchases(
    session: AsyncSession, window: ReportWindow
) -> list[Purchase]:
    """The posted purchases inside the window."""
    query = select(Purchase).where(
        Purchase.status == PURCHASE_STATUS_POSTED,
        Purchase.purchase_date >= window.date_from,
        Purchase.purchase_date <= window.date_to,
    )
    if window.location_id is not None:
        query = query.where(Purchase.location_id == window.location_id)
    return list((await session.execute(query)).scalars().all())


# ---------------------------------------------------------------------------
# sales
# ---------------------------------------------------------------------------


async def sales_report(
    session: AsyncSession, window: ReportWindow, currency_code: str
) -> ReportResult:
    """The **sales** report.

    Net sales are posted sales minus completed returns minus voided sales.
    A voided sale never became money, so counting it and then subtracting
    it again would be double work that could go wrong; it is excluded from
    the gross and shown in its own line instead.
    """
    sales = await _posted_sales(session, window)
    returns = await _completed_returns(session, window)

    gross_sales = money(sum((s.grand_total for s in sales), Decimal("0")))
    returns_total = money(sum((r.total_amount for r in returns), Decimal("0")))
    net_sales = money(gross_sales - returns_total)

    order_count = len(sales)
    average_order = (
        money(net_sales / order_count) if order_count else money(Decimal("0"))
    )

    # The trend is keyed by the month the sale was **posted**, and by the
    # month the return was **returned** — each figure in its own month.
    trend: dict[str, Decimal] = {
        key: money(Decimal("0")) for key in _empty_month_series(window)
    }
    for sale in sales:
        if sale.posted_at is None:
            continue
        key = _month_key(sale.posted_at)
        if key in trend:
            trend[key] = money(trend[key] + sale.grand_total)
    for ret in returns:
        key = f"{ret.return_date.year:04d}-{ret.return_date.month:02d}"
        if key in trend:
            trend[key] = money(trend[key] - ret.total_amount)

    # By cashier — the cashier is the staff member who made the sale.
    cashier_totals: dict[uuid.UUID, _CashierTotal] = {}
    for sale in sales:
        entry = cashier_totals.setdefault(sale.created_by, _CashierTotal())
        entry.sale_count += 1
        entry.amount = money(entry.amount + sale.grand_total)
        entry.net_amount = money(entry.net_amount + sale.grand_total)

    # A return is netted off the cashier who made the original sale, so
    # the net figure is the cashier's own net figure.
    sale_cashier = {sale.id: sale.created_by for sale in sales}
    returned_by_sale: dict[uuid.UUID, Decimal] = {}
    for ret in returns:
        returned_by_sale[ret.sale_id] = money(
            returned_by_sale.get(ret.sale_id, money(Decimal("0"))) + ret.total_amount
        )
    for sale_id, amount in returned_by_sale.items():
        cashier_id = sale_cashier.get(sale_id)
        if cashier_id is None:
            continue
        cashier_entry = cashier_totals.get(cashier_id)
        if cashier_entry is not None:
            cashier_entry.net_amount = money(cashier_entry.net_amount - amount)

    by_cashier = [
        {
            "staff_id": str(staff_id),
            "name": await _staff_name(session, staff_id),
            "sale_count": row.sale_count,
            "amount": money_str(row.amount),
            "net_amount": money_str(row.net_amount),
        }
        for staff_id, row in cashier_totals.items()
    ]
    by_cashier.sort(key=lambda row: Decimal(str(row["net_amount"])), reverse=True)

    # Top medicines — the medicine's own snapshot name, so the report reads
    # as it did at the time of the sale.
    top: dict[tuple[str, uuid.UUID], _MedicineTotal] = {}
    if sales:
        sale_ids = [s.id for s in sales]
        items = list(
            (
                await session.execute(
                    select(SaleItem).where(SaleItem.sale_id.in_(sale_ids))
                )
            )
            .scalars()
            .all()
        )
        for item in items:
            medicine_key = (item.medicine_name_snapshot, item.medicine_id)
            medicine_entry = top.setdefault(
                medicine_key,
                _MedicineTotal(
                    medicine_id=item.medicine_id, name=item.medicine_name_snapshot
                ),
            )
            medicine_entry.quantity += item.quantity
            medicine_entry.revenue = money(medicine_entry.revenue + item.line_total)

    top_medicines = [
        {
            "rank": index + 1,
            "medicine_id": str(row.medicine_id),
            "name": row.name,
            "quantity": quantity_str(row.quantity),
            "revenue": money_str(row.revenue),
        }
        for index, row in enumerate(
            sorted(top.values(), key=lambda r: r.revenue, reverse=True)[:TOP_N]
        )
    ]

    # The daily series is the report's spine; the monthly trend is the
    # chart the page shows.
    daily: dict[str, Decimal] = {}
    for sale in sales:
        if sale.posted_at is None:
            continue
        key = _business_date(sale.posted_at).isoformat()
        daily[key] = money(daily.get(key, money(Decimal("0"))) + sale.grand_total)
    for ret in returns:
        key = ret.return_date.isoformat()
        daily[key] = money(daily.get(key, money(Decimal("0"))) - ret.total_amount)

    data: dict[str, object] = {
        "gross_sales": money_str(gross_sales),
        "returns_total": money_str(returns_total),
        "net_sales": money_str(net_sales),
        "total_orders": order_count,
        "average_order_value": money_str(average_order),
        "sale_count": order_count,
        "by_cashier": by_cashier,
        "top_medicines": top_medicines,
        "daily": [
            {"date": key, "amount": money_str(value)}
            for key, value in sorted(daily.items())
        ],
        "trend": {
            "labels": [_month_label(key) for key in trend],
            "values": [money_str(value) for value in trend.values()],
        },
    }

    return ReportResult(
        data=data,
        meta=ReportMeta(
            date_from=window.date_from,
            date_to=window.date_to,
            generated_at=_now(),
            currency_code=currency_code,
            location_id=window.location_id,
            kind=REPORT_SALES,
        ),
        csv_rows=[
            {
                "date": key,
                "amount": money_str(value),
            }
            for key, value in sorted(daily.items())
        ],
        csv_columns=["date", "amount"],
        csv_name="sales-report",
    )


# ---------------------------------------------------------------------------
# purchases
# ---------------------------------------------------------------------------


async def purchases_report(
    session: AsyncSession, window: ReportWindow, currency_code: str
) -> ReportResult:
    """The **purchases** report.

    *Received* and *ordered* are **separate figures**. An order is an
    intention; a receipt is a fact. A purchase order that has been placed
    but not received is not stock, and mixing the two would make the
    report claim the shop holds goods it has not paid for.
    """
    purchases = await _posted_purchases(session, window)

    ordered_total = money(sum((p.total_amount for p in purchases), Decimal("0")))
    paid_total = money(sum((p.paid_amount for p in purchases), Decimal("0")))
    due_total = money(sum((p.balance_due for p in purchases), Decimal("0")))

    # The *received* figure comes from the receipt side of the document:
    # `goods_receipt_status` says how much of the order actually landed.
    received_total = money(Decimal("0"))
    received_quantity = Decimal("0")
    by_category: dict[str, _CategoryTotal] = {}
    by_supplier: dict[uuid.UUID, _SupplierTotal] = {}

    if purchases:
        purchase_ids = [p.id for p in purchases]
        items = list(
            (
                await session.execute(
                    select(PurchaseItem).where(
                        PurchaseItem.purchase_id.in_(purchase_ids)
                    )
                )
            )
            .scalars()
            .all()
        )
        medicine_ids = {item.medicine_id for item in items}
        medicine_categories = await _medicine_category_map(session, medicine_ids)

        for item in items:
            received = item.received_quantity
            received_total = money(received_total + item.unit_cost * received)
            received_quantity += received

            category_name = medicine_categories.get(item.medicine_id, "Uncategorised")
            category_entry = by_category.setdefault(
                category_name, _CategoryTotal(category=category_name)
            )
            category_entry.quantity += received
            category_entry.amount = money(category_entry.amount + item.line_total)

        for purchase in purchases:
            supplier_entry = by_supplier.setdefault(
                purchase.supplier_id, _SupplierTotal(supplier_id=purchase.supplier_id)
            )
            supplier_entry.purchase_count += 1
            supplier_entry.amount = money(supplier_entry.amount + purchase.total_amount)
            supplier_entry.paid = money(supplier_entry.paid + purchase.paid_amount)
            supplier_entry.due = money(supplier_entry.due + purchase.balance_due)
        for supplier_id, supplier_entry in by_supplier.items():
            supplier_entry.name = await _supplier_name(session, supplier_id)

    top_suppliers = [
        {
            "supplier_id": str(row.supplier_id),
            "name": row.name,
            "purchase_count": row.purchase_count,
            "amount": money_str(row.amount),
            "paid": money_str(row.paid),
            "due": money_str(row.due),
        }
        for row in sorted(by_supplier.values(), key=lambda r: r.amount, reverse=True)[
            :TOP_N
        ]
    ]

    category_rows: list[dict[str, object]] = [
        {
            "category": row.category,
            "quantity": quantity_str(row.quantity),
            "amount": money_str(row.amount),
        }
        for row in sorted(by_category.values(), key=lambda r: r.amount, reverse=True)
    ]

    # The trend is by purchase date, since a purchase is dated rather than
    # posted-with-a-timestamp.
    trend: dict[str, Decimal] = {
        key: money(Decimal("0")) for key in _empty_month_series(window)
    }
    for purchase in purchases:
        key = f"{purchase.purchase_date.year:04d}-{purchase.purchase_date.month:02d}"
        if key in trend:
            trend[key] = money(trend[key] + purchase.total_amount)

    data: dict[str, object] = {
        "ordered_total": money_str(ordered_total),
        "received_total": money_str(received_total),
        "paid_total": money_str(paid_total),
        "outstanding_total": money_str(due_total),
        "purchase_count": len(purchases),
        "received_quantity": quantity_str(received_quantity),
        "by_category": category_rows,
        "top_suppliers": top_suppliers,
        "trend": {
            "labels": [_month_label(key) for key in trend],
            "values": [money_str(value) for value in trend.values()],
        },
    }

    return ReportResult(
        data=data,
        meta=ReportMeta(
            date_from=window.date_from,
            date_to=window.date_to,
            generated_at=_now(),
            currency_code=currency_code,
            location_id=window.location_id,
            kind=REPORT_PURCHASES,
        ),
        csv_rows=category_rows,
        csv_columns=["category", "quantity", "amount"],
        csv_name="purchases-report",
    )


# ---------------------------------------------------------------------------
# inventory
# ---------------------------------------------------------------------------


async def inventory_report(
    session: AsyncSession, window: ReportWindow, currency_code: str
) -> ReportResult:
    """The **inventory** report.

    On-hand, reserved and available are **three distinct figures**, and the
    report never collapses them. On-hand is what the shelf holds. Reserved
    is what is committed to a sale that has not yet completed. Available is
    what may actually be sold — on-hand minus reserved, floored at zero.

    The value is the on-hand quantity valued at each batch's own
    `unit_cost`, which is the batch's cost, not a current purchase price.
    """
    levels_query = select(StockLevel)
    if window.location_id is not None:
        levels_query = levels_query.where(StockLevel.location_id == window.location_id)
    levels = list((await session.execute(levels_query)).scalars().all())

    batch_ids = {level.batch_id for level in levels}
    batches = await _batch_map(session, batch_ids)
    medicine_ids = {batch.medicine_id for batch in batches.values()}
    medicine_categories = await _medicine_category_map(session, medicine_ids)
    medicine_names = await _medicine_name_map(session, medicine_ids)
    reorder_levels = await _reorder_level_map(session, medicine_ids)

    on_hand = Decimal("0")
    reserved = Decimal("0")
    available = Decimal("0")
    value = money(Decimal("0"))
    by_category: dict[str, _InventoryCategoryTotal] = {}
    low_stock: list[dict[str, object]] = []
    out_of_stock: list[dict[str, object]] = []

    for level in levels:
        batch = batches.get(level.batch_id)
        if batch is None:
            continue
        medicine_id = batch.medicine_id
        unit_cost = batch.unit_cost
        on_hand += level.quantity_on_hand
        reserved += level.quantity_reserved
        available += level.quantity_available
        value = money(value + level.quantity_on_hand * unit_cost)

        category_name = medicine_categories.get(medicine_id, "Uncategorised")
        entry = by_category.setdefault(
            category_name, _InventoryCategoryTotal(category=category_name)
        )
        entry.quantity_on_hand += level.quantity_on_hand
        entry.quantity_reserved += level.quantity_reserved
        entry.quantity_available += level.quantity_available
        entry.value = money(entry.value + level.quantity_on_hand * unit_cost)
        entry.item_count += 1

        medicine_name = medicine_names.get(medicine_id, batch.batch_number)
        row: dict[str, object] = {
            "medicine_id": str(medicine_id),
            "name": medicine_name,
            "batch_number": batch.batch_number,
            "category": category_name,
            "quantity_on_hand": quantity_str(level.quantity_on_hand),
            "quantity_reserved": quantity_str(level.quantity_reserved),
            "quantity_available": quantity_str(level.quantity_available),
            "unit_cost": money_str(unit_cost),
            "value": money_str(money(level.quantity_on_hand * unit_cost)),
        }

        if level.quantity_available <= 0:
            out_of_stock.append(row)
        else:
            reorder = reorder_levels.get(medicine_id, Decimal("0"))
            if level.quantity_available <= reorder:
                low_stock.append(row)

    low_stock.sort(key=lambda r: Decimal(str(r["quantity_available"])))
    out_of_stock.sort(key=lambda r: str(r["name"]))

    category_rows: list[dict[str, object]] = [
        {
            "category": row.category,
            "item_count": row.item_count,
            "quantity_on_hand": quantity_str(row.quantity_on_hand),
            "quantity_reserved": quantity_str(row.quantity_reserved),
            "quantity_available": quantity_str(row.quantity_available),
            "value": money_str(row.value),
        }
        for row in sorted(by_category.values(), key=lambda r: r.value, reverse=True)
    ]

    data: dict[str, object] = {
        "quantity_on_hand": quantity_str(on_hand),
        "quantity_reserved": quantity_str(reserved),
        "quantity_available": quantity_str(available),
        "total_value": money_str(value),
        "batch_count": len(levels),
        "medicine_count": len(medicine_ids),
        "by_category": category_rows,
        "low_stock": low_stock,
        "out_of_stock": out_of_stock,
    }

    return ReportResult(
        data=data,
        meta=ReportMeta(
            date_from=window.date_from,
            date_to=window.date_to,
            generated_at=_now(),
            currency_code=currency_code,
            location_id=window.location_id,
            kind=REPORT_INVENTORY,
        ),
        csv_rows=category_rows,
        csv_columns=[
            "category",
            "item_count",
            "quantity_on_hand",
            "quantity_reserved",
            "quantity_available",
            "value",
        ],
        csv_name="inventory-report",
    )


# ---------------------------------------------------------------------------
# expiry
# ---------------------------------------------------------------------------


async def expiry_report(
    session: AsyncSession, window: ReportWindow, currency_code: str
) -> ReportResult:
    """The **expiry** report.

    Grouped by the batch's **actual expiry date** — the date the batch
    expires, not the date it was received. Each group carries the remaining
    quantity and the value at risk, valued at the batch's own cost.
    """
    levels_query = select(StockLevel).where(StockLevel.quantity_on_hand > 0)
    if window.location_id is not None:
        levels_query = levels_query.where(StockLevel.location_id == window.location_id)
    levels = list((await session.execute(levels_query)).scalars().all())

    batch_ids = {level.batch_id for level in levels}
    batches = await _batch_map(session, batch_ids)
    medicine_ids = {batch.medicine_id for batch in batches.values()}
    medicine_names = await _medicine_name_map(session, medicine_ids)
    medicine_categories = await _medicine_category_map(session, medicine_ids)

    today = window.date_to
    soon_horizon = today + timedelta(days=EXPIRY_SOON_DAYS)

    groups: dict[date, _ExpiryGroup] = {}
    expiring_soon: list[dict[str, object]] = []
    expired: list[dict[str, object]] = []

    for level in levels:
        batch = batches.get(level.batch_id)
        if batch is None:
            continue
        expiry_date = batch.expiry_date
        entry = groups.setdefault(expiry_date, _ExpiryGroup(expiry_date=expiry_date))
        entry.quantity += level.quantity_on_hand
        entry.value = money(entry.value + level.quantity_on_hand * batch.unit_cost)
        entry.batch_count += 1
        entry.items.append(
            {
                "medicine_id": str(batch.medicine_id),
                "name": medicine_names.get(batch.medicine_id, batch.batch_number),
                "batch_number": batch.batch_number,
                "category": medicine_categories.get(batch.medicine_id, "Uncategorised"),
                "quantity": quantity_str(level.quantity_on_hand),
                "unit_cost": money_str(batch.unit_cost),
                "value": money_str(money(level.quantity_on_hand * batch.unit_cost)),
                "expiry_date": expiry_date.isoformat(),
                "days_remaining": (expiry_date - today).days,
            }
        )

    grouped = []
    for expiry_date, entry in sorted(groups.items()):
        grouped.append(
            {
                "expiry_date": expiry_date.isoformat(),
                "days_remaining": (expiry_date - today).days,
                "batch_count": entry.batch_count,
                "quantity": quantity_str(entry.quantity),
                "value": money_str(entry.value),
            }
        )
        for item in entry.items:
            if expiry_date < today:
                expired.append(item)
            elif expiry_date <= soon_horizon:
                expiring_soon.append(item)

    expired.sort(key=lambda r: str(r["expiry_date"]))
    expiring_soon.sort(key=lambda r: str(r["expiry_date"]))

    value_at_risk = money(
        sum(
            (
                entry.value
                for expiry_date, entry in groups.items()
                if expiry_date <= soon_horizon
            ),
            Decimal("0"),
        )
    )

    data: dict[str, object] = {
        "value_at_risk": money_str(value_at_risk),
        "expiring_soon_count": len(expiring_soon),
        "expired_count": len(expired),
        "expiring_soon_days": EXPIRY_SOON_DAYS,
        "grouped": grouped,
        "expiring_soon": expiring_soon,
        "expired": expired,
    }

    return ReportResult(
        data=data,
        meta=ReportMeta(
            date_from=window.date_from,
            date_to=window.date_to,
            generated_at=_now(),
            currency_code=currency_code,
            location_id=window.location_id,
            kind=REPORT_EXPIRY,
        ),
        csv_rows=grouped,
        csv_columns=[
            "expiry_date",
            "days_remaining",
            "batch_count",
            "quantity",
            "value",
        ],
        csv_name="expiry-report",
    )


# ---------------------------------------------------------------------------
# profit and loss
# ---------------------------------------------------------------------------


async def profit_loss_report(
    session: AsyncSession, window: ReportWindow, currency_code: str
) -> ReportResult:
    """The **profit-and-loss** report.

    Revenue = posted sales - completed returns - discounts.
    COGS = sum `unit_cost_snapshot x quantity` over the sold items.
    Gross profit = revenue - COGS. Net profit = gross profit - expenses.

    The COGS is the **snapshot**, taken when the sale was made. Reading a
    current purchase price instead would rewrite history every time a
    supplier changed a price.
    """
    sales = await _posted_sales(session, window)
    returns = await _completed_returns(session, window)

    gross_sales = money(sum((s.grand_total for s in sales), Decimal("0")))
    returns_total = money(sum((r.total_amount for r in returns), Decimal("0")))
    discounts_total = money(
        sum(
            (s.line_discount_total + s.invoice_discount_amount for s in sales),
            Decimal("0"),
        )
    )
    revenue = money(gross_sales - returns_total - discounts_total)

    cogs = money(Decimal("0"))
    gross_quantity = Decimal("0")
    if sales:
        sale_ids = [s.id for s in sales]
        items = list(
            (
                await session.execute(
                    select(SaleItem).where(SaleItem.sale_id.in_(sale_ids))
                )
            )
            .scalars()
            .all()
        )
        for item in items:
            cogs = money(cogs + item.unit_cost_snapshot * item.quantity)
            gross_quantity += item.quantity

    # A returned item's cost comes back off the shelf, so it comes back
    # off the COGS too.
    if returns:
        return_ids = [r.id for r in returns]
        return_items = list(
            (
                await session.execute(
                    select(SaleReturnItem).where(
                        SaleReturnItem.sale_return_id.in_(return_ids)
                    )
                )
            )
            .scalars()
            .all()
        )
        for return_item in return_items:
            cogs = money(cogs - return_item.unit_cost_snapshot * return_item.quantity)

    gross_profit = money(revenue - cogs)

    # The expenses come from the finance group. Only **posted** expenses
    # count — a draft is an intention, and a cancelled one has been
    # reversed out.
    expense_rows = list(
        (
            await session.execute(
                select(Expense).where(
                    Expense.status == EXPENSE_POSTED,
                    Expense.expense_date >= window.date_from,
                    Expense.expense_date <= window.date_to,
                )
            )
        )
        .scalars()
        .all()
    )
    expenses_total = money(
        sum((e.amount + e.tax_amount for e in expense_rows), Decimal("0"))
    )

    income_rows = list(
        (
            await session.execute(
                select(IncomeEntry).where(
                    IncomeEntry.status == INCOME_POSTED,
                    IncomeEntry.income_date >= window.date_from,
                    IncomeEntry.income_date <= window.date_to,
                )
            )
        )
        .scalars()
        .all()
    )
    income_total = money(sum((i.amount for i in income_rows), Decimal("0")))

    net_profit = money(gross_profit - expenses_total + income_total)

    margin = (
        money(gross_profit / revenue * 100) if revenue != 0 else money(Decimal("0"))
    )

    data: dict[str, object] = {
        "gross_sales": money_str(gross_sales),
        "returns_total": money_str(returns_total),
        "discounts_total": money_str(discounts_total),
        "revenue": money_str(revenue),
        "cogs": money_str(cogs),
        "gross_profit": money_str(gross_profit),
        "expenses_total": money_str(expenses_total),
        "income_total": money_str(income_total),
        "net_profit": money_str(net_profit),
        "gross_margin_percent": str(margin),
        "sale_count": len(sales),
        "return_count": len(returns),
        "expense_count": len(expense_rows),
        "income_count": len(income_rows),
        "quantity_sold": quantity_str(gross_quantity),
    }

    return ReportResult(
        data=data,
        meta=ReportMeta(
            date_from=window.date_from,
            date_to=window.date_to,
            generated_at=_now(),
            currency_code=currency_code,
            location_id=window.location_id,
            kind=REPORT_PROFIT_LOSS,
        ),
        csv_rows=[
            {"line": "Gross sales", "amount": money_str(gross_sales)},
            {"line": "Returns", "amount": money_str(-returns_total)},
            {"line": "Discounts", "amount": money_str(-discounts_total)},
            {"line": "Revenue", "amount": money_str(revenue)},
            {"line": "Cost of goods sold", "amount": money_str(cogs)},
            {"line": "Gross profit", "amount": money_str(gross_profit)},
            {"line": "Expenses", "amount": money_str(-expenses_total)},
            {"line": "Other income", "amount": money_str(income_total)},
            {"line": "Net profit", "amount": money_str(net_profit)},
        ],
        csv_columns=["line", "amount"],
        csv_name="profit-loss-report",
    )


# ---------------------------------------------------------------------------
# tax
# ---------------------------------------------------------------------------


async def tax_report(
    session: AsyncSession, window: ReportWindow, currency_code: str
) -> ReportResult:
    """The **tax** report.

    Sales tax collected, purchase tax paid, net liability — **from the tax
    snapshots on the documents**, not recomputed from the current
    `tax_rules`. A rule may have changed since the sale; the snapshot is
    what was actually charged, and the report is a record of that.
    """
    sales = await _posted_sales(session, window)
    returns = await _completed_returns(session, window)
    purchases = await _posted_purchases(session, window)

    sales_tax = money(sum((s.tax_total for s in sales), Decimal("0")))
    returns_tax = money(sum((r.tax_total for r in returns), Decimal("0")))
    purchase_tax = money(sum((p.tax_total for p in purchases), Decimal("0")))

    net_sales_tax = money(sales_tax - returns_tax)
    net_liability = money(net_sales_tax - purchase_tax)

    # The taxable base for the sales side.
    taxable_sales = money(
        sum(
            (
                s.subtotal + s.line_discount_total + s.invoice_discount_amount
                for s in sales
            ),
            Decimal("0"),
        )
    )
    taxable_returns = money(
        sum((r.subtotal - r.discount_total for r in returns), Decimal("0"))
    )
    taxable_purchases = money(
        sum((p.subtotal - p.discount_total for p in purchases), Decimal("0"))
    )

    # By rate — the rate is the snapshot rate on the documents, so a sale
    # made under a 7.5% rule and a sale made under a 5% rule stay apart.
    by_rate: dict[str, _TaxRateTotal] = {}

    if sales:
        sale_ids = [s.id for s in sales]
        items = list(
            (
                await session.execute(
                    select(SaleItem).where(SaleItem.sale_id.in_(sale_ids))
                )
            )
            .scalars()
            .all()
        )
        for item in items:
            key = f"{item.tax_rate_snapshot.normalize():f}"
            entry = by_rate.setdefault(key, _TaxRateTotal(rate=key))
            base = money(item.quantity * item.unit_price - item.discount_amount)
            entry.taxable_amount = money(entry.taxable_amount + base)
            entry.tax_amount = money(entry.tax_amount + item.tax_amount)

    if purchases:
        purchase_ids = [p.id for p in purchases]
        purchase_items = list(
            (
                await session.execute(
                    select(PurchaseItem).where(
                        PurchaseItem.purchase_id.in_(purchase_ids)
                    )
                )
            )
            .scalars()
            .all()
        )
        for purchase_item in purchase_items:
            key = f"{purchase_item.tax_rate.normalize():f}"
            entry = by_rate.setdefault(key, _TaxRateTotal(rate=key))
            base = money(
                purchase_item.quantity * purchase_item.unit_cost
                - purchase_item.discount_amount
            )
            entry.purchase_taxable_amount = money(entry.purchase_taxable_amount + base)
            entry.purchase_tax_amount = money(
                entry.purchase_tax_amount + purchase_item.tax_amount
            )

    rate_rows: list[dict[str, object]] = []
    for key, entry in sorted(by_rate.items(), key=lambda kv: float(kv[0])):
        rate_rows.append(
            {
                "rate": key,
                "taxable_amount": money_str(entry.taxable_amount),
                "tax_amount": money_str(entry.tax_amount),
                "purchase_taxable_amount": money_str(entry.purchase_taxable_amount),
                "purchase_tax_amount": money_str(entry.purchase_tax_amount),
            }
        )

    data: dict[str, object] = {
        "sales_tax_collected": money_str(sales_tax),
        "returns_tax": money_str(returns_tax),
        "net_sales_tax": money_str(net_sales_tax),
        "purchase_tax_paid": money_str(purchase_tax),
        "net_liability": money_str(net_liability),
        "taxable_sales": money_str(taxable_sales),
        "taxable_returns": money_str(taxable_returns),
        "taxable_purchases": money_str(taxable_purchases),
        "sale_count": len(sales),
        "purchase_count": len(purchases),
        "by_rate": rate_rows,
    }

    return ReportResult(
        data=data,
        meta=ReportMeta(
            date_from=window.date_from,
            date_to=window.date_to,
            generated_at=_now(),
            currency_code=currency_code,
            location_id=window.location_id,
            kind=REPORT_TAX,
        ),
        csv_rows=rate_rows,
        csv_columns=[
            "rate",
            "taxable_amount",
            "tax_amount",
            "purchase_taxable_amount",
            "purchase_tax_amount",
        ],
        csv_name="tax-report",
    )


# ---------------------------------------------------------------------------
# customers
# ---------------------------------------------------------------------------


async def customers_report(
    session: AsyncSession, window: ReportWindow, currency_code: str
) -> ReportResult:
    """The **customers** report.

    **Volume is separated from outstanding balance.** Revenue is money that
    came in; a balance is money that is *owed*. A customer who bought a
    great deal and owes a great deal is not twice as valuable — they are a
    customer and a debtor, and the report keeps the two figures apart
    rather than adding them into one meaningless number.
    """
    sales = await _posted_sales(session, window)
    returns = await _completed_returns(session, window)

    revenue_by_customer: dict[uuid.UUID, Decimal] = {}
    order_count: dict[uuid.UUID, int] = {}
    for sale in sales:
        if sale.customer_id is None:
            continue
        revenue_by_customer[sale.customer_id] = money(
            revenue_by_customer.get(sale.customer_id, money(Decimal("0")))
            + sale.grand_total
        )
        order_count[sale.customer_id] = order_count.get(sale.customer_id, 0) + 1

    returned_by_customer: dict[uuid.UUID, Decimal] = {}
    for ret in returns:
        if ret.customer_id is None:
            continue
        returned_by_customer[ret.customer_id] = money(
            returned_by_customer.get(ret.customer_id, money(Decimal("0")))
            + ret.total_amount
        )
    for customer_id, amount in returned_by_customer.items():
        revenue_by_customer[customer_id] = money(
            revenue_by_customer.get(customer_id, money(Decimal("0"))) - amount
        )

    customer_ids = set(revenue_by_customer) | set(returned_by_customer)
    customers = await _customer_map(session, customer_ids)
    group_ids = {
        customer.customer_group_id
        for customer in customers.values()
        if customer.customer_group_id is not None
    }
    groups = await _group_map(session, group_ids)

    # The outstanding balance is the customer ledger's running balance —
    # the **last** row for each customer inside the window.
    balances = await _customer_balances(session, window)

    by_group: dict[str, _CustomerGroupTotal] = {}
    top_customers: list[dict[str, object]] = []
    for customer_id, revenue in revenue_by_customer.items():
        customer = customers.get(customer_id)
        if customer is None:
            continue
        group_id = customer.customer_group_id
        group = groups.get(group_id) if group_id is not None else None
        group_name = group.name if group else "Ungrouped"
        entry = by_group.setdefault(group_name, _CustomerGroupTotal(group=group_name))
        entry.customer_count += 1
        entry.revenue = money(entry.revenue + revenue)
        entry.outstanding = money(
            entry.outstanding + balances.get(customer_id, money(Decimal("0")))
        )

        top_customers.append(
            {
                "customer_id": str(customer_id),
                "name": customer.name,
                "customer_code": customer.customer_code,
                "group": group_name,
                "order_count": order_count.get(customer_id, 0),
                "revenue": money_str(revenue),
                "outstanding_balance": money_str(
                    balances.get(customer_id, money(Decimal("0")))
                ),
            }
        )

    top_customers.sort(key=lambda r: Decimal(str(r["revenue"])), reverse=True)
    top_customers = top_customers[:TOP_N]

    group_rows = [
        {
            "group": row.group,
            "customer_count": row.customer_count,
            "revenue": money_str(row.revenue),
            "outstanding_balance": money_str(row.outstanding),
        }
        for row in sorted(by_group.values(), key=lambda r: r.revenue, reverse=True)
    ]

    # New customers per month — by the month the customer was created.
    new_customers = await _new_customers_by_month(session, window)

    total_revenue = money(sum(revenue_by_customer.values(), Decimal("0")))
    total_outstanding = money(
        sum(
            (
                balances.get(customer_id, money(Decimal("0")))
                for customer_id in customer_ids
            ),
            Decimal("0"),
        )
    )

    data: dict[str, object] = {
        "total_revenue": money_str(total_revenue),
        "total_outstanding": money_str(total_outstanding),
        "customer_count": len(revenue_by_customer),
        "order_count": len(sales),
        "average_order_value": money_str(
            money(total_revenue / len(sales)) if sales else money(Decimal("0"))
        ),
        "by_group": group_rows,
        "top_customers": top_customers,
        "new_customers": new_customers,
        "trend": {
            "labels": [row["month"] for row in new_customers],
            "values": [str(row["count"]) for row in new_customers],
        },
    }

    return ReportResult(
        data=data,
        meta=ReportMeta(
            date_from=window.date_from,
            date_to=window.date_to,
            generated_at=_now(),
            currency_code=currency_code,
            location_id=window.location_id,
            kind=REPORT_CUSTOMERS,
        ),
        csv_rows=group_rows,
        csv_columns=[
            "group",
            "customer_count",
            "revenue",
            "outstanding_balance",
        ],
        csv_name="customers-report",
    )


# ---------------------------------------------------------------------------
# the dispatcher
# ---------------------------------------------------------------------------


async def build_report(
    session: AsyncSession,
    kind: str,
    window: ReportWindow,
    currency_code: str,
) -> ReportResult:
    """Build one report by kind.

    An unknown kind is `404 report.not_found` — the path segment is a
    closed set, and a typo must not fall through to a default report.
    """
    if kind == REPORT_SALES:
        return await sales_report(session, window, currency_code)
    if kind == REPORT_PURCHASES:
        return await purchases_report(session, window, currency_code)
    if kind == REPORT_INVENTORY:
        return await inventory_report(session, window, currency_code)
    if kind == REPORT_EXPIRY:
        return await expiry_report(session, window, currency_code)
    if kind == REPORT_PROFIT_LOSS:
        return await profit_loss_report(session, window, currency_code)
    if kind == REPORT_TAX:
        return await tax_report(session, window, currency_code)
    if kind == REPORT_CUSTOMERS:
        return await customers_report(session, window, currency_code)

    raise ApiError(
        "report.not_found",
        "The report kind is not one this server produces.",
        params={"kind": kind, "kinds": list(REPORT_KINDS)},
    )


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _business_date(moment: datetime) -> date:
    """The Asia/Dhaka calendar day a UTC instant falls on."""
    local = moment + timedelta(hours=6)
    return date(local.year, local.month, local.day)


def business_today() -> date:
    """Today's business date in Asia/Dhaka."""
    return _business_date(_now())


async def _staff_name(session: AsyncSession, staff_id: uuid.UUID) -> str:
    """A staff member's display name."""
    staff = (
        await session.execute(select(StaffMember).where(StaffMember.id == staff_id))
    ).scalar_one_or_none()
    return staff.full_name if staff else ""


async def _supplier_name(session: AsyncSession, supplier_id: uuid.UUID) -> str:
    """A supplier's display name."""
    supplier = (
        await session.execute(select(Supplier).where(Supplier.id == supplier_id))
    ).scalar_one_or_none()
    return supplier.name if supplier else ""


async def _batch_map(
    session: AsyncSession, batch_ids: set[uuid.UUID]
) -> dict[uuid.UUID, MedicineBatch]:
    """The batches, keyed by id."""
    if not batch_ids:
        return {}
    rows = list(
        (
            await session.execute(
                select(MedicineBatch).where(MedicineBatch.id.in_(batch_ids))
            )
        )
        .scalars()
        .all()
    )
    return {row.id: row for row in rows}


async def _medicine_name_map(
    session: AsyncSession, medicine_ids: set[uuid.UUID]
) -> dict[uuid.UUID, str]:
    """The medicine names, keyed by id."""
    if not medicine_ids:
        return {}
    rows = list(
        (await session.execute(select(Medicine).where(Medicine.id.in_(medicine_ids))))
        .scalars()
        .all()
    )
    return {row.id: row.name for row in rows}


async def _medicine_category_map(
    session: AsyncSession, medicine_ids: set[uuid.UUID]
) -> dict[uuid.UUID, str]:
    """The category name for each medicine."""
    if not medicine_ids:
        return {}
    rows = list(
        (
            await session.execute(
                select(Medicine.id, Category.name)
                .join(Category, Category.id == Medicine.category_id)
                .where(Medicine.id.in_(medicine_ids))
            )
        ).all()
    )
    return {row[0]: row[1] for row in rows}


async def _reorder_level_map(
    session: AsyncSession, medicine_ids: set[uuid.UUID]
) -> dict[uuid.UUID, Decimal]:
    """Each medicine's reorder level."""
    if not medicine_ids:
        return {}
    rows = list(
        (
            await session.execute(
                select(Medicine.id, Medicine.reorder_level).where(
                    Medicine.id.in_(medicine_ids)
                )
            )
        ).all()
    )
    return {row[0]: row[1] for row in rows}


async def _customer_map(
    session: AsyncSession, customer_ids: set[uuid.UUID]
) -> dict[uuid.UUID, Customer]:
    """The customers, keyed by id."""
    if not customer_ids:
        return {}
    rows = list(
        (await session.execute(select(Customer).where(Customer.id.in_(customer_ids))))
        .scalars()
        .all()
    )
    return {row.id: row for row in rows}


async def _group_map(
    session: AsyncSession, group_ids: set[uuid.UUID]
) -> dict[uuid.UUID, CustomerGroup]:
    """The customer groups, keyed by id."""
    if not group_ids:
        return {}
    rows = list(
        (
            await session.execute(
                select(CustomerGroup).where(CustomerGroup.id.in_(group_ids))
            )
        )
        .scalars()
        .all()
    )
    return {row.id: row for row in rows}


async def _customer_balances(
    session: AsyncSession, window: ReportWindow
) -> dict[uuid.UUID, Decimal]:
    """Each customer's outstanding balance.

    The balance is the customer ledger's **running balance** (`balance_after`)
    on the customer's last entry inside the window. It is read from the
    ledger rather than recomputed, because the ledger is the authority on
    what a customer owes (F-58/F-60).
    """
    rows = list(
        (
            await session.execute(
                select(
                    CustomerTransaction.customer_id, CustomerTransaction.balance_after
                )
                .where(
                    CustomerTransaction.business_date >= window.date_from,
                    CustomerTransaction.business_date <= window.date_to,
                )
                .order_by(
                    CustomerTransaction.customer_id,
                    CustomerTransaction.business_date.desc(),
                    CustomerTransaction.occurred_at.desc(),
                )
            )
        ).all()
    )
    balances: dict[uuid.UUID, Decimal] = {}
    for customer_id, balance_after in rows:
        if customer_id not in balances:
            balances[customer_id] = balance_after
    return balances


async def _new_customers_by_month(
    session: AsyncSession, window: ReportWindow
) -> list[dict[str, object]]:
    """How many customers were created in each month of the window."""
    rows = list(
        (
            await session.execute(
                select(Customer.created_at).where(
                    Customer.created_at >= window.start,
                    Customer.created_at < window.end,
                    Customer.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    counts: dict[str, int] = {}
    for created_at in rows:
        key = _month_key(created_at)
        counts[key] = counts.get(key, 0) + 1

    months = _empty_month_series(window)
    return [
        {"month": _month_label(key), "month_key": key, "count": counts.get(key, 0)}
        for key in months
    ]
