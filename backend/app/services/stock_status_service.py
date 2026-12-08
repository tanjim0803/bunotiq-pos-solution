"""The one definition of "low stock".

This module exists because **"low stock" had two readings** and a filter
that silently did nothing. `medicines.reorder_level` is the threshold, and
the stock is held per **batch** and per **location**, so the quantity that
belongs against a reorder level is the medicine's **total available** —
summed across every batch — compared with **its own** reorder level.

That is the definition `dashboard_service._low_stock` already used to
compute `low_stock_count`. It is now the *only* definition: the dashboard,
the medicine list's `stock_status=low` filter and the stock list's
`stock_status=low` filter all read this module, so the count on the
dashboard and the rows on the filtered list can never disagree.

**Why the filter was silent.** Both services declared
`STOCK_STATUS_LOW = "low"` and then branched only on `in_stock` and
`out_of_stock`, so `low` fell through and returned **every row**. A value
that is accepted and does nothing looks exactly like a filter that works.
The parameter is now a closed set (see `StockStatus`), so an unrecognised
value is a `422` at the edge rather than a no-op.

**Two grains, one definition.** The medicine list is **per medicine**; the
stock list is **per (batch, location)**. The condition is the same, but it
is applied differently:

- The medicine list compares the medicine's summed available with its own
  reorder level — one medicine, one line, one verdict.
- The stock list returns the **rows** of a medicine that is low. A low
  medicine with two batches in two locations produces two rows, because the
  stock page is a shelf, not a summary. The rows with nothing on them are
  not returned: a row of zero stock is an **out-of-stock** row, and the
  `in_stock` / `out_of_stock` filters already answer for those.

**A medicine with no stock at all is the lowest there is.** The join to
the totals is an **outer** join, so a medicine that has never been
stocked — no batch, no row, no figure — is still judged, against
coalesced zeros. An inner join dropped it: there is no totals row to
join to, so the medicine vanished from the low list and from the
dashboard's count. That is the worst possible item to hide — it is the
medicine the shop is about to be asked for and cannot supply — and the
`on_hand <= 0` clause was written precisely to catch it. The clause was
unreachable for exactly the case that needs it most.
"""

import uuid
from decimal import Decimal
from typing import Literal

from sqlalchemy import ColumnElement, FromClause, Select, func, or_, select

from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.stock_levels import StockLevel

#: The closed set of stock statuses a row can be filtered by. The order
#: is the order the contract lists them in (api-contracts §3.1, §4.1).
StockStatus = Literal["in_stock", "low", "out_of_stock"]

#: The statuses, as plain strings, for the places that need the values
#: rather than the type.
STOCK_STATUS_IN_STOCK: StockStatus = "in_stock"
STOCK_STATUS_LOW: StockStatus = "low"
STOCK_STATUS_OUT_OF_STOCK: StockStatus = "out_of_stock"

#: Every status the contract accepts.
STOCK_STATUSES: tuple[StockStatus, ...] = (
    STOCK_STATUS_IN_STOCK,
    STOCK_STATUS_LOW,
    STOCK_STATUS_OUT_OF_STOCK,
)


def medicine_stock_totals() -> FromClause:
    """The per-medicine stock totals, as a subquery.

    Two figures per medicine, both summed over **every** batch and
    location:

    - `on_hand` — what is physically held.
    - `available` — on-hand minus reserved. **This** is the figure a
      reorder level is set against, because a reserved unit is already
      spoken for and will not be reordered against.

    The subquery is keyed by `medicine_id`, so joining it to a medicine is
    a lookup rather than an aggregate.
    """
    return (
        select(
            MedicineBatch.medicine_id.label("medicine_id"),
            func.coalesce(func.sum(StockLevel.quantity_on_hand), Decimal("0")).label(
                "on_hand"
            ),
            func.coalesce(func.sum(StockLevel.quantity_available), Decimal("0")).label(
                "available"
            ),
        )
        .select_from(StockLevel)
        .join(MedicineBatch, MedicineBatch.id == StockLevel.batch_id)
        .group_by(MedicineBatch.medicine_id)
        .subquery()
    )


def zero_filled_on_hand(totals: FromClause) -> ColumnElement[Decimal]:
    """`on_hand` from the totals, as zero when there is no totals row.

    An **outer** join leaves `on_hand` as `NULL` for a medicine that has
    no stock rows at all. `NULL` is not a quantity, and `NULL <= 0` is
    `NULL` rather than true — so the medicine would be judged by no
    clause at all and would appear in neither the low list nor the
    out-of-stock list. It would disappear.

    The coalescing is applied **after** the join, here, rather than
    inside the totals subquery: a subquery that coalesced its own
    figures would still have **no row** for a medicine with no stock, and
    an outer join to a missing row is a missing row.
    """
    return func.coalesce(totals.c.on_hand, Decimal("0"))


def zero_filled_available(totals: FromClause) -> ColumnElement[Decimal]:
    """`available` from the totals, as zero when there is no totals row.

    The companion to `zero_filled_on_hand`, and for the same reason.
    """
    return func.coalesce(totals.c.available, Decimal("0"))


def low_stock_condition(totals: FromClause) -> ColumnElement[bool]:
    """The condition that says a medicine is low on stock.

    `totals` is the `medicine_stock_totals()` subquery (or anything with
    the same `on_hand` / `available` / `medicine_id` columns). It must be
    joined to `medicines`, because the reorder level lives on the
    medicine and each medicine has its own.

    The rule is:

        available <= reorder_level **OR** on_hand <= 0

    Two clauses, and both are needed. A medicine whose available stock has
    fallen to its reorder level needs reordering **now**, even though it
    is still on the shelf. A medicine with nothing physically on hand
    needs reordering whatever its reorder level says — a reorder level of
    zero does not mean "never reorder".

    The comparison is `<=`, not `<`: a medicine sitting **exactly** at its
    reorder level is due to be reordered, and treating it as "fine" is how
    a shop runs out of something it still says it has.

    The figures are coalesced to zero first, so a medicine joined with an
    **outer** join — one with no stock rows at all — reads as zero on
    hand, and the `on_hand <= 0` clause reaches it. Without the
    coalescing, `NULL <= 0` is `NULL`, and the medicine is judged by the
    first clause alone, where `NULL <= reorder_level` is also `NULL`; the
    medicine is then in neither the low list nor the out-of-stock list.
    It disappears.
    """
    return or_(
        zero_filled_available(totals) <= Medicine.reorder_level,
        zero_filled_on_hand(totals) <= 0,
    )


def low_stock_medicine_ids() -> Select[uuid.UUID]:
    """The ids of every low-stock medicine.

    A ready-made query, so a caller that wants the ids does not have to
    remember to join the totals to the medicine before the condition can
    be applied. The condition needs `medicines.reorder_level`, so the
    join is part of the query, not the caller's job.

    The join is an **outer** join, and the totals are coalesced to zero,
    so a medicine with no stock rows at all is judged rather than
    dropped. See the module docstring.
    """
    totals = medicine_stock_totals()
    return (
        select(Medicine.id)
        .select_from(Medicine)
        .outerjoin(totals, totals.c.medicine_id == Medicine.id)
        .where(low_stock_condition(totals))
    )


def low_stock_medicine_ids_for(
    medicine_ids: list[uuid.UUID],
) -> Select[uuid.UUID]:
    """The ids of the **given** medicines that are low on stock.

    The same definition, narrowed to a set of medicines — for the places
    that already hold the ids and need the verdict rather than the rows.
    """
    totals = medicine_stock_totals()
    return (
        select(Medicine.id)
        .select_from(Medicine)
        .outerjoin(totals, totals.c.medicine_id == Medicine.id)
        .where(Medicine.id.in_(medicine_ids))
        .where(low_stock_condition(totals))
    )
