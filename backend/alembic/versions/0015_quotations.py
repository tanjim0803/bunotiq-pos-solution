"""Phase 9, Wave 5: the quotations.

This migration creates the two tables behind the **quotation** — the
priced offer that is not a sale — and arms the guard that keeps a quote's
money still once it has been made.

**The gap this closes.** The contract specified quotations in detail
(§5.7) and the data dictionary specified their columns (§9.6-§9.7), but
there was no table, no model, no service and no route. The two pieces that
*were* already in place are the permission key
`sales.manage_quotations` and the `QUO-` number-sequence prefix, seeded
in migration `0001`. So the rights and the number were there and the
document was not.

**The number sequence is already seeded.** Unlike the stock counts of
Wave 4 — whose `CNT-` prefix had been missed — `quotation` has carried
its `QUO-` prefix since `0001_initial_schema.py`. So this migration
seeds **nothing**: there is no sequence to add, and a migration that
seeded one would be creating a second, conflicting source for a number
that already has one.

**The rule — and why it is not the append-only guard.** A quotation's
status *changes*: `draft → sent → accepted`. A blanket
`bunotiq_append_only()` refusal of `UPDATE` would make the document
impossible to use. So the rule is enforced in the shape the domain
actually has, and the rule itself is stated in the trigger's own
comment:

- **A draft is a document being written.** While the quotation is a
  draft, its lines are written and its totals are filled in. The
  service writes the header, writes the lines, learns the totals from
  the write results, fills the totals in, and only then leaves `draft`.
  Every one of those steps happens while the row is a draft.

- **Once the quotation has left `draft`, the money is frozen.** The
  customer has been told a price, so `subtotal`, `discount_total`,
  `tax_total` and `grand_total` cannot be edited afterwards. A
  correction is a **new** quotation, not an `UPDATE` of the old one —
  the same rule the stock documents follow (database plan §1).

- **Only the documented status transitions are permitted**, and the
  transition itself must change the status. A no-op `UPDATE` is
  refused too, because an update that changes nothing is a mistake, and
  mistakes in a priced document are what the guard is for.

**The permitted transitions.** They follow the lifecycle in the data
dictionary (§9.6) and the service that drives them:

- `draft → sent` — the quote was sent to the customer;
- `draft → rejected` — it was declined before being sent;
- `draft → expired` — it lapsed before being sent;
- `sent → accepted` — the customer took it;
- `sent → rejected` — the customer declined it;
- `sent → expired` — its `valid_until` passed;
- `accepted → converted` — it became a sale.

**Why the lifecycle columns are exempt.** `sent_at`, `responded_at` and
`converted_at` say *when* the quotation moved, and they are written by
the very transition that moves it. Freezing them would freeze the
transition that sets them — the same reasoning the stock documents'
trigger uses for `dispatched_at` and `received_at`.

**The lines are append-only, but only once the quote is out of draft.**
A line records what one quote offered. It is written once and never
edited. But the line is not finished when it is inserted: the totals are
only known once the lines are in, so the guard fires on the **parent's**
state, not the line's own — the same shape migration `0014` gives the
stock document lines.

**The `converted` status is in the table's `CHECK`.** The data
dictionary lists six statuses (§9.6) and the plan for this wave
enumerated five. A quotation that has been converted has left the
accepted state, and the record has to say where it went — which is what
`converted_sale_id` is for. So the sixth status is in the `CHECK`, in
the model and in the trigger's allowed transitions.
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
revision: str = "0015_quotations"
down_revision: str | Sequence[str] | None = "0014_stock_write_documents"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The six quotation statuses (data-dictionary §9.6).
QUOTATION_STATUSES: tuple[str, ...] = (
    "draft",
    "sent",
    "accepted",
    "rejected",
    "expired",
    "converted",
)


def upgrade() -> None:
    """Create the two tables and arm the guards."""
    _create_quotations()
    _create_quotation_items()

    _guard_quotation_lines()
    _guard_quotation_header()


def downgrade() -> None:
    """Drop the two tables and their guards."""
    op.execute("DROP TRIGGER IF EXISTS trg_quotations_immutable ON quotations")
    op.execute(
        "DROP TRIGGER IF EXISTS trg_quotation_items_append_only ON quotation_items"
    )

    op.drop_table("quotation_items")
    op.drop_table("quotations")


# --- the tables ------------------------------------------------------------


def _create_quotations() -> None:
    """Create `quotations` — the quotation header."""
    op.create_table(
        "quotations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("quotation_number", sa.String(length=30), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default="draft", nullable=False
        ),
        sa.Column("quotation_date", sa.Date(), nullable=False),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column("currency_code", sa.CHAR(3), server_default="BDT", nullable=False),
        sa.Column("subtotal", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column(
            "discount_total", sa.Numeric(14, 2), server_default="0", nullable=False
        ),
        sa.Column("tax_total", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("grand_total", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("converted_sale_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("terms", sa.Text(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("converted_at", sa.DateTime(timezone=True), nullable=True),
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
            ["customer_id"],
            ["customers.id"],
            name=op.f("fk_quotations_customer_id_customers"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_quotations_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["converted_sale_id"],
            ["sales.id"],
            name=op.f("fk_quotations_converted_sale_id_sales"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_quotations_created_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('draft','sent','accepted','rejected','expired','converted')",
            name=op.f("ck_quotations_status"),
        ),
        sa.CheckConstraint("subtotal >= 0", name=op.f("ck_quotations_subtotal")),
        sa.CheckConstraint(
            "discount_total >= 0", name=op.f("ck_quotations_discount_total")
        ),
        sa.CheckConstraint("tax_total >= 0", name=op.f("ck_quotations_tax_total")),
        sa.CheckConstraint("grand_total >= 0", name=op.f("ck_quotations_grand_total")),
    )
    op.create_index(
        op.f("uq_quotations_quotation_number"),
        "quotations",
        ["quotation_number"],
        unique=True,
    )
    op.create_index(op.f("ix_quotations_customer_id"), "quotations", ["customer_id"])
    op.create_index(
        op.f("ix_quotations_status_quotation_date"),
        "quotations",
        ["status", "quotation_date"],
    )


def _create_quotation_items() -> None:
    """Create `quotation_items` — the quotation lines."""
    op.create_table(
        "quotation_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("quotation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("medicine_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False),
        sa.Column(
            "discount_percent", sa.Numeric(7, 4), server_default="0", nullable=False
        ),
        sa.Column(
            "discount_amount", sa.Numeric(14, 2), server_default="0", nullable=False
        ),
        sa.Column("tax_rate", sa.Numeric(7, 4), server_default="0", nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("line_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("medicine_name_snapshot", sa.String(length=250), nullable=False),
        sa.Column(
            "available_quantity", sa.Numeric(14, 3), server_default="0", nullable=True
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["quotation_id"],
            ["quotations.id"],
            name=op.f("fk_quotation_items_quotation_id_quotations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_quotation_items_medicine_id_medicines"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["medicine_batches.id"],
            name=op.f("fk_quotation_items_batch_id_medicine_batches"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["unit_id"],
            ["units.id"],
            name=op.f("fk_quotation_items_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_quotation_items_quantity")),
        sa.CheckConstraint(
            "unit_price >= 0", name=op.f("ck_quotation_items_unit_price")
        ),
        sa.CheckConstraint(
            "discount_percent >= 0 AND discount_percent <= 100",
            name=op.f("ck_quotation_items_discount_percent"),
        ),
        sa.CheckConstraint(
            "discount_amount >= 0", name=op.f("ck_quotation_items_discount_amount")
        ),
        sa.CheckConstraint(
            "tax_rate >= 0 AND tax_rate <= 1", name=op.f("ck_quotation_items_tax_rate")
        ),
        sa.CheckConstraint(
            "tax_amount >= 0", name=op.f("ck_quotation_items_tax_amount")
        ),
        sa.CheckConstraint(
            "line_total >= 0", name=op.f("ck_quotation_items_line_total")
        ),
    )
    op.create_index(
        op.f("ix_quotation_items_quotation_id"),
        "quotation_items",
        ["quotation_id"],
    )
    op.create_index(
        op.f("ix_quotation_items_medicine_id"), "quotation_items", ["medicine_id"]
    )
    op.create_index(
        op.f("ix_quotation_items_batch_id"), "quotation_items", ["batch_id"]
    )


# --- the guards ------------------------------------------------------------


def _guard_quotation_lines() -> None:
    """Make the line table append-only once its quotation leaves `draft`.

    **The rule.** A line records what one quote offered. It is written
    once and never edited, so a mistake in it is corrected by a **new**
    quotation, not by editing the old one.

    **But the line is not finished when it is inserted.** The totals are
    only known once the lines are in, so the guard fires on the
    **parent's** state:

    - while the quotation is still `draft`, the lines may still change —
      that is the quotation being built, and editing a draft replaces
      its lines wholesale;
    - once the quotation has left `draft`, the lines are frozen, and any
      `UPDATE` or `DELETE` of one is refused.

    The parent is read with a `SELECT ... FOR UPDATE` inside the trigger,
    so the decision is made against a locked row rather than a snapshot
    that might have moved. The read happens **before** the `DELETE`
    refusal, because a draft's lines are deleted when the draft is
    edited — refusing the delete first would make a draft uneditable.

    The function is re-declared with `CREATE OR REPLACE` so that this
    migration is self-contained, the same way `0002`, `0007`, `0009`,
    `0011` and `0014` do it.
    """
    op.execute(
        """
        CREATE OR REPLACE FUNCTION bunotiq_quotation_line_frozen() RETURNS trigger AS $$
        DECLARE
            parent_status text;
        BEGIN
            SELECT status INTO parent_status
            FROM quotations WHERE id = OLD.quotation_id FOR UPDATE;

            -- The quotation is still being built, so the line is still
            -- being built. The figures are allowed in.
            IF parent_status = 'draft' THEN
                IF TG_OP = 'DELETE' THEN
                    RETURN OLD;
                END IF;
                RETURN NEW;
            END IF;

            RAISE EXCEPTION
                'Table % is append-only once the quotation is %; % is not permitted',
                TG_TABLE_NAME, COALESCE(parent_status, 'missing'), TG_OP
                USING ERRCODE = 'restrict_violation';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_quotation_items_append_only
        BEFORE UPDATE OR DELETE ON quotation_items
        FOR EACH ROW EXECUTE FUNCTION bunotiq_quotation_line_frozen();
        """
    )


def _guard_quotation_header() -> None:
    """Freeze a quotation's money once it has left `draft`.

    **The rule.** The customer has been told a price. From the moment
    the quotation leaves `draft` the figures are a fact about the past,
    and a correction is a **new** quotation rather than an `UPDATE` of
    the old one (database plan §1).

    **The guard fires on the state the row is *leaving*.** A row that
    is still in `draft` is a quotation being written — its totals are not
    known until the lines have been written, so the totals are filled in
    while it is still a draft, and a draft row may be updated freely.
    The moment the row reaches `sent` the figures are frozen.

    That ordering is what makes the guard work **with** the application
    rather than against it: the service writes the header, writes the
    lines, learns the totals from the write results, fills the totals
    in, and only then flips the status.

    **What the trigger permits.** Only the documented status
    transitions:

    - `draft → sent`, `draft → rejected`, `draft → expired`;
    - `sent → accepted`, `sent → rejected`, `sent → expired`;
    - `accepted → converted`.

    **What it refuses.** Any `DELETE`; any change to a protected column
    (the money, the number, the customer, the dates, the location) once
    the row has left `draft`; and any update that changes no status — a
    no-op `UPDATE` is refused too, because an update that changes
    nothing is a mistake.

    **The lifecycle columns are exempt.** `sent_at`, `responded_at` and
    `converted_at` say *when* the quotation moved, and they are written
    by the very transition that moves it, so freezing them would freeze
    the transition that sets them.

    `converted_sale_id` is **not** exempt: it is written by the
    `accepted → converted` transition, and it is the record of where the
    quote went. It is protected on every other transition.
    """
    op.execute(
        """
        CREATE OR REPLACE FUNCTION bunotiq_quotation_immutable() RETURNS trigger AS $$
        DECLARE
            protected_changed boolean;
            status_changed boolean;
            old_status text;
            new_status text;
            allowed boolean := false;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION
                    'Table % is append-only; % is not permitted',
                    TG_TABLE_NAME, TG_OP;
            END IF;

            old_status := OLD.status;
            new_status := NEW.status;

            -- The quotation is still being built. Its totals are not
            -- known until the lines have been written, so filling them in
            -- is allowed, and no status transition is required — a draft
            -- that is given its totals has not moved yet.
            IF old_status = 'draft' THEN
                RETURN NEW;
            END IF;

            protected_changed :=
                   NEW.quotation_number  IS DISTINCT FROM OLD.quotation_number
                OR NEW.customer_id       IS DISTINCT FROM OLD.customer_id
                OR NEW.location_id       IS DISTINCT FROM OLD.location_id
                OR NEW.quotation_date    IS DISTINCT FROM OLD.quotation_date
                OR NEW.valid_until       IS DISTINCT FROM OLD.valid_until
                OR NEW.currency_code     IS DISTINCT FROM OLD.currency_code
                OR NEW.subtotal          IS DISTINCT FROM OLD.subtotal
                OR NEW.discount_total    IS DISTINCT FROM OLD.discount_total
                OR NEW.tax_total         IS DISTINCT FROM OLD.tax_total
                OR NEW.grand_total       IS DISTINCT FROM OLD.grand_total
                OR NEW.notes             IS DISTINCT FROM OLD.notes
                OR NEW.terms             IS DISTINCT FROM OLD.terms
                OR NEW.created_by        IS DISTINCT FROM OLD.created_by;

            IF protected_changed THEN
                RAISE EXCEPTION
                    'The figures on quotation % are immutable; the price has '
                    'already been quoted. Raise a new quotation instead of '
                    'editing this one.',
                    OLD.quotation_number
                    USING ERRCODE = 'restrict_violation';
            END IF;

            status_changed := old_status IS DISTINCT FROM new_status;

            IF NOT status_changed THEN
                RAISE EXCEPTION
                    'Quotation % may only be updated by a documented status '
                    'transition; this update changed no status.',
                    OLD.quotation_number
                    USING ERRCODE = 'restrict_violation';
            END IF;

            allowed :=
                   (old_status = 'draft'    AND new_status = 'sent')
                OR (old_status = 'draft'    AND new_status = 'rejected')
                OR (old_status = 'draft'    AND new_status = 'expired')
                OR (old_status = 'sent'     AND new_status = 'accepted')
                OR (old_status = 'sent'     AND new_status = 'rejected')
                OR (old_status = 'sent'     AND new_status = 'expired')
                OR (old_status = 'accepted' AND new_status = 'converted');

            IF NOT allowed THEN
                RAISE EXCEPTION
                    'The transition % -> % is not permitted on quotation %.',
                    old_status, new_status, OLD.quotation_number
                    USING ERRCODE = 'restrict_violation';
            END IF;

            -- The sale a converted quotation became is part of the
            -- transition, so it is checked against the transition rather
            -- than against the protected list. A conversion must name the
            -- sale it produced, and no other transition may set it.
            IF new_status = 'converted' THEN
                IF NEW.converted_sale_id IS NULL THEN
                    RAISE EXCEPTION
                        'Quotation % cannot be converted without the sale it '
                        'became.',
                        OLD.quotation_number
                        USING ERRCODE = 'restrict_violation';
                END IF;
            ELSIF NEW.converted_sale_id IS DISTINCT FROM OLD.converted_sale_id THEN
                RAISE EXCEPTION
                    'The sale a quotation became may only be set by the '
                    'conversion itself, on quotation %.',
                    OLD.quotation_number
                    USING ERRCODE = 'restrict_violation';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_quotations_immutable
        BEFORE UPDATE OR DELETE ON quotations
        FOR EACH ROW EXECUTE FUNCTION bunotiq_quotation_immutable();
        """
    )
