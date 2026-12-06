"""Initial schema: the Config tables.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-06

Phase 1 of the schema (database-planning §8). Four tables, all of them
single-row or reference tables that the rest of the schema points at:

- `pharmacy_profile` — the identity printed on receipts and invoices.
- `business_settings` — business identity, currency, timezone, invoice format.
- `locations` — stock locations. One is seeded as the default.
- `number_sequences` — the server-side business-number allocator.

`audit_logs` is deliberately **not** in this migration. It carries foreign
keys to `staff_members` and `devices`, which are Phase 2 tables. It is
created in Phase 2, once those tables exist, rather than here with a
half-finished constraint.

Seeds are versioned and idempotent (database-planning §6). Nothing fake is
seeded as if it were production data: no fake medicines, suppliers, customers,
prescriptions or sales.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the Config tables and seed the reference rows."""
    # ------------------------------------------------------------------
    # business_settings
    # ------------------------------------------------------------------
    op.create_table(
        "business_settings",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("business_name", sa.String(length=200), nullable=False),
        sa.Column("business_type", sa.String(length=60), nullable=True),
        sa.Column(
            "currency_code", sa.CHAR(length=3), server_default="BDT", nullable=False
        ),
        sa.Column(
            "currency_symbol", sa.String(length=10), server_default="৳", nullable=False
        ),
        sa.Column(
            "timezone",
            sa.String(length=64),
            server_default="Asia/Dhaka",
            nullable=False,
        ),
        sa.Column("locale", sa.String(length=10), server_default="en", nullable=False),
        sa.Column(
            "invoice_prefix", sa.String(length=10), server_default="PH", nullable=False
        ),
        sa.Column(
            "invoice_number_format",
            sa.String(length=40),
            server_default="{PREFIX}{YYMM}-{NNNN}",
            nullable=False,
        ),
        sa.Column(
            "fiscal_year_start_month",
            sa.SmallInteger(),
            server_default="1",
            nullable=False,
        ),
        sa.Column(
            "rounding_rule",
            sa.String(length=20),
            server_default="nearest_0.01",
            nullable=False,
        ),
        sa.Column(
            "rounding_amount",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "default_credit_limit",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "allow_negative_stock", sa.Boolean(), server_default="false", nullable=False
        ),
        sa.Column("receipt_footer", sa.Text(), nullable=True),
        sa.Column("receipt_terms", sa.Text(), nullable=True),
        sa.Column(
            "low_stock_alert_enabled",
            sa.Boolean(),
            server_default="true",
            nullable=False,
        ),
        sa.Column(
            "expiry_alert_days", sa.Integer(), server_default="90", nullable=False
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
        sa.CheckConstraint(
            "rounding_rule IN ('nearest_0.01','nearest_0.05','nearest_0.10','none')",
            name=op.f("ck_business_settings_rounding_rule"),
        ),
        sa.CheckConstraint(
            "default_credit_limit >= 0",
            name=op.f("ck_business_settings_default_credit_limit"),
        ),
        sa.CheckConstraint(
            "fiscal_year_start_month BETWEEN 1 AND 12",
            name=op.f("ck_business_settings_fiscal_year_start_month"),
        ),
        sa.CheckConstraint(
            "expiry_alert_days >= 0",
            name=op.f("ck_business_settings_expiry_alert_days"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_business_settings")),
        sa.UniqueConstraint(
            "business_name", name=op.f("uq_business_settings_business_name")
        ),
    )

    # ------------------------------------------------------------------
    # locations
    # ------------------------------------------------------------------
    op.create_table(
        "locations",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("type", sa.String(length=20), server_default="store", nullable=False),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("is_default", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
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
            "type IN ('store','warehouse')",
            name=op.f("ck_locations_type"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_locations")),
        sa.UniqueConstraint("code", name=op.f("uq_locations_code")),
    )
    # At most one default location, so that the POS always has exactly one
    # place to sell from.
    op.create_index(
        "uq_locations_one_default",
        "locations",
        ["is_default"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )

    # ------------------------------------------------------------------
    # number_sequences
    # ------------------------------------------------------------------
    op.create_table(
        "number_sequences",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("sequence_key", sa.String(length=60), nullable=False),
        sa.Column("prefix", sa.String(length=20), nullable=False),
        sa.Column("period_format", sa.String(length=20), nullable=False),
        sa.Column("current_value", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column(
            "period_key", sa.String(length=10), server_default="", nullable=False
        ),
        sa.Column("next_value", sa.BigInteger(), server_default="1", nullable=False),
        sa.Column(
            "padding_width", sa.SmallInteger(), server_default="4", nullable=False
        ),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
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
            "period_format IN ('none','year','yearmonth')",
            name=op.f("ck_number_sequences_period_format"),
        ),
        sa.CheckConstraint(
            "next_value > 0",
            name=op.f("ck_number_sequences_next_value"),
        ),
        sa.CheckConstraint(
            "padding_width BETWEEN 1 AND 12",
            name=op.f("ck_number_sequences_padding_width"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_number_sequences")),
        sa.UniqueConstraint(
            "sequence_key", name=op.f("uq_number_sequences_sequence_key")
        ),
    )

    # ------------------------------------------------------------------
    # pharmacy_profile
    # ------------------------------------------------------------------
    op.create_table(
        "pharmacy_profile",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("pharmacy_name", sa.String(length=200), nullable=False),
        sa.Column("trade_name", sa.String(length=200), nullable=True),
        sa.Column("address_line1", sa.String(length=200), nullable=True),
        sa.Column("address_line2", sa.String(length=200), nullable=True),
        sa.Column("area", sa.String(length=120), nullable=True),
        sa.Column("city", sa.String(length=120), nullable=True),
        sa.Column("postal_code", sa.String(length=20), nullable=True),
        sa.Column(
            "country_code", sa.CHAR(length=2), server_default="BD", nullable=False
        ),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("license_number", sa.String(length=100), nullable=True),
        sa.Column("logo_url", sa.String(length=500), nullable=True),
        sa.Column("owner_name", sa.String(length=200), nullable=True),
        sa.Column("owner_signature_url", sa.String(length=500), nullable=True),
        sa.Column("nid_number", sa.String(length=50), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pharmacy_profile")),
        # Only one profile row is permitted.
        sa.UniqueConstraint(
            "pharmacy_name", name=op.f("uq_pharmacy_profile_pharmacy_name")
        ),
    )

    _seed_reference_data()


def _seed_reference_data() -> None:
    """Seed the rows the schema needs to be usable (database-planning §6).

    These are configuration, not business data: the pharmacy's own identity,
    its settings, its default location and the number sequences it mints
    documents from. No medicine, supplier, customer, prescription or sale is
    seeded — that would be fake data masquerading as production data.
    """
    connection = op.get_bind()

    connection.execute(
        sa.text(
            """
            INSERT INTO pharmacy_profile (pharmacy_name, country_code)
            VALUES (:pharmacy_name, :country_code)
            """
        ),
        {"pharmacy_name": "BunotiQ Pharmacy", "country_code": "BD"},
    )

    connection.execute(
        sa.text(
            """
            INSERT INTO business_settings (
                business_name, business_type, currency_code, currency_symbol,
                timezone, locale, invoice_prefix, invoice_number_format,
                fiscal_year_start_month, rounding_rule, rounding_amount,
                default_credit_limit, allow_negative_stock, receipt_footer,
                receipt_terms, low_stock_alert_enabled, expiry_alert_days
            )
            VALUES (
                :business_name, 'pharmacy', 'BDT', :currency_symbol,
                'Asia/Dhaka', 'en', 'PH', '{PREFIX}{YYMM}-{NNNN}',
                1, 'nearest_0.01', 0, 0, false, NULL,
                NULL, true, 90
            )
            """
        ),
        {
            "business_name": "BunotiQ Pharmacy",
            "currency_symbol": "৳",
        },
    )

    connection.execute(
        sa.text(
            """
            INSERT INTO locations (code, name, type, is_default, is_active)
            VALUES ('MAIN', 'Main Store', 'store', true, true)
            """
        )
    )

    # One row per document type. The formats are the ones in
    # data-dictionary §14.3. `sale` uses `{YYMM}` because the invoice number
    # carries the month: PH2601-0001.
    sequences = [
        ("sale", "PH", "yearmonth"),
        ("purchase", "PUR-", "year"),
        ("purchase_order", "PO-", "year"),
        ("goods_receipt", "GRN-", "year"),
        ("payment", "PAY-", "year"),
        ("expense", "EXP-", "year"),
        ("income", "INC-", "year"),
        ("sales_return", "RET-", "year"),
        ("purchase_return", "PR-", "year"),
        ("quotation", "QUO-", "year"),
        ("stock_adjustment", "ADJ-", "year"),
        ("stock_transfer", "TRF-", "year"),
        ("prescription", "RX-", "year"),
        ("customer", "CUS-", "none"),
        ("supplier", "SUP-", "none"),
        ("medicine", "MED-", "none"),
        ("financial_transaction", "TXN-", "year"),
        ("customer_transaction", "CTX-", "year"),
    ]

    connection.execute(
        sa.text(
            """
            INSERT INTO number_sequences (
                sequence_key, prefix, period_format, current_value,
                period_key, next_value, padding_width, is_active
            )
            VALUES (
                :sequence_key, :prefix, :period_format, 0, '', 1, 4, true
            )
            """
        ),
        [
            {"sequence_key": key, "prefix": prefix, "period_format": period}
            for key, prefix, period in sequences
        ],
    )


def downgrade() -> None:
    """Drop the Config tables."""
    op.drop_table("pharmacy_profile")
    op.drop_table("number_sequences")
    op.drop_index(
        "uq_locations_one_default",
        table_name="locations",
        postgresql_where=sa.text("is_default"),
    )
    op.drop_table("locations")
    op.drop_table("business_settings")
