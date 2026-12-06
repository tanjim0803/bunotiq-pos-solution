"""Phase 7: `cash_movements.reference_id` becomes a UUID column.

Phase 7 found a type inconsistency while wiring the cash drawer to the
Finance group. `cash_movements.reference_id` was created in Phase 5 as
`VARCHAR(36)`, while the two other ledgers that carry the same idea —
`stock_movements.reference_id` (Phase 3) and `income_entries.reference_id`
(Phase 7) — are real UUID columns.

The difference is not cosmetic. A `VARCHAR` column accepts *any* string, so
a cash movement could point at a sale id, an expense id or a typo, and
nothing in the database would object. It also meant the application had to
remember to stringify every id it wrote, and a UUID object bound to a
`VARCHAR` parameter is rejected by PostgreSQL outright.

A cash movement always points at a **document**: the sale, the expense or
the income entry that moved the money. Every one of those has a UUID
primary key. So the column is a UUID column, and this migration says so.

The existing rows are converted with a guarded cast, so the migration
fails loudly on any row that is not a well-formed UUID rather than
silently writing a null over real data.

Downgrading returns the column to `VARCHAR(36)`, which is lossless in the
other direction — every UUID renders as a 36-character string.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0010_cash_movement_ref_uuid"
down_revision: str | Sequence[str] | None = "0009_finance_and_ledger"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Turn `reference_id` into a UUID column."""
    op.alter_column(
        "cash_movements",
        "reference_id",
        type_=postgresql.UUID(as_uuid=True),
        postgresql_using=(
            "CASE WHEN reference_id IS NULL THEN NULL ELSE reference_id::uuid END"
        ),
        existing_type=sa.String(length=36),
    )


def downgrade() -> None:
    """Turn `reference_id` back into a `VARCHAR(36)` column."""
    op.alter_column(
        "cash_movements",
        "reference_id",
        type_=sa.String(length=36),
        postgresql_using="reference_id::text",
        existing_type=postgresql.UUID(as_uuid=True),
    )
