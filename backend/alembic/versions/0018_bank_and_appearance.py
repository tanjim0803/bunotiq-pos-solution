"""Phase 9, Wave 7: the bank's account details and the shop's palette.

This migration creates the two tables behind the last two settings
gaps — the **bank account** the shop's customers pay into, and the
**appearance** the shop's screens are painted with.

**The gap this closes.** The api-contracts (§12) named
`GET`/`POST /api/v1/settings/bank-accounts`,
`PATCH`/`DELETE /api/v1/settings/bank-accounts/{id}` and
`GET`/`PUT /api/v1/settings/appearance`, and named **nothing** at
all for the table behind them. So there was no table, no model, no
schema, no service and no route, and the frontend's
`/settings/payment` screen said "not available in this build" where
the bank details should have been.

**`bank_accounts` is a soft-deleted table, and the reason is a printed
receipt.** The bank details appear on an invoice, and an invoice is
paper that has already been handed to a customer. A hard delete would
leave that paper pointing at a row that no longer exists, and the shop
would be unable to answer "which account did we print on that
invoice?" — so a deleted account keeps its row, with `deleted_at` set,
and the reference survives.

**The account number is a sensitive figure.** It is the shop's own
banking detail, and `REDACTED_KEYS` in `app/core/logging.py` carries
`card_number` and `cvv` but **not** `account_number` or
`routing_number` — so before this wave a request body logged whole
would have carried the shop's bank account into the log store. The
logging module gains both keys as part of this wave.

**`appearance_settings` is one row, and the palette is an override.**
The theme already works: the top bar's toggle writes `bunotiq-theme` to
`localStorage` and `public/theme-init.js` reads it before the first
paint. What was missing was the **palette** — the colours that are
compiled into `frontend/src/app/globals.css`. Those stay compiled in,
because the build must not depend on a database to be legible. The
table holds the shop's **override**, and the endpoint's answer is
applied by the frontend as a CSS-variable override on top of the
compiled palette. An empty table is a valid answer: it means the shop
uses the application's own colours.

**One default bank account at a time.** The shop may hold several
accounts — a current account and a savings account, or an account for
collections — but exactly one of them is **the** account printed on
the invoice. The partial unique index over `is_default` where
`is_active` and `deleted_at IS NULL` makes that true in the database
rather than in the code that happens to be running.

**Nothing is seeded.** The shop's bank details are the owner's to
type in, and inventing one would put a stranger's account number on a
pharmacy's invoice — the mistake the old frontend screen actually
made, with a real United States routing number.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
#
# The id is **25 characters**, because `alembic_version.version_num` is a
# `varchar(32)` and a longer id fails the migration with a `DataError`
# when Alembic tries to write it — the revision is applied but the
# version stamp is not, which leaves the database claiming to be behind
# its own schema.
revision: str = "0018_bank_and_appearance"
down_revision: str | Sequence[str] | None = "0017_seed_notifications_view"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the two tables."""
    _create_bank_accounts()
    _create_appearance_settings()


def downgrade() -> None:
    """Drop the two tables."""
    op.drop_table("appearance_settings")
    op.drop_table("bank_accounts")


# --- the tables ------------------------------------------------------------


def _create_bank_accounts() -> None:
    """Create `bank_accounts` — the shop's own banking details."""
    op.create_table(
        "bank_accounts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("bank_name", sa.String(length=120), nullable=False),
        sa.Column("account_name", sa.String(length=200), nullable=False),
        # The account number is the sensitive figure. It is a **string**,
        # not a number: a bank account number may carry leading zeros,
        # and a leading zero dropped by an integer round-trip is an
        # account that no longer exists.
        sa.Column("account_number", sa.String(length=64), nullable=False),
        # The routing number is the **Bangladesh** one — an 8-digit
        # routing identifier, not the 9-digit ABA number the old
        # frontend screen showed.
        sa.Column("routing_number", sa.String(length=32), nullable=True),
        sa.Column("branch", sa.String(length=120), nullable=True),
        sa.Column("is_default", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
    )

    # One default account at a time, among the accounts that are still
    # live. A deleted account releases the default, and a deactivated one
    # does too — the shop's printed default must be an account it can
    # actually print.
    op.create_index(
        op.f("uq_bank_accounts_one_default"),
        "bank_accounts",
        ["is_default"],
        unique=True,
        postgresql_where=sa.text("is_default AND is_active AND deleted_at IS NULL"),
    )
    op.create_index(
        op.f("ix_bank_accounts_is_active_deleted_at"),
        "bank_accounts",
        ["is_active", "deleted_at"],
    )


def _create_appearance_settings() -> None:
    """Create `appearance_settings` — the shop's palette override.

    **One row.** The palette is the shop's own paint, and a shop has
    one palette. The table is seeded with **one** row so that the
    endpoint always has a row to answer with, and the row holds the
    **compiled-in** values until the shop changes them.
    """
    op.create_table(
        "appearance_settings",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        # The palette's tokens and their hex values. A JSONB map rather
        # than a column per colour: the token list is the design
        # system's, and a column per colour would mean a migration for
        # every new colour the design system grows.
        sa.Column(
            "palette",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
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
    )

    # Exactly one palette row. A shop has one palette, and a second row
    # would be a second answer to the same question.
    op.create_index(
        op.f("uq_appearance_settings_singleton"),
        "appearance_settings",
        ["id"],
        unique=True,
    )

    op.execute(
        """
        INSERT INTO appearance_settings (id, palette)
        VALUES (gen_random_uuid(), '{}'::jsonb)
        """
    )
