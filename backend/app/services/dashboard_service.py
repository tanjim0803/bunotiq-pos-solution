"""The dashboard's numbers.

```
GET /api/v1/dashboard
```

**The dashboard is a read, not a summary of a summary.** Every figure on
it is computed from the transaction tables at the moment it is asked
for — there is no cache, no materialised view, and no denormalised
counter that could drift away from the sale it came from.

That matters more here than it would in a dashboard that only showed
pretty charts. The figures on this screen are the ones the shop's
manager will check the drawer against, and a figure that came from a
counter table would be a figure that could be wrong in a way nobody
could see. One pharmacy, one terminal, a handful of sales a day — the
queries are cheap, and they are **right**.

Two rules run through the whole module:

- **Money is `Decimal`, never a float.** The figures are money the shop
  will reconcile against a bank statement, so they are computed the same
  way the ledger computes them and rounded the same way.
- **A voided sale is not money.** Voided sales are counted separately
  and subtracted once, never counted and subtracted twice.
- **A quantity is a whole number of units, sent as a string.** The shelf
  counts strips, not fractions, so every quantity here goes through
  `pricing_service.quantity_str` — the same helper the stock, sale and
  receipt endpoints use, so a figure reads the same wherever it appears.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.prescriptions import Prescription
from app.models.purchase_orders import PurchaseOrder
from app.models.sale_items import SaleItem
from app.models.sales import Sale
from app.models.stock_levels import StockLevel
from app.services import pricing_service, stock_status_service

#: The sale status that means the sale is money.
STATUS_POSTED = "posted"

#: The prescription statuses that mean the prescription is still waiting.
PRESCRIPTION_OPEN_STATUSES = ("received", "partially_dispensed")

#: The purchase-order statuses that mean the order is waiting for review.
#:
#: A **draft** has not been sent, and a **pending approval** has been
#: sent and is waiting for somebody with the authority to approve it.
#: Both are waiting on a person, which is what the dashboard counts.
PURCHASE_ORDER_WAITING = ("draft", "pending_approval")

#: The batch statuses that are not sellable.
UNSELLABLE_BATCH_STATUSES = ("quarantined", "recalled")

#: How many rows the lists carry. The dashboard shows a **glance**, not
#: a report — the full list is one click away.
LIST_LIMIT = 8

#: How many days ahead the expiry list looks.
EXPIRY_HORIZON_DAYS = 30

#: How many days ahead the "expiring soon" count looks.
EXPIRY_SOON_DAYS = 7


def _money(value: Decimal) -> Decimal:
    """Round to the money scale.

    The same rounding the ledger uses, so a dashboard figure and a
    report figure for the same sale are the same number.
    """
    return value.quantize(Decimal("0.01"))


@dataclass
class DashboardStats:
    """The headline figures."""

    #: Today's net sales — posted sales less completed returns.
    today_sales: Decimal = Decimal("0")

    #: Today's sale count.
    today_sales_count: int = 0

    #: Today's transactions, and the average one.
    today_average_ticket: Decimal = Decimal("0")

    #: The month's net sales.
    month_sales: Decimal = Decimal("0")

    #: The month's sale count.
    month_sales_count: int = 0

    #: The month's transactions, and the average one.
    month_average_ticket: Decimal = Decimal("0")

    #: The day's takings not yet settled.
    outstanding_balance: Decimal = Decimal("0")

    #: What the pharmacy owes its suppliers.
    payables: Decimal = Decimal("0")

    #: The stock on hand, at cost.
    inventory_value: Decimal = Decimal("0")

    #: The number of items on the shelves.
    inventory_items: int = 0

    #: The number of items at or below their reorder level.
    low_stock_count: int = 0

    #: The number of items that are out of stock.
    out_of_stock_count: int = 0

    #: The prescriptions waiting to be dispensed.
    pending_prescriptions: int = 0

    #: The batches expiring within the horizon.
    expiring_batches: int = 0

    #: The batches expiring within the week.
    expiring_soon: int = 0

    #: The value of what is about to expire.
    expiring_value: Decimal = Decimal("0")

    #: The purchase orders waiting for review.
    pending_purchase_orders: int = 0

    def as_dict(self) -> dict[str, Any]:
        """The figures, as the API reports them."""
        return {
            "today_sales": self.today_sales,
            "today_sales_count": self.today_sales_count,
            "today_average_ticket": self.today_average_ticket,
            "month_sales": self.month_sales,
            "month_sales_count": self.month_sales_count,
            "month_average_ticket": self.month_average_ticket,
            "outstanding_balance": self.outstanding_balance,
            "payables": self.payables,
            "inventory_value": self.inventory_value,
            "inventory_items": self.inventory_items,
            "low_stock_count": self.low_stock_count,
            "out_of_stock_count": self.out_of_stock_count,
            "pending_prescriptions": self.pending_prescriptions,
            "expiring_batches": self.expiring_batches,
            "expiring_soon": self.expiring_soon,
            "expiring_value": self.expiring_value,
            "pending_purchase_orders": self.pending_purchase_orders,
        }


@dataclass
class TrendPoint:
    """One point on the sales trend."""

    #: The day.
    date: date = date(1970, 1, 1)

    #: The net sales on that day.
    sales: Decimal = Decimal("0")

    #: The number of sales on that day.
    count: int = 0

    def as_dict(self) -> dict[str, Any]:
        """The point, as the API reports it."""
        return {"date": self.date, "sales": self.sales, "count": self.count}


@dataclass
class TopMedicine:
    """One medicine in the top-selling list."""

    medicine_id: str = ""
    name: str = ""
    generic_name: str | None = None
    quantity_sold: str = "0"
    total_sales: Decimal = Decimal("0")

    def as_dict(self) -> dict[str, Any]:
        """The row, as the API reports it."""
        return {
            "medicine_id": self.medicine_id,
            "name": self.name,
            "generic_name": self.generic_name,
            "quantity_sold": self.quantity_sold,
            "total_sales": self.total_sales,
        }


@dataclass
class LowStockItem:
    """One item at or below its reorder level."""

    medicine_id: str = ""
    name: str = ""
    generic_name: str | None = None
    quantity_on_hand: str = "0"
    quantity_available: str = "0"
    reorder_level: str = "0"

    def as_dict(self) -> dict[str, Any]:
        """The row, as the API reports it."""
        return {
            "medicine_id": self.medicine_id,
            "name": self.name,
            "generic_name": self.generic_name,
            "quantity_on_hand": self.quantity_on_hand,
            "quantity_available": self.quantity_available,
            "reorder_level": self.reorder_level,
        }


@dataclass
class ExpiringBatch:
    """One batch that is about to expire."""

    batch_id: str = ""
    medicine_id: str = ""
    medicine_name: str = ""
    batch_number: str = ""
    expiry_date: date = date(1970, 1, 1)
    days_remaining: int = 0
    quantity_on_hand: str = "0"

    def as_dict(self) -> dict[str, Any]:
        """The row, as the API reports it."""
        return {
            "batch_id": self.batch_id,
            "medicine_id": self.medicine_id,
            "medicine_name": self.medicine_name,
            "batch_number": self.batch_number,
            "expiry_date": self.expiry_date,
            "days_remaining": self.days_remaining,
            "quantity_on_hand": self.quantity_on_hand,
        }


@dataclass
class RecentSale:
    """One recent sale."""

    sale_id: str = ""
    sale_number: str = ""
    customer_name: str | None = None
    grand_total: Decimal = Decimal("0")
    payment_status: str = ""
    posted_at: datetime | None = None

    def as_dict(self) -> dict[str, Any]:
        """The row, as the API reports it."""
        return {
            "sale_id": self.sale_id,
            "sale_number": self.sale_number,
            "customer_name": self.customer_name,
            "grand_total": self.grand_total,
            "payment_status": self.payment_status,
            "posted_at": self.posted_at,
        }


@dataclass
class PendingPrescription:
    """One prescription waiting to be dispensed."""

    prescription_id: str = ""
    prescription_number: str = ""
    patient_name: str = ""
    status: str = ""
    priority: str = ""
    issue_date: date = date(1970, 1, 1)
    valid_until: date = date(1970, 1, 1)

    def as_dict(self) -> dict[str, Any]:
        """The row, as the API reports it."""
        return {
            "prescription_id": self.prescription_id,
            "prescription_number": self.prescription_number,
            "patient_name": self.patient_name,
            "status": self.status,
            "priority": self.priority,
            "issue_date": self.issue_date,
            "valid_until": self.valid_until,
        }


@dataclass
class CategoryStock:
    """The stock on hand, in one category."""

    #: The category's name, or "Uncategorised".
    name: str = ""

    #: The quantity on hand, as the whole-unit string the contract shows.
    quantity: str = "0"

    #: The value of the stock, at cost.
    value: Decimal = Decimal("0")

    def as_dict(self) -> dict[str, Any]:
        """The row, as the API reports it."""
        return {
            "name": self.name,
            "quantity": self.quantity,
            "value": self.value,
        }


@dataclass
class Dashboard:
    """The whole dashboard."""

    #: When the figures were computed.
    generated_at: datetime = datetime(1970, 1, 1, tzinfo=UTC)

    #: The business date the figures are for.
    business_date: date = date(1970, 1, 1)

    #: The headline figures.
    stats: DashboardStats = field(default_factory=DashboardStats)

    #: The sales trend, oldest first.
    trend: list[TrendPoint] = field(default_factory=list)

    #: The best-selling medicines.
    top_medicines: list[TopMedicine] = field(default_factory=list)

    #: The items at or below their reorder level.
    low_stock: list[LowStockItem] = field(default_factory=list)

    #: The batches about to expire.
    expiring: list[ExpiringBatch] = field(default_factory=list)

    #: The most recent sales.
    recent_sales: list[RecentSale] = field(default_factory=list)

    #: The prescriptions waiting to be dispensed.
    pending_prescriptions: list[PendingPrescription] = field(default_factory=list)

    #: The stock on hand, grouped by category.
    stock_by_category: list[CategoryStock] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """The dashboard, as the API reports it."""
        return {
            "generated_at": self.generated_at,
            "business_date": self.business_date,
            "stats": self.stats.as_dict(),
            "trend": [point.as_dict() for point in self.trend],
            "top_medicines": [item.as_dict() for item in self.top_medicines],
            "low_stock": [item.as_dict() for item in self.low_stock],
            "expiring": [item.as_dict() for item in self.expiring],
            "recent_sales": [sale.as_dict() for sale in self.recent_sales],
            "pending_prescriptions": [
                prescription.as_dict() for prescription in self.pending_prescriptions
            ],
            "stock_by_category": [row.as_dict() for row in self.stock_by_category],
        }


def _day_start(day: date) -> datetime:
    """The start of a business day, in UTC.

    The business date is Asia/Dhaka, and a shop day starts at midnight
    **local** time. The window is computed in UTC so the boundary lands
    in the right place: midnight in Dhaka is 18:00 the previous day in
    UTC.
    """
    from zoneinfo import ZoneInfo

    tz = ZoneInfo("Asia/Dhaka")
    local_start = datetime(day.year, day.month, day.day, tzinfo=tz)
    return local_start.astimezone(UTC)


def _month_start(today: date) -> date:
    """The first day of the month the day falls in."""
    return today.replace(day=1)


def _business_day(moment: datetime) -> date:
    """The business day a moment falls in.

    A sale made at 20:00 in Dhaka is that evening's business, even
    though it is still the **previous** calendar day in UTC. Bucketing
    the trend by UTC would move every evening's takings onto the next
    day's chart, and the shop's busiest hours are exactly the hours
    that would be moved.
    """
    from zoneinfo import ZoneInfo

    return moment.astimezone(ZoneInfo("Asia/Dhaka")).date()


async def _sum_of_sales(
    session: AsyncSession,
    start: datetime,
    end: datetime,
    *,
    first_business_date: date,
    last_business_date: date,
) -> tuple[Decimal, int]:
    """The net sales and the count between two moments.

    Completed returns are subtracted, because a returned sale is money
    that came back. Voided sales are excluded entirely — they never
    became money, so counting and subtracting them would be doing the
    subtraction twice.

    The returns are filtered by **business date**, not by the UTC dates
    of the boundaries. A return is a calendar date on the document, so
    it is compared against the business dates the caller asked for — a
    return made on the shop's last day of the month belongs to that
    month, whichever side of midnight UTC it fell on.
    """
    from app.models.sale_returns import SaleReturn

    result = await session.execute(
        select(
            func.coalesce(func.sum(Sale.grand_total), Decimal("0")),
            func.count(Sale.id),
        ).where(
            Sale.status == STATUS_POSTED,
            Sale.posted_at >= start,
            Sale.posted_at < end,
        )
    )
    gross, count = result.one()

    returns = await session.execute(
        select(func.coalesce(func.sum(SaleReturn.total_amount), Decimal("0"))).where(
            SaleReturn.status == "completed",
            SaleReturn.return_date >= first_business_date,
            SaleReturn.return_date <= last_business_date,
        )
    )
    returned = returns.scalar_one()

    return _money(Decimal(gross) - Decimal(returned)), int(count)


async def _outstanding_balance(session: AsyncSession) -> Decimal:
    """What the shop's customers still owe.

    The balance on a sale that is not fully paid — the credit the shop
    has extended. It is **not** revenue: the staff guide is explicit
    about that, and a dashboard that added the two together would be
    wrong in the way that matters most to a shop deciding what it has
    earned.
    """
    result = await session.execute(
        select(func.coalesce(func.sum(Sale.balance_due), Decimal("0"))).where(
            Sale.status == STATUS_POSTED,
            Sale.balance_due > 0,
        )
    )
    return _money(Decimal(result.scalar_one()))


async def _payables(session: AsyncSession) -> Decimal:
    """What the shop owes its suppliers."""
    from app.models.purchases import Purchase

    result = await session.execute(
        select(func.coalesce(func.sum(Purchase.total_amount), Decimal("0"))).where(
            Purchase.status == "posted",
            Purchase.payment_status.in_(("unpaid", "partial")),
        )
    )
    return _money(Decimal(result.scalar_one()))


async def _inventory(session: AsyncSession) -> tuple[Decimal, int]:
    """The stock on hand, at cost, and the number of items.

    The value is the stock's **cost**, not its selling price. A shop
    that reads a dashboard showing retail value as its stock value
    overstates what it is worth by the margin, and the number is used
    when the owner asks what the shelves are worth.
    """
    result = await session.execute(
        select(func.count(StockLevel.id)).where(StockLevel.quantity_on_hand > 0)
    )
    items = int(result.scalar_one())

    # The value is the stock's cost, so the quantity is joined to **its
    # own batch**. A stock row without a join clause would multiply
    # every quantity by every batch's cost.
    value = await session.execute(
        select(
            func.coalesce(
                func.sum(StockLevel.quantity_on_hand * MedicineBatch.unit_cost),
                Decimal("0"),
            )
        )
        .select_from(StockLevel)
        .join(MedicineBatch, MedicineBatch.id == StockLevel.batch_id)
        .where(StockLevel.quantity_on_hand > 0)
    )

    return _money(Decimal(value.scalar_one())), items


async def _low_stock(
    session: AsyncSession, limit: int | None = LIST_LIMIT
) -> tuple[list[LowStockItem], int, int]:
    """The items at or below their reorder level.

    The count is of **every** such item, not of the rows on screen. A
    dashboard that says "3" because it could only show three is lying
    about the shop's stock.

    `limit` is `None` for the callers that need the **whole** set —
    the notification generator does, because an alert that stopped at
    the eighth medicine would silently omit the ninth.
    """
    # The stock is held per **batch**, and the medicine is reached
    # through the batch. The quantities are summed per medicine, so a
    # medicine with four batches reads as one line with the four
    # batches' stock added together — which is what "on hand" means to
    # somebody standing at the shelf.
    #
    # The totals and the condition both come from
    # `stock_status_service`, so this count and the `stock_status=low`
    # filter on the medicine and stock lists read **one** definition.
    # A dashboard that says "3" and a filter that returns 4 are the same
    # defect wearing two costumes.
    #
    # The join is an **outer** one, so a medicine with no stock rows at
    # all is counted: it has nothing on hand, which is the definition of
    # low. An inner join hid it from the count while the pharmacy ran
    # out of it.
    #
    # The figures come from the **coalesced** totals, so a medicine with
    # no stock reads as zero on hand rather than as `NULL`. The figures
    # are money, and `NULL` is not a quantity.
    stock = stock_status_service.medicine_stock_totals()
    on_hand = stock_status_service.zero_filled_on_hand(stock)
    available = stock_status_service.zero_filled_available(stock)

    query = (
        select(
            Medicine.id,
            Medicine.name,
            Medicine.generic_name,
            Medicine.reorder_level,
            on_hand.label("on_hand"),
            available.label("available"),
        )
        .select_from(Medicine)
        .outerjoin(stock, stock.c.medicine_id == Medicine.id)
        .where(
            Medicine.is_active.is_(True),
            stock_status_service.low_stock_condition(stock),
        )
        .order_by(available.asc(), Medicine.name.asc())
    )

    rows = list((await session.execute(query)).all())

    low = [
        LowStockItem(
            medicine_id=str(row.id),
            name=row.name,
            generic_name=row.generic_name,
            quantity_on_hand=pricing_service.quantity_str(row.on_hand),
            quantity_available=pricing_service.quantity_str(row.available),
            reorder_level=pricing_service.quantity_str(row.reorder_level),
        )
        for row in (rows if limit is None else rows[:limit])
    ]

    # The counts cover every item, not only the ones on screen.
    count_query = select(func.count()).select_from(query.order_by(None).subquery())
    total = int((await session.execute(count_query)).scalar_one())

    out_of_stock = sum(1 for row in rows if Decimal(row.on_hand) <= 0)

    return low, total, out_of_stock


async def _expiring_batches(
    session: AsyncSession,
    today: date,
    limit: int | None = LIST_LIMIT,
) -> tuple[list[ExpiringBatch], int, int, Decimal]:
    """The batches expiring within the horizon.

    Returns the list, the number expiring **soon** (within the week),
    the number expiring within the whole horizon, and the value at cost.

    `limit` is `None` for the callers that need the **whole** set — the
    notification generator does, for the same reason as the low-stock
    list.
    """
    horizon = today + timedelta(days=EXPIRY_HORIZON_DAYS)
    soon = today + timedelta(days=EXPIRY_SOON_DAYS)

    stock = (
        select(
            StockLevel.batch_id.label("batch_id"),
            func.coalesce(func.sum(StockLevel.quantity_on_hand), 0).label(
                "on_hand"
            ),
        )
        .group_by(StockLevel.batch_id)
        .subquery()
    )

    # The expiring batches are derived **once**, and everything else —
    # the list, the two counts, and the value — is computed from the
    # same derived rows. Deriving them separately for each figure is
    # how the list and the count drift apart, and it is how a query
    # ends up joining the batch table to itself.
    expiring = (
        select(
            MedicineBatch.id.label("batch_id"),
            MedicineBatch.medicine_id.label("medicine_id"),
            MedicineBatch.batch_number.label("batch_number"),
            MedicineBatch.expiry_date.label("expiry_date"),
            MedicineBatch.unit_cost.label("unit_cost"),
            Medicine.name.label("medicine_name"),
            stock.c.on_hand.label("on_hand"),
        )
        .select_from(MedicineBatch)
        .join(Medicine, Medicine.id == MedicineBatch.medicine_id)
        .join(stock, stock.c.batch_id == MedicineBatch.id)
        .where(
            MedicineBatch.expiry_date <= horizon,
            MedicineBatch.expiry_date >= today,
            MedicineBatch.status.notin_(UNSELLABLE_BATCH_STATUSES),
            stock.c.on_hand > 0,
        )
        .subquery()
    )

    query = select(expiring).order_by(expiring.c.expiry_date.asc())
    rows = list((await session.execute(query)).all())

    # Two counts, both from the database rather than from the rows on
    # screen: the batches expiring **soon** (within the week) and the
    # batches expiring within the whole horizon. A dashboard that says
    # "3" because it could only show three is lying about the shop's
    # stock.
    soon_count = int(
        (
            await session.execute(
                select(func.count())
                .select_from(expiring)
                .where(expiring.c.expiry_date <= soon)
            )
        ).scalar_one()
    )
    total_count = int(
        (await session.execute(select(func.count()).select_from(expiring))).scalar_one()
    )

    value = _money(
        Decimal(
            (
                await session.execute(
                    select(
                        func.coalesce(
                            func.sum(expiring.c.on_hand * expiring.c.unit_cost),
                            Decimal("0"),
                        )
                    ).select_from(expiring)
                )
            ).scalar_one()
        )
    )

    batches = [
        ExpiringBatch(
            batch_id=str(row.batch_id),
            medicine_id=str(row.medicine_id),
            medicine_name=row.medicine_name,
            batch_number=row.batch_number,
            expiry_date=row.expiry_date,
            days_remaining=(row.expiry_date - today).days,
            quantity_on_hand=pricing_service.quantity_str(row.on_hand),
        )
        for row in (rows if limit is None else rows[:limit])
    ]

    return batches, soon_count, total_count, value


async def _trend(
    session: AsyncSession, today: date, days: int = 14
) -> list[TrendPoint]:
    """The sales trend, oldest first.

    Every day in the window is present, including the days with no
    sales. A chart that omits the empty days draws a line through them
    and makes a quiet Tuesday look like a quiet Saturday.
    """
    from app.models.sale_returns import SaleReturn

    start_date = today - timedelta(days=days - 1)
    start = _day_start(start_date)
    end = _day_start(today + timedelta(days=1))

    result = await session.execute(
        select(Sale.posted_at, Sale.grand_total).where(
            Sale.status == STATUS_POSTED,
            Sale.posted_at >= start,
            Sale.posted_at < end,
        )
    )
    rows = result.all()

    daily: dict[date, list[Decimal]] = {}
    for posted_at, total in rows:
        if posted_at is None:
            continue
        day = _business_day(posted_at)
        daily.setdefault(day, []).append(Decimal(total))

    returns = await session.execute(
        select(SaleReturn.return_date, SaleReturn.total_amount).where(
            SaleReturn.status == "completed",
            SaleReturn.return_date >= start_date,
            SaleReturn.return_date <= today,
        )
    )
    returned: dict[date, list[Decimal]] = {}
    for return_date, total in returns.all():
        returned.setdefault(return_date, []).append(Decimal(total))

    points: list[TrendPoint] = []
    for offset in range(days):
        day = start_date + timedelta(days=offset)
        sale_totals = daily.get(day, [])
        return_totals = returned.get(day, [])
        net = sum(sale_totals, Decimal("0")) - sum(return_totals, Decimal("0"))
        points.append(
            TrendPoint(
                date=day,
                sales=_money(net),
                count=len(sale_totals),
            )
        )

    return points


async def _top_medicines(
    session: AsyncSession,
    start: datetime,
    end: datetime,
    limit: int = LIST_LIMIT,
) -> list[TopMedicine]:
    """The best-selling medicines in the window.

    The name comes from the sale line's **snapshot**, not from the
    medicine row, because the name on the invoice is the name that was
    sold. A medicine renamed since the sale would otherwise change what
    the sale says it was.
    """
    query = (
        select(
            SaleItem.medicine_id,
            func.min(SaleItem.medicine_name_snapshot).label("name"),
            func.min(SaleItem.generic_name_snapshot).label("generic_name"),
            func.coalesce(func.sum(SaleItem.quantity), 0).label("quantity"),
            func.coalesce(func.sum(SaleItem.line_total), Decimal("0")).label("total"),
        )
        .select_from(SaleItem)
        .join(Sale, Sale.id == SaleItem.sale_id)
        .where(
            Sale.status == STATUS_POSTED,
            Sale.posted_at >= start,
            Sale.posted_at < end,
        )
        .group_by(SaleItem.medicine_id)
        .order_by(func.sum(SaleItem.line_total).desc())
        .limit(limit)
    )

    rows = list((await session.execute(query)).all())

    return [
        TopMedicine(
            medicine_id=str(row.medicine_id),
            name=row.name,
            generic_name=row.generic_name,
            quantity_sold=pricing_service.quantity_str(row.quantity),
            total_sales=_money(row.total),
        )
        for row in rows
    ]


async def _recent_sales(
    session: AsyncSession, limit: int = LIST_LIMIT
) -> list[RecentSale]:
    """The most recent sales."""
    from app.models.customers import Customer

    query = (
        select(
            Sale.id,
            Sale.sale_number,
            Sale.customer_id,
            Customer.name.label("customer_name"),
            Sale.grand_total,
            Sale.payment_status,
            Sale.posted_at,
        )
        .select_from(Sale)
        .outerjoin(Customer, Customer.id == Sale.customer_id)
        .where(Sale.status == STATUS_POSTED)
        .order_by(Sale.posted_at.desc().nullslast(), Sale.created_at.desc())
        .limit(limit)
    )

    rows = list((await session.execute(query)).all())

    return [
        RecentSale(
            sale_id=str(row.id),
            sale_number=row.sale_number,
            customer_name=row.customer_name,
            grand_total=_money(row.grand_total),
            payment_status=row.payment_status,
            posted_at=row.posted_at,
        )
        for row in rows
    ]


async def _pending_prescriptions(
    session: AsyncSession, limit: int = LIST_LIMIT
) -> tuple[list[PendingPrescription], int]:
    """The prescriptions waiting to be dispensed.

    The count is of **every** waiting prescription, not of the rows on
    screen.
    """
    query = (
        select(
            Prescription.id,
            Prescription.prescription_number,
            Prescription.patient_name,
            Prescription.status,
            Prescription.priority,
            Prescription.issue_date,
            Prescription.valid_until,
        )
        .where(Prescription.status.in_(PRESCRIPTION_OPEN_STATUSES))
        .order_by(
            # The urgent ones first, then the oldest — a prescription
            # that has been waiting a month is the one somebody forgot.
            Prescription.priority.asc(),
            Prescription.issue_date.asc(),
        )
    )

    rows = list((await session.execute(query)).all())

    count = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Prescription)
                .where(Prescription.status.in_(PRESCRIPTION_OPEN_STATUSES))
            )
        ).scalar_one()
    )

    prescriptions = [
        PendingPrescription(
            prescription_id=str(row.id),
            prescription_number=row.prescription_number,
            patient_name=row.patient_name,
            status=row.status,
            priority=row.priority,
            issue_date=row.issue_date,
            valid_until=row.valid_until,
        )
        for row in rows[:limit]
    ]

    return prescriptions, count


async def _pending_purchase_orders(session: AsyncSession) -> int:
    """The purchase orders waiting for review."""
    result = await session.execute(
        select(func.count())
        .select_from(PurchaseOrder)
        .where(PurchaseOrder.status.in_(PURCHASE_ORDER_WAITING))
    )
    return int(result.scalar_one())


async def _stock_by_category(
    session: AsyncSession, limit: int = LIST_LIMIT
) -> list[CategoryStock]:
    """The stock on hand, grouped by category.

    The value is at **cost**, like the inventory figure, so the two
    agree. A category with no name — a medicine whose category was
    removed — is grouped under **"Uncategorised"** rather than
    dropped, because a medicine that vanishes from the chart is a
    medicine the manager has stopped seeing.
    """
    from app.models.categories import Category

    stock = (
        select(
            StockLevel.batch_id.label("batch_id"),
            func.coalesce(func.sum(StockLevel.quantity_on_hand), 0).label(
                "on_hand"
            ),
        )
        .group_by(StockLevel.batch_id)
        .subquery()
    )

    query = (
        select(
            func.coalesce(Category.name, "Uncategorised").label("name"),
            func.coalesce(func.sum(stock.c.on_hand), 0).label("quantity"),
            func.coalesce(
                func.sum(stock.c.on_hand * MedicineBatch.unit_cost), Decimal("0")
            ).label("value"),
        )
        .select_from(StockLevel)
        .join(MedicineBatch, MedicineBatch.id == StockLevel.batch_id)
        .join(Medicine, Medicine.id == MedicineBatch.medicine_id)
        .outerjoin(Category, Category.id == Medicine.category_id)
        .join(stock, stock.c.batch_id == StockLevel.batch_id)
        .where(stock.c.on_hand > 0)
        .group_by(Category.name)
        .order_by(func.sum(stock.c.on_hand * MedicineBatch.unit_cost).desc())
        .limit(limit)
    )

    rows = list((await session.execute(query)).all())

    return [
        CategoryStock(
            name=row.name,
            quantity=pricing_service.quantity_str(row.quantity),
            value=_money(row.value),
        )
        for row in rows
    ]


async def all_low_stock(
    session: AsyncSession,
) -> tuple[list[LowStockItem], int, int]:
    """**Every** item at or below its reorder level, not a glance.

    The dashboard shows **eight** of them — a glance, not a report —
    and a count that covers all of them. The notification generator
    needs the *whole* set: a notification that stopped at the eighth
    medicine would silently omit the ninth, and "no silent loss" is one
    of this project's three invariants.

    This is the **same** computation the dashboard uses, called with no
    limit. Not a second definition of "low stock" — the same one, with
    the page's cap taken off.
    """
    return await _low_stock(session, limit=None)


async def all_expiring_batches(
    session: AsyncSession,
    today: date,
) -> tuple[list[ExpiringBatch], int, int, Decimal]:
    """**Every** batch about to expire, not a glance.

    The same reasoning as `all_low_stock`: the dashboard's list is a
    glance of eight, and the generator must not stop at the eighth
    batch. The same computation, with the cap taken off.
    """
    return await _expiring_batches(session, today, limit=None)


async def build_dashboard(
    session: AsyncSession,
    *,
    today: date | None = None,
    location_id: uuid.UUID | None = None,
) -> Dashboard:
    """Build the dashboard.

    Every figure is computed from the transaction tables at the moment
    it is asked for. There is no cache and no counter table, so the
    dashboard cannot drift away from the sales it came from.
    """
    from app.services.reports_service import business_today

    business_date = today or business_today()
    now = datetime.now(UTC)

    today_start = _day_start(business_date)
    tomorrow_start = _day_start(business_date + timedelta(days=1))
    month_start = _day_start(_month_start(business_date))

    today_sales, today_count = await _sum_of_sales(
        session,
        today_start,
        tomorrow_start,
        first_business_date=business_date,
        last_business_date=business_date,
    )
    month_sales, month_count = await _sum_of_sales(
        session,
        month_start,
        tomorrow_start,
        first_business_date=_month_start(business_date),
        last_business_date=business_date,
    )

    today_average = _money(today_sales / today_count) if today_count else Decimal("0")
    month_average = _money(month_sales / month_count) if month_count else Decimal("0")

    inventory_value, inventory_items = await _inventory(session)
    low_stock, low_stock_count, out_of_stock_count = await _low_stock(session)
    expiring, expiring_soon, expiring_count, expiring_value = await _expiring_batches(
        session, business_date
    )
    pending_prescriptions, pending_prescription_count = await _pending_prescriptions(
        session
    )

    stats = DashboardStats(
        today_sales=today_sales,
        today_sales_count=today_count,
        today_average_ticket=today_average,
        month_sales=month_sales,
        month_sales_count=month_count,
        month_average_ticket=month_average,
        outstanding_balance=await _outstanding_balance(session),
        payables=await _payables(session),
        inventory_value=inventory_value,
        inventory_items=inventory_items,
        low_stock_count=low_stock_count,
        out_of_stock_count=out_of_stock_count,
        pending_prescriptions=pending_prescription_count,
        expiring_batches=expiring_count,
        expiring_soon=expiring_soon,
        expiring_value=expiring_value,
        pending_purchase_orders=await _pending_purchase_orders(session),
    )

    return Dashboard(
        generated_at=now,
        business_date=business_date,
        stats=stats,
        trend=await _trend(session, business_date),
        top_medicines=await _top_medicines(session, month_start, tomorrow_start),
        low_stock=low_stock,
        expiring=expiring,
        recent_sales=await _recent_sales(session),
        pending_prescriptions=pending_prescriptions,
        stock_by_category=await _stock_by_category(session),
    )
