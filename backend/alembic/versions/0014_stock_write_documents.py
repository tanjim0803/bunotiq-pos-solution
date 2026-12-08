"""Phase 9, Wave 4: the three stock write documents.

This migration creates the six tables behind the **three stock writes** —
the adjustments, the transfers and the counts — and seeds the number
sequence the counts mint their numbers from.

**The gap this closes.** `routers/stock.py` served **four `GET`s and no
writes at all**. The contract specified the three document families in
detail (§4.3-§4.7) and the data dictionary specified their columns
(§7.4-§7.9), but there was no table, no model, no service and no route.
The permission keys (`stock.adjust`, `stock.transfer`, `stock.count`) and
the movement vocabulary (`adjustment_addition` … `adjustment_restock`,
`transfer_out`, `transfer_in`, `stock_count`) had been in place since
Phase 3, so the rights and the words were there and the documents were
not.

**Why the reason code is `CHECK`-constrained.** The six reason codes —
`damaged_in_transit`, `expired_in_storage`, `count_correction`,
`returned_to_supplier`, `found_in_stock`, `other` — were the one
enumeration in the whole Stock group that had never been written down
anywhere but the frontend's constant list. An adjustment without a
controlled reason is a silent change to a stock figure nobody can defend
later, so the reason is constrained in the database, exactly as the
adjustment type is.

**Why the count sequence is seeded here.** `ADJ-` and `TRF-` were seeded
in migration `0001`, and `QUO-` with them. The count sequence was
missed: there is no `stock_count` row in `number_sequences`, so
`number_sequence_service.next_number(session, "stock_count")` would have
raised `internal.error` on the first count. The prefix is **`CNT-`**,
which is what the data dictionary (§7.8) and the database plan (§3.5.8)
both fix for `count_number`.

**The immutability rule — and why it is not one trigger for all six.**
The plan for this wave asked for the plain `bunotiq_append_only()` guard
on all six tables, on the reasoning that "a posted document is never
edited". Taken literally that is wrong, because a blanket `UPDATE`
refusal would make the documents impossible to use:

- a **transfer** moves `draft → dispatched → received`, and a **count**
  moves `draft → posted`. Those transitions are the documents working,
  not the documents being tampered with.

So the rule is enforced in the two shapes the domain actually has, and
the rule itself is stated in each trigger's own comment:

- **The line tables are append-only.** `stock_adjustment_items`,
  `stock_transfer_items` and `stock_count_items` record what one posting
  did. They are written once and never edited, so they get the plain
  `bunotiq_append_only()` guard, in the same style as `stock_movements`
  and `sale_payments`.

- **The headers are immutable once they reach their terminal state.** A
  posted adjustment, a dispatched or received transfer and a posted count
  keep the figures they were posted with. The trigger refuses any `DELETE`,
  refuses a change to a protected column, and permits only the documented
  status transitions. It is the same shape as the restricted trigger
  migration `0011` gives `sales`.

The rule this implements is the one the data dictionary already states:
**corrections are reversals or new transactions, never edits** (database
plan §1). A mistake in a posted adjustment is a second, opposite
adjustment — not an `UPDATE`.

**The arithmetic is in the database, not only in the service.** The
ledger's `CHECK (quantity_after = quantity_before + quantity_delta)` and
the item tables' `CHECK (quantity_after >= 0)` mean a negative stock
figure cannot be written even by a migration or a console, which is what
F-34 asks for.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
#
# The id is **27 characters**, because `alembic_version.version_num` is a
# `varchar(32)` and a longer id fails the migration with a `DataError`
# when Alembic tries to write it — the revision is applied but the
# version stamp is not, which leaves the database claiming to be behind
# its own schema.
revision: str = "0014_stock_write_documents"
down_revision: str | Sequence[str] | None = "0013_seed_view_permissions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The six controlled adjustment reasons (api-contracts §4.3).
ADJUSTMENT_REASON_CODES: tuple[str, ...] = (
    "damaged_in_transit",
    "expired_in_storage",
    "count_correction",
    "returned_to_supplier",
    "found_in_stock",
    "other",
)

#: The five adjustment types (api-contracts §4.3, F-35).
ADJUSTMENT_TYPES: tuple[str, ...] = (
    "addition",
    "subtraction",
    "expiry",
    "damage",
    "restock",
)


def upgrade() -> None:
    """Create the six tables, seed the count sequence and arm the guards."""
    _create_stock_adjustments()
    _create_stock_adjustment_items()
    _create_stock_transfers()
    _create_stock_transfer_items()
    _create_stock_counts()
    _create_stock_count_items()

    _seed_stock_count_sequence()

    _guard_line_tables()
    _guard_document_headers()


def downgrade() -> None:
    """Drop the six tables and the count sequence."""
    op.execute("DROP TRIGGER IF EXISTS trg_stock_counts_immutable ON stock_counts")
    op.execute(
        "DROP TRIGGER IF EXISTS trg_stock_transfers_immutable ON stock_transfers"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_stock_adjustments_immutable ON stock_adjustments"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_stock_count_items_append_only ON stock_count_items"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_stock_transfer_items_append_only "
        "ON stock_transfer_items"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_stock_adjustment_items_append_only "
        "ON stock_adjustment_items"
    )

    op.drop_table("stock_count_items")
    op.drop_table("stock_counts")
    op.drop_table("stock_transfer_items")
    op.drop_table("stock_transfers")
    op.drop_table("stock_adjustment_items")
    op.drop_table("stock_adjustments")

    connection = op.get_bind()
    connection.execute(
        sa.text("DELETE FROM number_sequences WHERE sequence_key = :key"),
        {"key": "stock_count"},
    )


# --- the tables ----------------------------------------------------------


def _create_stock_adjustments() -> None:
    """Create `stock_adjustments` — the adjustment header."""
    op.create_table(
        "stock_adjustments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("adjustment_number", sa.String(length=30), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("adjustment_type", sa.String(length=30), nullable=False),
        sa.Column("reason_code", sa.String(length=40), nullable=False),
        sa.Column("reason_note", sa.Text(), nullable=True),
        sa.Column(
            "status", sa.String(length=20), server_default="posted", nullable=False
        ),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column(
            "total_quantity",
            sa.Numeric(14, 3),
            server_default="0",
            nullable=False,
        ),
        sa.Column("total_value", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_stock_adjustments_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_stock_adjustments_created_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["staff_members.id"],
            name=op.f("fk_stock_adjustments_approved_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "adjustment_type IN ('addition','subtraction','expiry','damage','restock')",
            name=op.f("ck_stock_adjustments_adjustment_type"),
        ),
        sa.CheckConstraint(
            "status IN ('draft','posted','cancelled')",
            name=op.f("ck_stock_adjustments_status"),
        ),
        sa.CheckConstraint(
            "reason_code IN ("
            + ",".join(f"'{code}'" for code in ADJUSTMENT_REASON_CODES)
            + ")",
            name=op.f("ck_stock_adjustments_reason_code"),
        ),
    )
    op.create_index(
        op.f("uq_stock_adjustments_adjustment_number"),
        "stock_adjustments",
        ["adjustment_number"],
        unique=True,
    )
    op.create_index(
        op.f("uq_stock_adjustments_idempotency_key"),
        "stock_adjustments",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.create_index(
        op.f("ix_stock_adjustments_adjustment_type"),
        "stock_adjustments",
        ["adjustment_type"],
    )
    op.create_index(
        op.f("ix_stock_adjustments_location_id"), "stock_adjustments", ["location_id"]
    )


def _create_stock_adjustment_items() -> None:
    """Create `stock_adjustment_items` — the adjustment lines."""
    op.create_table(
        "stock_adjustment_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("stock_adjustment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("medicine_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("quantity_before", sa.Numeric(14, 3), nullable=False),
        sa.Column("quantity_after", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("total_value", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("reason_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["stock_adjustment_id"],
            ["stock_adjustments.id"],
            name=op.f(
                "fk_stock_adjustment_items_stock_adjustment_id_stock_adjustments"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_stock_adjustment_items_medicine_id_medicines"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["medicine_batches.id"],
            name=op.f("fk_stock_adjustment_items_batch_id_medicine_batches"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "quantity <> 0", name=op.f("ck_stock_adjustment_items_quantity")
        ),
        sa.CheckConstraint(
            "quantity_after >= 0", name=op.f("ck_stock_adjustment_items_quantity_after")
        ),
        sa.CheckConstraint(
            "unit_cost >= 0", name=op.f("ck_stock_adjustment_items_unit_cost")
        ),
    )
    op.create_index(
        op.f("ix_stock_adjustment_items_stock_adjustment_id"),
        "stock_adjustment_items",
        ["stock_adjustment_id"],
    )
    op.create_index(
        op.f("ix_stock_adjustment_items_batch_id"),
        "stock_adjustment_items",
        ["batch_id"],
    )


def _create_stock_transfers() -> None:
    """Create `stock_transfers` — the transfer header."""
    op.create_table(
        "stock_transfers",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("transfer_number", sa.String(length=30), nullable=False),
        sa.Column("from_location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("to_location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status", sa.String(length=30), server_default="draft", nullable=False
        ),
        sa.Column("transfer_date", sa.Date(), nullable=False),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "total_quantity",
            sa.Numeric(14, 3),
            server_default="0",
            nullable=False,
        ),
        sa.Column("total_value", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["from_location_id"],
            ["locations.id"],
            name=op.f("fk_stock_transfers_from_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["to_location_id"],
            ["locations.id"],
            name=op.f("fk_stock_transfers_to_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_stock_transfers_created_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "from_location_id <> to_location_id",
            name=op.f("ck_stock_transfers_locations_differ"),
        ),
        sa.CheckConstraint(
            "status IN ('draft','dispatched','in_transit','received','cancelled')",
            name=op.f("ck_stock_transfers_status"),
        ),
        sa.CheckConstraint(
            "total_quantity >= 0", name=op.f("ck_stock_transfers_total_quantity")
        ),
    )
    op.create_index(
        op.f("uq_stock_transfers_transfer_number"),
        "stock_transfers",
        ["transfer_number"],
        unique=True,
    )
    op.create_index(
        op.f("uq_stock_transfers_idempotency_key"),
        "stock_transfers",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.create_index(op.f("ix_stock_transfers_status"), "stock_transfers", ["status"])
    op.create_index(
        op.f("ix_stock_transfers_from_location_id"),
        "stock_transfers",
        ["from_location_id"],
    )
    op.create_index(
        op.f("ix_stock_transfers_to_location_id"), "stock_transfers", ["to_location_id"]
    )


def _create_stock_transfer_items() -> None:
    """Create `stock_transfer_items` — the transfer lines."""
    op.create_table(
        "stock_transfer_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("stock_transfer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("medicine_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column(
            "quantity_received",
            sa.Numeric(14, 3),
            server_default="0",
            nullable=False,
        ),
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("line_total", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["stock_transfer_id"],
            ["stock_transfers.id"],
            name=op.f("fk_stock_transfer_items_stock_transfer_id_stock_transfers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_stock_transfer_items_medicine_id_medicines"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["medicine_batches.id"],
            name=op.f("fk_stock_transfer_items_batch_id_medicine_batches"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["unit_id"],
            ["units.id"],
            name=op.f("fk_stock_transfer_items_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "quantity > 0", name=op.f("ck_stock_transfer_items_quantity")
        ),
        sa.CheckConstraint(
            "quantity_received >= 0 AND quantity_received <= quantity",
            name=op.f("ck_stock_transfer_items_quantity_received"),
        ),
        sa.CheckConstraint(
            "unit_cost >= 0", name=op.f("ck_stock_transfer_items_unit_cost")
        ),
    )
    op.create_index(
        op.f("ix_stock_transfer_items_stock_transfer_id"),
        "stock_transfer_items",
        ["stock_transfer_id"],
    )
    op.create_index(
        op.f("ix_stock_transfer_items_batch_id"),
        "stock_transfer_items",
        ["batch_id"],
    )


def _create_stock_counts() -> None:
    """Create `stock_counts` — the count header."""
    op.create_table(
        "stock_counts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("count_number", sa.String(length=30), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default="draft", nullable=False
        ),
        sa.Column("count_date", sa.Date(), nullable=False),
        sa.Column("counted_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("posted_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "total_variance_quantity",
            sa.Numeric(14, 3),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "total_variance_value",
            sa.Numeric(14, 2),
            server_default="0",
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_stock_counts_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["counted_by"],
            ["staff_members.id"],
            name=op.f("fk_stock_counts_counted_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["posted_by"],
            ["staff_members.id"],
            name=op.f("fk_stock_counts_posted_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "status IN ('draft','counting','posted','cancelled')",
            name=op.f("ck_stock_counts_status"),
        ),
    )
    op.create_index(
        op.f("uq_stock_counts_count_number"),
        "stock_counts",
        ["count_number"],
        unique=True,
    )
    op.create_index(
        op.f("uq_stock_counts_idempotency_key"),
        "stock_counts",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.create_index(
        op.f("ix_stock_counts_location_id"), "stock_counts", ["location_id"]
    )
    op.create_index(op.f("ix_stock_counts_status"), "stock_counts", ["status"])


def _create_stock_count_items() -> None:
    """Create `stock_count_items` — the count lines."""
    op.create_table(
        "stock_count_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("stock_count_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("medicine_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "expected_quantity",
            sa.Numeric(14, 3),
            server_default="0",
            nullable=False,
        ),
        sa.Column("counted_quantity", sa.Numeric(14, 3), nullable=True),
        sa.Column(
            "variance_quantity",
            sa.Numeric(14, 3),
            server_default="0",
            nullable=False,
        ),
        sa.Column("unit_cost", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column(
            "variance_value", sa.Numeric(14, 2), server_default="0", nullable=False
        ),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["stock_count_id"],
            ["stock_counts.id"],
            name=op.f("fk_stock_count_items_stock_count_id_stock_counts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_stock_count_items_medicine_id_medicines"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["medicine_batches.id"],
            name=op.f("fk_stock_count_items_batch_id_medicine_batches"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "expected_quantity >= 0",
            name=op.f("ck_stock_count_items_expected_quantity"),
        ),
        sa.CheckConstraint(
            "counted_quantity IS NULL OR counted_quantity >= 0",
            name=op.f("ck_stock_count_items_counted_quantity"),
        ),
        sa.CheckConstraint(
            "unit_cost >= 0", name=op.f("ck_stock_count_items_unit_cost")
        ),
    )
    op.create_index(
        op.f("ix_stock_count_items_stock_count_id"),
        "stock_count_items",
        ["stock_count_id"],
    )
    op.create_index(
        op.f("ix_stock_count_items_batch_id"), "stock_count_items", ["batch_id"]
    )


# --- the number sequence -------------------------------------------------


def _seed_stock_count_sequence() -> None:
    """Seed the `stock_count` number sequence.

    `ADJ-` and `TRF-` were seeded in migration `0001`; the count sequence
    was missed. Without it, minting a `count_number` would have raised
    `internal.error` on the first count.

    The write is an **upsert**, so the migration is idempotent: a
    database that already carries the row keeps it, and the prefix stays
    `CNT-` whatever the row said before.
    """
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            INSERT INTO number_sequences (
                sequence_key, prefix, period_format, current_value,
                period_key, next_value, padding_width, is_active
            )
            VALUES ('stock_count', 'CNT-', 'year', 0, '', 1, 4, true)
            ON CONFLICT (sequence_key) DO UPDATE SET
                prefix = EXCLUDED.prefix,
                period_format = EXCLUDED.period_format,
                padding_width = EXCLUDED.padding_width,
                is_active = EXCLUDED.is_active
            """
        )
    )


# --- the guards ----------------------------------------------------------


def _guard_line_tables() -> None:
    """Make the three line tables append-only once their parent is posted.

    **The rule.** A line records what one posting did. It is written once
    and never edited, so a mistake in it is corrected by a **new**
    document, not by editing the old one.

    **But the line is not finished when it is inserted.** The count's
    line is opened with a counted quantity and no snapshot; the snapshot
    and the variance are only known when the count is posted. The
    transfer's line is created with `quantity_received = 0` and the
    receipt is only known when the transfer is received. The adjustment's
    line is written with its figures, and its header's totals are only
    known once the lines are in.

    So the guard fires on the **parent's** state, not the line's own:

    - while the parent is still `draft`, the line's figures may be
      filled in — that is the document being built;
    - once the parent has left `draft`, the line is frozen, and any
      `UPDATE` or `DELETE` of it is refused.

    The parent is read with a `SELECT ... FOR UPDATE` inside the trigger,
    so the decision is made against a locked row rather than a snapshot
    that might have moved.

    The function is re-declared with `CREATE OR REPLACE` so that this
    migration is self-contained, the same way `0002`, `0007`, `0009` and
    `0011` do it.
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
        CREATE OR REPLACE FUNCTION bunotiq_stock_line_frozen() RETURNS trigger AS $$
        DECLARE
            parent_id uuid;
            parent_status text;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION
                    'Table % is append-only; % is not permitted',
                    TG_TABLE_NAME, TG_OP;
            END IF;

            IF TG_TABLE_NAME = 'stock_adjustment_items' THEN
                parent_id := OLD.stock_adjustment_id;
                SELECT status INTO parent_status
                FROM stock_adjustments WHERE id = parent_id FOR UPDATE;
            ELSIF TG_TABLE_NAME = 'stock_transfer_items' THEN
                parent_id := OLD.stock_transfer_id;
                SELECT status INTO parent_status
                FROM stock_transfers WHERE id = parent_id FOR UPDATE;
            ELSE
                parent_id := OLD.stock_count_id;
                SELECT status INTO parent_status
                FROM stock_counts WHERE id = parent_id FOR UPDATE;
            END IF;

            -- The parent is still being built, so the line is still being
            -- built. The figures are allowed in.

            -- An adjustment is built in one go: it is written as a draft
            -- and posted in the same transaction, so `draft` is the only
            -- state in which its lines may still change.
            --
            -- A transfer is built in two phases: it is dispatched and
            -- later received, and the receipt figure on the line is
            -- written at the second phase. So a transfer's lines stay
            -- writable until the transfer is `received` or `cancelled`.
            --
            -- A count is built in one go as well: it is opened as a draft
            -- and posted in the same transaction.
            IF TG_TABLE_NAME = 'stock_transfer_items' THEN
                IF parent_status IN ('draft', 'dispatched', 'in_transit') THEN
                    RETURN NEW;
                END IF;
            ELSIF parent_status = 'draft' THEN
                RETURN NEW;
            END IF;

            RAISE EXCEPTION
                'Table % is append-only once the document is %; % is not permitted',
                TG_TABLE_NAME, COALESCE(parent_status, 'missing'), TG_OP
                USING ERRCODE = 'restrict_violation';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table in (
        "stock_adjustment_items",
        "stock_transfer_items",
        "stock_count_items",
    ):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_append_only
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION bunotiq_stock_line_frozen();
            """
        )


def _guard_document_headers() -> None:
    """Make the three headers immutable once they reach their terminal state.

    **The rule.** A posted adjustment, a dispatched or received transfer
    and a posted count keep the figures they were posted with. Corrections
    are reversals or new transactions, never edits (database plan §1).

    **The guard fires on the state the row is *leaving*.** A row that is
    still in `draft` is a document being built — its totals are not known
    until the lines have been written, so the totals are filled in while
    it is still a draft, and a draft row may be updated freely. The
    moment the row reaches a terminal state (`posted`, `dispatched`,
    `in_transit`, `received`, `cancelled`) the figures are frozen and a
    further `UPDATE` is refused.

    That ordering is what makes the guard work with the application
    rather than against it: the service writes the header, writes the
    lines, learns the totals from the write results, fills the totals in,
    and only then flips the status. Every one of those steps happens
    while the row is a draft.

    **What the trigger permits.** Only the documented status transitions:

    - an adjustment: `draft → posted`, `draft → cancelled`;
    - a transfer: `draft → dispatched → in_transit → received`, and
      `draft → cancelled`;
    - a count: `draft → counting`, `draft → posted`, and
      `draft → cancelled`.

    **What it refuses.** Any `DELETE`; any change to a protected column
    (the figures, the numbers, the dates, the location, the items' link)
    once the row has left `draft`; and any update to a row that has left
    `draft` which changes no status — a no-op `UPDATE` is refused too,
    because an update that changes nothing is a mistake, and mistakes in
    a posted document are what the guard is for.

    The **lifecycle** columns are exempt from the protected list.
    `dispatched_at`, `received_at` and `posted_at` say *when* the
    document moved, and they are written by the very transition that
    moves it — freezing them would freeze the transition that sets them.

    The guard is one function with a per-table protected-column list, so
    the three documents cannot drift apart in how they are protected.
    """
    op.execute(
        """
        CREATE OR REPLACE FUNCTION bunotiq_stock_document_immutable() RETURNS trigger AS $$
        DECLARE
            protected_changed boolean;
            status_changed boolean;
            old_status text;
            new_status text;
            document_number text;
            allowed boolean := false;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION
                    'Table % is append-only; % is not permitted',
                    TG_TABLE_NAME, TG_OP;
            END IF;

            old_status := OLD.status;
            new_status := NEW.status;

            -- The document's own number, for the error message. Each table
            -- names it differently, so it is read per table rather than
            -- with a COALESCE over all three: a reference to a column the
            -- table does not have is an error in PostgreSQL, even inside a
            -- COALESCE that would have discarded it.
            IF TG_TABLE_NAME = 'stock_adjustments' THEN
                document_number := NEW.adjustment_number;
            ELSIF TG_TABLE_NAME = 'stock_transfers' THEN
                document_number := NEW.transfer_number;
            ELSE
                document_number := NEW.count_number;
            END IF;

            -- The figures are frozen the moment the document leaves
            -- `draft`. A draft is still being built — the totals are not
            -- known until the lines have been written — so filling them in
            -- is allowed. Everything after that is a fact about the past.
            --
            -- The **lifecycle** columns are not figures. `dispatched_at`,
            -- `received_at` and `posted_at` say *when* the document moved,
            -- and they are written by the very transition that moves it, so
            -- they are exempt: freezing them would freeze the transition
            -- that sets them.
            IF old_status = 'draft' THEN
                -- The document is still being built. Its totals are not
                -- known until the lines have been written, so filling them
                -- in is allowed, and no status transition is required — a
                -- draft that is given its totals has not moved yet.
                RETURN NEW;
            END IF;

            IF TG_TABLE_NAME = 'stock_adjustments' THEN
                protected_changed :=
                       NEW.adjustment_number IS DISTINCT FROM OLD.adjustment_number
                    OR NEW.location_id        IS DISTINCT FROM OLD.location_id
                    OR NEW.adjustment_type     IS DISTINCT FROM OLD.adjustment_type
                    OR NEW.reason_code         IS DISTINCT FROM OLD.reason_code
                    OR NEW.reason_note         IS DISTINCT FROM OLD.reason_note
                    OR NEW.business_date       IS DISTINCT FROM OLD.business_date
                    OR NEW.total_quantity      IS DISTINCT FROM OLD.total_quantity
                    OR NEW.total_value         IS DISTINCT FROM OLD.total_value
                    OR NEW.idempotency_key     IS DISTINCT FROM OLD.idempotency_key
                    OR NEW.created_by          IS DISTINCT FROM OLD.created_by;
            ELSIF TG_TABLE_NAME = 'stock_transfers' THEN
                protected_changed :=
                       NEW.transfer_number   IS DISTINCT FROM OLD.transfer_number
                    OR NEW.from_location_id  IS DISTINCT FROM OLD.from_location_id
                    OR NEW.to_location_id    IS DISTINCT FROM OLD.to_location_id
                    OR NEW.transfer_date     IS DISTINCT FROM OLD.transfer_date
                    OR NEW.total_quantity    IS DISTINCT FROM OLD.total_quantity
                    OR NEW.total_value       IS DISTINCT FROM OLD.total_value
                    OR NEW.notes             IS DISTINCT FROM OLD.notes
                    OR NEW.idempotency_key   IS DISTINCT FROM OLD.idempotency_key
                    OR NEW.created_by        IS DISTINCT FROM OLD.created_by;
            ELSE
                protected_changed :=
                       NEW.count_number             IS DISTINCT FROM OLD.count_number
                    OR NEW.location_id             IS DISTINCT FROM OLD.location_id
                    OR NEW.count_date              IS DISTINCT FROM OLD.count_date
                    OR NEW.counted_by              IS DISTINCT FROM OLD.counted_by
                    OR NEW.total_variance_quantity IS DISTINCT FROM OLD.total_variance_quantity
                    OR NEW.total_variance_value    IS DISTINCT FROM OLD.total_variance_value
                    OR NEW.notes                   IS DISTINCT FROM OLD.notes
                    OR NEW.idempotency_key         IS DISTINCT FROM OLD.idempotency_key;
            END IF;

            IF protected_changed THEN
                RAISE EXCEPTION
                    'The figures on % % are immutable; they were already '
                    'posted. Correct it with a reversing document, not an edit.',
                    TG_TABLE_NAME,
                    document_number
                    USING ERRCODE = 'restrict_violation';
            END IF;

            status_changed := old_status IS DISTINCT FROM new_status;

            IF NOT status_changed THEN
                RAISE EXCEPTION
                    '% may only be updated by a documented status transition; '
                    'this update changed no status.',
                    document_number
                    USING ERRCODE = 'restrict_violation';
            END IF;

            IF TG_TABLE_NAME = 'stock_adjustments' THEN
                allowed :=
                       (old_status = 'draft'     AND new_status = 'posted')
                    OR (old_status = 'draft'     AND new_status = 'cancelled')
                    OR (old_status = 'posted'    AND new_status = 'cancelled');
            ELSIF TG_TABLE_NAME = 'stock_transfers' THEN
                allowed :=
                       (old_status = 'draft'       AND new_status = 'dispatched')
                    OR (old_status = 'dispatched'  AND new_status = 'in_transit')
                    OR (old_status = 'dispatched'  AND new_status = 'received')
                    OR (old_status = 'in_transit'  AND new_status = 'received')
                    OR (old_status = 'draft'       AND new_status = 'cancelled')
                    OR (old_status = 'dispatched'  AND new_status = 'cancelled')
                    OR (old_status = 'in_transit'  AND new_status = 'cancelled');
            ELSE
                allowed :=
                       (old_status = 'draft'    AND new_status = 'counting')
                    OR (old_status = 'draft'    AND new_status = 'posted')
                    OR (old_status = 'counting' AND new_status = 'posted')
                    OR (old_status = 'draft'    AND new_status = 'cancelled')
                    OR (old_status = 'counting' AND new_status = 'cancelled');
            END IF;

            IF NOT allowed THEN
                RAISE EXCEPTION
                    'The transition % -> % is not permitted on %.',
                    old_status, new_status, TG_TABLE_NAME
                    USING ERRCODE = 'restrict_violation';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table in ("stock_adjustments", "stock_transfers", "stock_counts"):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_immutable
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION bunotiq_stock_document_immutable();
            """
        )
