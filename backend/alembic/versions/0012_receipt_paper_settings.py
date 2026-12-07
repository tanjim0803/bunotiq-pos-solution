"""Phase 8: the receipt's paper and the receipt's toggles.

Spec §5.9 and F-94/F-125 ask for two things that did not exist:

- **A paper size.** The receipt has to know whether it is going onto a
  58 mm roll, an 80 mm roll, an A4 sheet or a Letter sheet. The four
  layouts are genuinely different documents — a 58 mm roll cannot carry
  a four-column table, and an A4 invoice has room for the address and
  the terms — so the width is a property of the document, not a
  preference.
- **The Invoice Settings toggles.** *Show pharmacy logo*, *Show tax
  breakdown*, *Show discount lines*, *Show pharmacist signature* and
  *Auto-print after sale* (spec §5.9, F-94). Each one changes what is
  printed on the customer's proof.

**Why these live on `business_settings` rather than in a new
`invoice_settings` table.** The api-contracts (§12) reserves
`GET /api/v1/settings/invoice` for a Phase 9 endpoint, and says in so
many words that "the invoice format is changed through the business
settings rather than through a screen of its own". The business row is
already *"the row the receipt, the till and the printer read"*, and the
settings service's own rule is that everything reads **one row**. A
second table for the paper width would put the shop's receipt
configuration in two places, and the receipt would read the one that
was not the one the operator set.

**Why the toggles default the way they do.** The logo is off by
default because `pharmacy_profile.logo_url` is usually empty, and a
receipt with a broken image in it is worse than a receipt without one.
The tax breakdown and the discount lines are **on** by default because a
customer who was charged tax is entitled to see it, and a receipt whose
lines do not add up to the total is the thing the shop gets accused of.
The signature is off by default because it needs a signature image to
mean anything.

**The paper size is constrained in the database.** A `CHECK` on the
four values means a bad value cannot be written by a migration, a
console, or a hand-edited row — the receipt cannot end up on a paper
that does not exist.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0012_receipt_paper_settings"
down_revision: str | Sequence[str] | None = "0011_audit_integrity_chain"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The four paper sizes the receipt is laid out for (spec §5.9).
PAPER_SIZES: tuple[str, ...] = ("thermal-80", "thermal-58", "a4", "letter")


def upgrade() -> None:
    """Add the paper size and the receipt toggles."""
    op.add_column(
        "business_settings",
        sa.Column(
            "paper_size",
            sa.String(length=16),
            nullable=False,
            server_default="thermal-80",
        ),
    )
    op.create_check_constraint(
        "ck_business_settings_paper_size",
        "business_settings",
        "paper_size IN ('thermal-80','thermal-58','a4','letter')",
    )

    op.add_column(
        "business_settings",
        sa.Column(
            "receipt_show_logo",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
    )
    op.add_column(
        "business_settings",
        sa.Column(
            "receipt_show_tax_breakdown",
            sa.Boolean(),
            nullable=False,
            server_default="true",
        ),
    )
    op.add_column(
        "business_settings",
        sa.Column(
            "receipt_show_discount_lines",
            sa.Boolean(),
            nullable=False,
            server_default="true",
        ),
    )
    op.add_column(
        "business_settings",
        sa.Column(
            "receipt_show_signature",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
    )
    op.add_column(
        "business_settings",
        sa.Column(
            "receipt_auto_print",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
    )


def downgrade() -> None:
    """Remove the paper size and the receipt toggles."""
    op.drop_column("business_settings", "receipt_auto_print")
    op.drop_column("business_settings", "receipt_show_signature")
    op.drop_column("business_settings", "receipt_show_discount_lines")
    op.drop_column("business_settings", "receipt_show_tax_breakdown")
    op.drop_column("business_settings", "receipt_show_logo")

    op.drop_constraint(
        "ck_business_settings_paper_size", "business_settings", type_="check"
    )
    op.drop_column("business_settings", "paper_size")
