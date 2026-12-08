"""Phase 9, Wave 6: the notifications.

This migration creates the two tables behind the **per-person inbox** —
the feature the contract specifies in §11.2-§11.4 and the frontend had
no endpoint to call.

**The gap this closes.** The permission key `notifications.manage` and
the `staff_members.notification_preferences` JSONB column have always
existed. What did not exist was the table, the model, the schema, the
service and the route — so the Notifications screen and the Notification
Settings screen both said "not built" and pointed at the dashboard,
where the alerts are computed but not per person.

**Two tables, and the split is the point.** A notification is a *fact*
about the shop; the fact is the same for everybody who needs to know
about it. So the fact is one row in `notifications`, and each person
who has to see it gets one row in `notification_recipients`. An inbox
built on a single table with a global "seen" flag would let one
person's reading clear it for everybody else.

**The content is append-only; the delivery state is not.** The
notification's title, message key, parameters and references record
what the server said and when, and they are never edited. The
`read_at` and `dismissed_at` on the recipient row are the only things
that change, because the person acting changed them. So `notifications`
carries the blanket `bunotiq_append_only()` guard and
`notification_recipients` carries none — the same split the stock
documents make between their headers and their lines.

**`bunotiq_append_only()` is re-declared here**, the way `0002`, `0007`,
`0009`, `0011` and `0014` do, so this migration is self-contained and a
fresh database does not depend on another migration's side effects
having survived.

**The dedupe key is unique among the rows that have one.** The
generator runs on a schedule and the shop's state does not change
between two runs, so a batch that was expiring yesterday is still
expiring today. Without the key the same alert would be raised every
night and the inbox would fill with copies of itself. The key is a hash
of *what* the notification is about and *when it applies*, so a
condition that is still true raises nothing, and a condition that has
been resolved and comes back raises a **new** notification rather than
reviving the old one.

**The message key, not a sentence.** `title` and `message_key` name
entries in the frontend's message catalogue and `message_params`
carries their parameters. The server never sends an English sentence
for the screen to print (api-contracts §1.3), and the frontend never
invents a title for a notification whose key it does not hold (F-111).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
#
# The id is **19 characters**, because `alembic_version.version_num` is
# a `varchar(32)` and a longer id fails the migration with a `DataError`
# when Alembic tries to write it — the revision is applied but the
# version stamp is not, which leaves the database claiming to be behind
# its own schema.
revision: str = "0016_notifications"
down_revision: str | Sequence[str] | None = "0015_quotations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The five notification types (data-dictionary §12.1).
NOTIFICATION_TYPES: tuple[str, ...] = (
    "low_stock",
    "expiry",
    "sale",
    "purchase",
    "system",
)

#: The three severities (data-dictionary §12.1).
SEVERITIES: tuple[str, ...] = ("info", "warning", "critical")


def upgrade() -> None:
    """Create the two tables and arm the append-only guard."""
    _create_notifications()
    _create_notification_recipients()
    _guard_notifications()


def downgrade() -> None:
    """Drop the two tables and their guard."""
    op.execute("DROP TRIGGER IF EXISTS trg_notifications_append_only ON notifications")

    op.drop_table("notification_recipients")
    op.drop_table("notifications")


# --- the tables ------------------------------------------------------------


def _create_notifications() -> None:
    """Create `notifications` — the content, and the fact."""
    op.create_table(
        "notifications",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "notification_type",
            sa.String(length=30),
            server_default="system",
            nullable=False,
        ),
        sa.Column(
            "severity", sa.String(length=20), server_default="info", nullable=False
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message_key", sa.String(length=120), nullable=False),
        sa.Column(
            "message_params",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("reference_type", sa.String(length=30), nullable=True),
        sa.Column("reference_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("entity_type", sa.String(length=30), nullable=True),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dedupe_key", sa.String(length=200), nullable=True),
        sa.Column(
            "is_dismissible", sa.Boolean(), server_default="true", nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "notification_type IN ('low_stock','expiry','sale','purchase','system')",
            name=op.f("ck_notifications_notification_type"),
        ),
        sa.CheckConstraint(
            "severity IN ('info','warning','critical')",
            name=op.f("ck_notifications_severity"),
        ),
    )
    # The dedupe key is unique among the rows that **have** one. A null
    # key is not a duplicate of anything, so the uniqueness is partial.
    op.create_index(
        op.f("uq_notifications_one_dedupe_key"),
        "notifications",
        ["dedupe_key"],
        unique=True,
        postgresql_where=sa.text("dedupe_key IS NOT NULL"),
    )
    op.create_index(
        op.f("ix_notifications_notification_type_created_at"),
        "notifications",
        ["notification_type", "created_at"],
    )
    op.create_index(op.f("ix_notifications_severity"), "notifications", ["severity"])
    op.create_index(
        op.f("ix_notifications_reference_type_reference_id"),
        "notifications",
        ["reference_type", "reference_id"],
    )
    op.create_index(op.f("ix_notifications_entity_id"), "notifications", ["entity_id"])


def _create_notification_recipients() -> None:
    """Create `notification_recipients` — who it was for, and what they did."""
    op.create_table(
        "notification_recipients",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("notification_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("staff_member_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "delivered_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["notification_id"],
            ["notifications.id"],
            name=op.f("fk_notification_recipients_notification_id_notifications"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["staff_member_id"],
            ["staff_members.id"],
            name=op.f("fk_notification_recipients_staff_member_id_staff_members"),
            ondelete="CASCADE",
        ),
    )
    # One recipient row per (notification, member). A notification is
    # delivered to a person once.
    op.create_index(
        op.f("uq_notification_recipients_one_per_staff"),
        "notification_recipients",
        ["notification_id", "staff_member_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_notification_recipients_staff_member_id"),
        "notification_recipients",
        ["staff_member_id"],
    )


# --- the guard -------------------------------------------------------------


def _guard_notifications() -> None:
    """Make `notifications` append-only.

    **The rule.** A notification records what the server said about the
    shop's state, and the moment it said it. Editing that record would
    mean the alert now says something other than what was true when it
    was raised, and there would be no way to tell.

    **The recipient rows are not guarded, and that is deliberate.** The
    `read_at` and `dismissed_at` columns are the delivery state, and
    the delivery state is the one thing about a notification that is
    *supposed* to change — it changes because the member acting changed
    it. A blanket append-only rule over the recipient table would make
    the inbox unusable.

    The function is re-declared with `CREATE OR REPLACE` so that this
    migration is self-contained, the same way `0002`, `0007`, `0009`,
    `0011` and `0014` do it.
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
        CREATE TRIGGER trg_notifications_append_only
        BEFORE UPDATE OR DELETE ON notifications
        FOR EACH ROW EXECUTE FUNCTION bunotiq_append_only();
        """
    )
