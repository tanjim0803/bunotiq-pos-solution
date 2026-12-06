"""Phase 7: Finance and the financial ledger.

The last three tables of the Finance group:

- **`expenses`** — the money the shop spent.
- **`income_entries`** — the money the shop received outside the till.
- **`financial_transactions`** — the financial ledger, a *register over* the
  source records rather than a replacement for them.

Three things are worth stating about this migration:

- **The `stock_movements` append-only trigger is added here.** The stock
  ledger was specified append-only but built in Phase 3 without the
  `bunotiq_append_only()` guard that the audit tables carry. Phase 6 found
  the gap while reconciling the docs against the database and recorded it
  as spec §16 defect 25; the data dictionary §14.4 says plainly that the
  guard did not exist. This migration installs it, so the guarantee is now
  a database-level fact rather than an application convention.

- **No permissions and no number sequences are seeded.** The Phase 7
  permissions — the five `finance.*` and the seven `reports.*` — were
  seeded in Phase 2, and the `EXP-`, `INC-` and `TXN-` sequences in
  Phase 1. Nothing here duplicates them.

- **No expenses and no income entries are seeded.** DEC-13 forbids fake
  business data: the pharmacy's own records start empty. An expense of
  "1,000" would be a lie the owner would have to delete.

The three tables are created in dependency order, and `financial_transactions`
comes last because it references the other two's documents only as soft
pointers — but it does foreign-key `payment_methods` and
`cash_register_sessions`, both of which exist.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0009_finance_and_ledger"
down_revision: str | Sequence[str] | None = "0008_purchasing_prescriptions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the three Finance tables and install the stock-ledger guard."""
    _create_expenses()
    _create_income_entries()
    _create_financial_transactions()
    _guard_stock_movements()


def _create_expenses() -> None:
    """Create `expenses` — the money the shop spent."""
    op.create_table(
        "expenses",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("expense_number", sa.String(length=30), nullable=False),
        sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("description", sa.String(length=250), nullable=False),
        sa.Column("payment_method_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("vendor_name", sa.String(length=200), nullable=True),
        sa.Column("receipt_number", sa.String(length=60), nullable=True),
        sa.Column(
            "cash_register_session_id", postgresql.UUID(as_uuid=True), nullable=True
        ),
        sa.Column(
            "status", sa.String(length=20), server_default="posted", nullable=False
        ),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category IN ('rent','utilities','salary','transport',"
            "'maintenance','supplies','other')",
            name=op.f("ck_expenses_category"),
        ),
        sa.CheckConstraint(
            "status IN ('draft','posted','cancelled')",
            name=op.f("ck_expenses_status"),
        ),
        sa.CheckConstraint("amount > 0", name=op.f("ck_expenses_amount")),
        sa.CheckConstraint("tax_amount >= 0", name=op.f("ck_expenses_tax_amount")),
        sa.ForeignKeyConstraint(
            ["payment_method_id"],
            ["payment_methods.id"],
            name=op.f("fk_expenses_payment_method_id_payment_methods"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["cash_register_session_id"],
            ["cash_register_sessions.id"],
            name=op.f("fk_expenses_cash_register_session_id_cash_register_sessions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_expenses_created_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_expenses")),
    )
    op.create_index(
        "uq_expenses_expense_number", "expenses", ["expense_number"], unique=True
    )
    op.create_index(
        "ix_expenses_category_expense_date", "expenses", ["category", "expense_date"]
    )
    op.create_index("ix_expenses_expense_date", "expenses", ["expense_date"])
    op.create_index(
        "uq_expenses_idempotency_key",
        "expenses",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )


def _create_income_entries() -> None:
    """Create `income_entries` — the money the shop received outside the till."""
    op.create_table(
        "income_entries",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("income_number", sa.String(length=30), nullable=False),
        sa.Column("income_date", sa.Date(), nullable=False),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("description", sa.String(length=250), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("payment_method_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reference_type", sa.String(length=30), nullable=True),
        sa.Column("reference_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "cash_register_session_id", postgresql.UUID(as_uuid=True), nullable=True
        ),
        sa.Column(
            "status", sa.String(length=20), server_default="posted", nullable=False
        ),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source IN ('sales','services','refunds','other')",
            name=op.f("ck_income_entries_source"),
        ),
        sa.CheckConstraint(
            "status IN ('draft','posted','cancelled')",
            name=op.f("ck_income_entries_status"),
        ),
        sa.CheckConstraint("amount > 0", name=op.f("ck_income_entries_amount")),
        sa.ForeignKeyConstraint(
            ["payment_method_id"],
            ["payment_methods.id"],
            name=op.f("fk_income_entries_payment_method_id_payment_methods"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["cash_register_session_id"],
            ["cash_register_sessions.id"],
            name=op.f(
                "fk_income_entries_cash_register_session_id_cash_register_sessions"
            ),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_income_entries_created_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_income_entries")),
    )
    op.create_index(
        "uq_income_entries_income_number",
        "income_entries",
        ["income_number"],
        unique=True,
    )
    op.create_index(
        "ix_income_entries_source_income_date",
        "income_entries",
        ["source", "income_date"],
    )
    op.create_index("ix_income_entries_income_date", "income_entries", ["income_date"])
    op.create_index(
        "uq_income_entries_idempotency_key",
        "income_entries",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )


def _create_financial_transactions() -> None:
    """Create `financial_transactions` — the financial ledger."""
    op.create_table(
        "financial_transactions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("transaction_code", sa.String(length=30), nullable=False),
        sa.Column("transaction_type", sa.String(length=30), nullable=False),
        sa.Column("direction", sa.String(length=10), nullable=False),
        sa.Column("transaction_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column(
            "currency_code", sa.CHAR(length=3), server_default="BDT", nullable=False
        ),
        sa.Column("source_type", sa.String(length=30), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_number", sa.String(length=30), nullable=True),
        sa.Column("party_type", sa.String(length=20), nullable=True),
        sa.Column("party_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("payment_method_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "cash_register_session_id", postgresql.UUID(as_uuid=True), nullable=True
        ),
        sa.Column("description", sa.String(length=250), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "direction IN ('in','out')",
            name=op.f("ck_financial_transactions_direction"),
        ),
        sa.CheckConstraint(
            "amount <> 0", name=op.f("ck_financial_transactions_amount")
        ),
        sa.ForeignKeyConstraint(
            ["payment_method_id"],
            ["payment_methods.id"],
            name=op.f("fk_financial_transactions_payment_method_id_payment_methods"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["cash_register_session_id"],
            ["cash_register_sessions.id"],
            name=op.f(
                "fk_financial_transactions_cash_register_session_id_cash_register_sessions"
            ),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_financial_transactions")),
    )
    op.create_index(
        "uq_financial_transactions_transaction_code",
        "financial_transactions",
        ["transaction_code"],
        unique=True,
    )
    op.create_index(
        "ix_financial_transactions_source_type_source_id",
        "financial_transactions",
        ["source_type", "source_id"],
    )
    op.create_index(
        "ix_financial_transactions_transaction_type_transaction_date",
        "financial_transactions",
        ["transaction_type", "transaction_date"],
    )
    op.create_index(
        "ix_financial_transactions_transaction_date",
        "financial_transactions",
        ["transaction_date"],
    )
    op.create_index(
        "ix_financial_transactions_party_type_party_id",
        "financial_transactions",
        ["party_type", "party_id"],
    )


def _guard_stock_movements() -> None:
    """Make `stock_movements` append-only at the database level.

    The stock ledger was specified append-only but was built in Phase 3
    without the guard. Until now, "never update a movement" was an
    **application convention** — a convention and not a guarantee
    (spec §16 defect 25). The trigger makes it a guarantee.

    The function is created with `CREATE OR REPLACE` so that this migration
    works on its own, and so that the `0002` definition is left untouched.
    """
    op.execute(
        """
        CREATE OR REPLACE FUNCTION bunotiq_append_only() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'Table % is append-only; % is not permitted',
                TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_stock_movements_append_only
        BEFORE UPDATE OR DELETE ON stock_movements
        FOR EACH ROW EXECUTE FUNCTION bunotiq_append_only();
        """
    )


def downgrade() -> None:
    """Drop the trigger and the three Finance tables."""
    op.execute(
        "DROP TRIGGER IF EXISTS trg_stock_movements_append_only ON stock_movements"
    )

    op.drop_table("financial_transactions")
    op.drop_table("income_entries")
    op.drop_table("expenses")
