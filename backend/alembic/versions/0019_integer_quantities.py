"""Quantities stop being fractions and become whole numbers.

A pharmacy counts **units**. Ten tablets are ten, not `10.000`, and no
shelf anywhere holds `0.5` of a pack — a half tablet is dispensed from a
strip, but the strip itself is a whole unit and the shelf records the
strip. `NUMERIC(14,3)` was chosen in Phase 3 for a fractional unit the
domain does not have, and the three decimal places then leaked into every
quantity string the API returned (`"10.000"`), into the receipt, and into
the message catalogue.

So the 37 quantity columns — every `quantity*`, `*quantity`,
`pack_size`, `reorder_level` and conversion `factor` — become `INTEGER`.
Money stays `NUMERIC(14,2)` and rates stay `NUMERIC(7,4)`: a taka has
subunits and a percentage is a ratio, and neither is a count of things.

**The conversion is guarded, because PostgreSQL will not guard it.**
`numeric::integer` *rounds* — `2.5` becomes `3` without a word of
complaint, and a sale line that read ten-and-a-half units would be
recorded as eleven. That is exactly the silent corruption the system's
"no silent loss" rule exists to prevent, and it would happen inside a
migration that reports success. So every quantity column is counted for
fractional rows first and the migration raises if it finds any, leaving
the transaction rolled back and the data untouched. The operator then
fixes the rows by hand and runs it again.

The cast itself is lossless once that check passes: a whole number
written into `numeric(14,3)` reads back as `10.000`, and `10.000::integer`
is `10`. Server defaults (`'0'::numeric`, `'1'::numeric`) are left exactly
as PostgreSQL stores them — still correct on an integer column, and
untouched here so the schema differs from `0018` in the column type and
nothing else.

Downgrading widens the column back to `NUMERIC(14,3)`, which every
integer survives unchanged.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0019_integer_quantities"
down_revision: str | Sequence[str] | None = "0018_bank_and_appearance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: Every column in the schema that holds a quantity, as `(table, column)`.
#:
#: This is the whole migration, so it is worth being exact about what is
#: and is not in it. In: counts of things — units sold, units received,
#: units on a shelf, units counted, the pack size a medicine is sold in,
#: the level below which it must be reordered, and how many base units
#: one unit converts to. Out: money (`NUMERIC(14,2)`) and rates
#: (`NUMERIC(7,4)`), because neither is a count of things.
#:
#: The list is frozen here rather than discovered from the live schema at
#: run time. A migration that hunted for `numeric(14,3)` columns would
#: silently pick up a money column added by a later migration with an
#: unusual scale, and would fail on a quantity column that had already
#: been converted — the two failure modes are worse than the one this
#: has, which is that a *new* quantity column needs adding to the tuple.
_QUANTITY_COLUMNS: tuple[tuple[str, str], ...] = (
    # --- the catalogue -------------------------------------------------
    ("medicines", "pack_size"),
    ("medicines", "reorder_level"),
    ("medicine_unit_conversions", "factor"),
    # --- the shelf -----------------------------------------------------
    ("stock_levels", "quantity_on_hand"),
    ("stock_levels", "quantity_reserved"),
    ("stock_levels", "quantity_available"),
    ("stock_movements", "quantity_before"),
    ("stock_movements", "quantity_delta"),
    ("stock_movements", "quantity_after"),
    # --- what was written ----------------------------------------------
    ("stock_adjustments", "total_quantity"),
    ("stock_adjustment_items", "quantity"),
    ("stock_adjustment_items", "quantity_before"),
    ("stock_adjustment_items", "quantity_after"),
    ("stock_transfers", "total_quantity"),
    ("stock_transfer_items", "quantity"),
    ("stock_transfer_items", "quantity_received"),
    ("stock_counts", "total_variance_quantity"),
    ("stock_count_items", "expected_quantity"),
    ("stock_count_items", "counted_quantity"),
    ("stock_count_items", "variance_quantity"),
    # --- what was sold --------------------------------------------------
    ("sale_items", "quantity"),
    ("sale_return_items", "quantity"),
    ("sale_return_items", "restock_quantity"),
    # --- what was quoted ------------------------------------------------
    ("quotation_items", "quantity"),
    ("quotation_items", "available_quantity"),
    # --- what was bought ------------------------------------------------
    ("purchase_order_items", "quantity"),
    ("purchase_order_items", "received_quantity"),
    ("purchase_items", "quantity"),
    ("purchase_items", "received_quantity"),
    ("purchase_return_items", "quantity"),
    ("purchase_return_items", "restock_quantity"),
    ("goods_receipts", "total_quantity"),
    ("goods_receipt_items", "quantity"),
    ("goods_receipt_items", "rejection_quantity"),
    # --- what was prescribed --------------------------------------------
    ("prescription_items", "quantity"),
    ("prescription_items", "dispensed_quantity"),
    ("dispensing_items", "quantity"),
)


def upgrade() -> None:
    """Turn every quantity column into a whole number of units."""
    _refuse_fractional_quantities()

    for table_name, column_name in _QUANTITY_COLUMNS:
        op.alter_column(
            table_name,
            column_name,
            type_=sa.Integer(),
            postgresql_using=f"{column_name}::integer",
            existing_type=sa.Numeric(precision=14, scale=3),
        )


def downgrade() -> None:
    """Widen every quantity column back to `NUMERIC(14,3)`.

    Lossless in this direction: `10` becomes `10.000`, and the three
    decimal places are all zero because a whole number has none.
    """
    for table_name, column_name in _QUANTITY_COLUMNS:
        op.alter_column(
            table_name,
            column_name,
            type_=sa.Numeric(precision=14, scale=3),
            postgresql_using=f"{column_name}::numeric",
            existing_type=sa.Integer(),
        )


def _refuse_fractional_quantities() -> None:
    """Fail the migration if any quantity is a fraction of a unit.

    PostgreSQL's `numeric::integer` cast rounds rather than refuses, so
    without this check a shelf holding `2.5` units would be rewritten to
    `3` and the migration would report success. Every other guard in this
    system — the CHECK constraints, `pricing_service.quantity()` — is
    there for the same reason, and this is the last one, standing in
    front of the one operation none of them can observe.
    """
    offenders = [
        f"{table_name}.{column_name}"
        for table_name, column_name in _QUANTITY_COLUMNS
        if _fractional_rows(table_name, column_name)
    ]
    if offenders:
        raise RuntimeError(
            "Refusing to convert a fractional quantity to a whole number: "
            f"{', '.join(offenders)}. PostgreSQL would round these silently, "
            "so the migration has stopped with the data unchanged. Correct "
            "the rows by hand and run it again."
        )


def _fractional_rows(table_name: str, column_name: str) -> int:
    """How many rows of one table hold a fraction of a unit.

    A `NULL` is not a fraction — `NULL <> trunc(NULL)` is `NULL`, which
    `WHERE` drops — so an uncounted row never blocks the migration.
    """
    target = sa.table(table_name, sa.column(column_name))
    quantity = target.c[column_name]
    statement = sa.select(sa.func.count()).select_from(target).where(
        quantity != sa.func.trunc(quantity)
    )
    return int(op.get_bind().execute(statement).scalar() or 0)
