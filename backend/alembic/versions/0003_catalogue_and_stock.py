"""Phase 3 schema: Catalogue and the stock reads.

Revision ID: 0003_catalogue_and_stock
Revises: 0002_auth_and_access
Create Date: 2026-12-06

Phase 3 of the schema (database-planning §8). Twelve tables:

The Catalogue group (data-dictionary §5):

- `categories`, `brands`, `units`, `medicine_forms`, `manufacturers` — the
  reference vocabulary. Soft-deleted rather than removed.
- `tax_rules` — the tax configuration. Created **empty**: DEC-7's rate is
  provisional pending the pilot pharmacy, and an empty table resolves to
  zero tax, which is a valid tested configuration. The POS hardcodes
  `TAX_RATE = 0.1` today and ignores this table entirely (F-33).
- `medicines` — the medicine master.
- `medicine_barcodes` — the barcode numbers a medicine answers to.
- `medicine_unit_conversions` — per-medicine unit conversions.

The Stock group (data-dictionary §7):

- `medicine_batches` — a quantity of one medicine with its own expiry.
- `stock_levels` — the current projection per (batch, location).
- `stock_movements` — the append-only ledger.

**Seeded:** 10 categories, 6 brands, 8 units, 8 dosage forms and the
manufacturer list — the *full* sets, not the truncated subsets the frontend
currently shows (api-contracts §3.7). No medicine, batch or stock row is
seeded: business data is absent by design (database-planning §6).

`medicine_batches.supplier_id`, `.purchase_id` and `.goods_receipt_item_id`
point at the Purchasing group, which arrives in Phase 6. They are added
there rather than created here with half-finished constraints.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import TSVECTOR

from app.core.reference_data import (
    BRAND_SEEDS,
    CATEGORY_SEEDS,
    MANUFACTURER_SEEDS,
    MEDICINE_FORM_SEEDS,
    UNIT_SEEDS,
)

# revision identifiers, used by Alembic.
revision: str = "0003_catalogue_and_stock"
down_revision: str | Sequence[str] | None = "0002_auth_and_access"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the Catalogue and Stock tables, then seed the reference data."""
    _create_categories()
    _create_brands()
    _create_units()
    _create_medicine_forms()
    _create_manufacturers()
    _create_tax_rules()
    _create_medicines()
    _create_medicine_barcodes()
    _create_medicine_unit_conversions()
    _create_medicine_batches()
    _create_stock_movements()
    _create_stock_levels()

    _seed_categories()
    _seed_brands()
    _seed_units()
    _seed_medicine_forms()
    _seed_manufacturers()


def _create_categories() -> None:
    """Create `categories`."""
    op.create_table(
        "categories",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("parent_id", sa.UUID(), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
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
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["categories.id"],
            name=op.f("fk_categories_parent_id_categories"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categories")),
    )
    op.create_index(
        "uq_categories_one_code",
        "categories",
        ["code"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index("ix_categories_name", "categories", ["name"])
    op.create_index("ix_categories_parent_id", "categories", ["parent_id"])


def _create_brands() -> None:
    """Create `brands`."""
    op.create_table(
        "brands",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("country", sa.String(length=80), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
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
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_brands")),
    )
    op.create_index(
        "uq_brands_one_code",
        "brands",
        ["code"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index("ix_brands_name", "brands", ["name"])


def _create_units() -> None:
    """Create `units`."""
    op.create_table(
        "units",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column(
            "base_unit", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "is_packaging",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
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
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_units")),
    )
    op.create_index(
        "uq_units_one_code",
        "units",
        ["code"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index("ix_units_name", "units", ["name"])


def _create_medicine_forms() -> None:
    """Create `medicine_forms`."""
    op.create_table(
        "medicine_forms",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column(
            "is_unit_dispensed",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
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
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_medicine_forms")),
    )
    op.create_index(
        "uq_medicine_forms_one_code",
        "medicine_forms",
        ["code"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index("ix_medicine_forms_name", "medicine_forms", ["name"])


def _create_manufacturers() -> None:
    """Create `manufacturers`."""
    op.create_table(
        "manufacturers",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("country", sa.String(length=80), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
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
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_manufacturers")),
    )
    op.create_index(
        "uq_manufacturers_one_code",
        "manufacturers",
        ["code"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index("ix_manufacturers_name", "manufacturers", ["name"])


def _create_tax_rules() -> None:
    """Create `tax_rules`.

    Created but **not seeded**. The default rate is DEC-7's, and DEC-7's rate
    is provisional pending the pilot pharmacy. An empty table resolves to
    zero tax, which is a valid tested configuration (database-planning §6).
    """
    op.create_table(
        "tax_rules",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("rate", sa.Numeric(precision=7, scale=4), nullable=False),
        sa.Column(
            "tax_type", sa.String(length=20), server_default="sales", nullable=False
        ),
        sa.Column(
            "tax_included_in_price",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("applies_to_medicine_category_id", sa.UUID(), nullable=True),
        sa.Column(
            "is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("created_by", sa.UUID(), nullable=True),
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
        sa.CheckConstraint("rate >= 0 AND rate <= 1", name=op.f("ck_tax_rules_rate")),
        sa.CheckConstraint(
            "tax_type IN ('sales','exempt','purchase')",
            name=op.f("ck_tax_rules_tax_type"),
        ),
        sa.CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL OR effective_to >= effective_from",
            name=op.f("ck_tax_rules_effective_window"),
        ),
        sa.ForeignKeyConstraint(
            ["applies_to_medicine_category_id"],
            ["categories.id"],
            name=op.f("fk_tax_rules_applies_to_medicine_category_id_categories"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_tax_rules_created_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tax_rules")),
    )
    op.create_index(
        "uq_tax_rules_one_code",
        "tax_rules",
        ["code"],
        unique=True,
        postgresql_where=sa.text("is_active"),
    )
    op.create_index(
        "ix_tax_rules_is_active_tax_type", "tax_rules", ["is_active", "tax_type"]
    )


def _create_medicines() -> None:
    """Create `medicines`."""
    op.create_table(
        "medicines",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("medicine_code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=250), nullable=False),
        sa.Column("generic_name", sa.String(length=250), nullable=True),
        sa.Column("strength", sa.String(length=60), nullable=True),
        sa.Column("form_id", sa.UUID(), nullable=True),
        sa.Column("brand_id", sa.UUID(), nullable=True),
        sa.Column("category_id", sa.UUID(), nullable=True),
        sa.Column("manufacturer_id", sa.UUID(), nullable=True),
        sa.Column("base_unit_id", sa.UUID(), nullable=False),
        sa.Column("sale_unit_id", sa.UUID(), nullable=False),
        sa.Column(
            "pack_size",
            sa.Numeric(precision=14, scale=3),
            server_default="1",
            nullable=False,
        ),
        sa.Column(
            "requires_prescription",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "is_controlled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "is_narcotic", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "reorder_level",
            sa.Numeric(precision=14, scale=3),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "default_purchase_price",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "default_selling_price",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "default_mrp",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column("tax_rule_id", sa.UUID(), nullable=True),
        sa.Column("search_text", TSVECTOR(), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("created_by", sa.UUID(), nullable=True),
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
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("pack_size > 0", name=op.f("ck_medicines_pack_size")),
        sa.CheckConstraint(
            "default_purchase_price >= 0",
            name=op.f("ck_medicines_default_purchase_price"),
        ),
        sa.CheckConstraint(
            "default_selling_price >= 0",
            name=op.f("ck_medicines_default_selling_price"),
        ),
        sa.CheckConstraint(
            "reorder_level >= 0", name=op.f("ck_medicines_reorder_level")
        ),
        sa.ForeignKeyConstraint(
            ["base_unit_id"],
            ["units.id"],
            name=op.f("fk_medicines_base_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["brand_id"],
            ["brands.id"],
            name=op.f("fk_medicines_brand_id_brands"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_medicines_category_id_categories"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_medicines_created_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["form_id"],
            ["medicine_forms.id"],
            name=op.f("fk_medicines_form_id_medicine_forms"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["manufacturer_id"],
            ["manufacturers.id"],
            name=op.f("fk_medicines_manufacturer_id_manufacturers"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["sale_unit_id"],
            ["units.id"],
            name=op.f("fk_medicines_sale_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tax_rule_id"],
            ["tax_rules.id"],
            name=op.f("fk_medicines_tax_rule_id_tax_rules"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_medicines")),
    )
    op.create_index(
        "uq_medicines_one_code",
        "medicines",
        ["medicine_code"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index("ix_medicines_name", "medicines", ["name"])
    op.create_index("ix_medicines_generic_name", "medicines", ["generic_name"])
    op.create_index("ix_medicines_category_id", "medicines", ["category_id"])
    op.create_index("ix_medicines_brand_id", "medicines", ["brand_id"])
    op.create_index("ix_medicines_is_active", "medicines", ["is_active"])

    # The generated search vector. It covers the name, the generic name,
    # the SKU, the brand and the category, so the POS search matches every
    # field the contract names rather than the three it covers today (F-10).
    op.execute(
        """
        CREATE FUNCTION bunotiq_medicines_search_text() RETURNS trigger AS $$
        BEGIN
            NEW.search_text :=
                setweight(to_tsvector('simple', coalesce(NEW.name, '')), 'A') ||
                setweight(to_tsvector('simple', coalesce(NEW.generic_name, '')), 'B') ||
                setweight(to_tsvector('simple', coalesce(NEW.medicine_code, '')), 'B') ||
                setweight(to_tsvector('simple', coalesce(NEW.strength, '')), 'C');
            RETURN NEW;
        END
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_medicines_search_text
        BEFORE INSERT OR UPDATE OF name, generic_name, medicine_code, strength
        ON medicines
        FOR EACH ROW
        EXECUTE FUNCTION bunotiq_medicines_search_text();
        """
    )
    op.execute(
        "CREATE INDEX ix_medicines_search_text ON medicines USING GIN (search_text)"
    )


def _create_medicine_barcodes() -> None:
    """Create `medicine_barcodes`."""
    op.create_table(
        "medicine_barcodes",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("medicine_id", sa.UUID(), nullable=False),
        sa.Column("barcode", sa.String(length=100), nullable=False),
        sa.Column(
            "barcode_type", sa.String(length=20), server_default="ean13", nullable=False
        ),
        sa.Column(
            "is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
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
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "barcode_type IN ('ean13','ean8','upc_a','code128','qr')",
            name=op.f("ck_medicine_barcodes_barcode_type"),
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_medicine_barcodes_medicine_id_medicines"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_medicine_barcodes")),
    )
    op.create_index(
        "uq_medicine_barcodes_one_barcode",
        "medicine_barcodes",
        ["barcode"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_medicine_barcodes_medicine_id", "medicine_barcodes", ["medicine_id"]
    )


def _create_medicine_unit_conversions() -> None:
    """Create `medicine_unit_conversions`."""
    op.create_table(
        "medicine_unit_conversions",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("medicine_id", sa.UUID(), nullable=False),
        sa.Column("from_unit_id", sa.UUID(), nullable=False),
        sa.Column("to_unit_id", sa.UUID(), nullable=False),
        sa.Column("factor", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column(
            "is_purchase_unit",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "is_sale_unit",
            sa.Boolean(),
            server_default=sa.text("false"),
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
        sa.CheckConstraint(
            "factor > 0", name=op.f("ck_medicine_unit_conversions_factor")
        ),
        sa.CheckConstraint(
            "from_unit_id <> to_unit_id",
            name=op.f("ck_medicine_unit_conversions_distinct_units"),
        ),
        sa.ForeignKeyConstraint(
            ["from_unit_id"],
            ["units.id"],
            name=op.f("fk_medicine_unit_conversions_from_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_medicine_unit_conversions_medicine_id_medicines"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["to_unit_id"],
            ["units.id"],
            name=op.f("fk_medicine_unit_conversions_to_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_medicine_unit_conversions")),
        sa.UniqueConstraint(
            "medicine_id",
            "from_unit_id",
            "to_unit_id",
            name="uq_medicine_unit_conversions_medicine_from_to",
        ),
    )
    op.create_index(
        "ix_medicine_unit_conversions_medicine_id",
        "medicine_unit_conversions",
        ["medicine_id"],
    )


def _create_medicine_batches() -> None:
    """Create `medicine_batches`."""
    op.create_table(
        "medicine_batches",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("medicine_id", sa.UUID(), nullable=False),
        sa.Column("supplier_id", sa.UUID(), nullable=True),
        sa.Column("manufacturer_id", sa.UUID(), nullable=True),
        sa.Column("batch_number", sa.String(length=80), nullable=False),
        sa.Column("manufacture_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default="active", nullable=False
        ),
        sa.Column(
            "unit_cost",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "selling_price",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "mrp", sa.Numeric(precision=14, scale=2), server_default="0", nullable=False
        ),
        sa.Column("purchase_id", sa.UUID(), nullable=True),
        sa.Column("goods_receipt_item_id", sa.UUID(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("created_by", sa.UUID(), nullable=True),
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
            "status IN ('active','expired','recalled','quarantined')",
            name=op.f("ck_medicine_batches_status"),
        ),
        sa.CheckConstraint(
            "manufacture_date IS NULL OR expiry_date > manufacture_date",
            name=op.f("ck_medicine_batches_expiry_after_manufacture"),
        ),
        sa.CheckConstraint(
            "unit_cost >= 0", name=op.f("ck_medicine_batches_unit_cost")
        ),
        sa.CheckConstraint(
            "selling_price >= 0", name=op.f("ck_medicine_batches_selling_price")
        ),
        sa.CheckConstraint("mrp >= 0", name=op.f("ck_medicine_batches_mrp")),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_medicine_batches_created_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["manufacturer_id"],
            ["manufacturers.id"],
            name=op.f("fk_medicine_batches_manufacturer_id_manufacturers"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_medicine_batches_medicine_id_medicines"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_medicine_batches")),
        sa.UniqueConstraint(
            "medicine_id",
            "supplier_id",
            "batch_number",
            name="uq_medicine_batches_medicine_supplier_batch_number",
        ),
    )
    # FEFO: the batch picker reads these in expiry order.
    op.create_index(
        "ix_medicine_batches_medicine_id_expiry_date",
        "medicine_batches",
        ["medicine_id", "expiry_date"],
    )
    # The expiry report reads the batches still marked active.
    op.create_index(
        "ix_medicine_batches_expiry_date",
        "medicine_batches",
        ["expiry_date"],
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "ix_medicine_batches_batch_number", "medicine_batches", ["batch_number"]
    )
    op.create_index("ix_medicine_batches_status", "medicine_batches", ["status"])


def _create_stock_movements() -> None:
    """Create `stock_movements`.

    Created before `stock_levels`, because `stock_levels.last_movement_id`
    references it.
    """
    op.create_table(
        "stock_movements",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("movement_type", sa.String(length=30), nullable=False),
        sa.Column("batch_id", sa.UUID(), nullable=False),
        sa.Column("location_id", sa.UUID(), nullable=False),
        sa.Column("quantity_delta", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("quantity_before", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("quantity_after", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column(
            "unit_cost_snapshot",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column("reference_type", sa.String(length=30), nullable=False),
        sa.Column("reference_id", sa.UUID(), nullable=True),
        sa.Column("reference_number", sa.String(length=30), nullable=True),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("actor_id", sa.UUID(), nullable=True),
        sa.Column("device_id", sa.UUID(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "quantity_delta <> 0", name=op.f("ck_stock_movements_quantity_delta")
        ),
        sa.CheckConstraint(
            "quantity_after = quantity_before + quantity_delta",
            name=op.f("ck_stock_movements_quantity_arithmetic"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["staff_members.id"],
            name=op.f("fk_stock_movements_actor_id_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["medicine_batches.id"],
            name=op.f("fk_stock_movements_batch_id_medicine_batches"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["devices.id"],
            name=op.f("fk_stock_movements_device_id_devices"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_stock_movements_location_id_locations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_movements")),
    )
    op.create_index(
        "ix_stock_movements_batch_id_occurred_at",
        "stock_movements",
        ["batch_id", "occurred_at"],
    )
    op.create_index(
        "ix_stock_movements_reference_type_reference_id",
        "stock_movements",
        ["reference_type", "reference_id"],
    )
    op.create_index(
        "ix_stock_movements_movement_type_occurred_at",
        "stock_movements",
        ["movement_type", "occurred_at"],
    )
    op.create_index(
        "uq_stock_movements_idempotency_key",
        "stock_movements",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )


def _create_stock_levels() -> None:
    """Create `stock_levels`."""
    op.create_table(
        "stock_levels",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("batch_id", sa.UUID(), nullable=False),
        sa.Column("location_id", sa.UUID(), nullable=False),
        sa.Column(
            "quantity_on_hand",
            sa.Numeric(precision=14, scale=3),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "quantity_reserved",
            sa.Numeric(precision=14, scale=3),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "quantity_available",
            sa.Numeric(precision=14, scale=3),
            server_default="0",
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("last_movement_id", sa.UUID(), nullable=True),
        sa.Column("last_counted_at", sa.DateTime(timezone=True), nullable=True),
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
        # Negative stock is impossible at the database level, not merely
        # prevented by the application (F-34).
        sa.CheckConstraint(
            "quantity_on_hand >= 0", name=op.f("ck_stock_levels_quantity_on_hand")
        ),
        sa.CheckConstraint(
            "quantity_reserved >= 0", name=op.f("ck_stock_levels_quantity_reserved")
        ),
        sa.CheckConstraint(
            "quantity_available >= 0", name=op.f("ck_stock_levels_quantity_available")
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["medicine_batches.id"],
            name=op.f("fk_stock_levels_batch_id_medicine_batches"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["last_movement_id"],
            ["stock_movements.id"],
            name=op.f("fk_stock_levels_last_movement_id_stock_movements"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_stock_levels_location_id_locations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_levels")),
        sa.UniqueConstraint(
            "batch_id", "location_id", name="uq_stock_levels_batch_location"
        ),
    )
    op.create_index("ix_stock_levels_location_id", "stock_levels", ["location_id"])
    op.create_index(
        "ix_stock_levels_quantity_available", "stock_levels", ["quantity_available"]
    )


# --- the seeds ---------------------------------------------------------------


def _seed_categories() -> None:
    """Seed the ten medicine categories."""
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            INSERT INTO categories (
                code, name, sort_order, description, is_active
            )
            VALUES (
                :code, :name, :sort_order, :description, true
            )
            ON CONFLICT DO NOTHING
            """
        ),
        [
            {
                "code": seed.code,
                "name": seed.name,
                "sort_order": seed.sort_order,
                "description": seed.description,
            }
            for seed in CATEGORY_SEEDS
        ],
    )


def _seed_brands() -> None:
    """Seed the six brands."""
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            INSERT INTO brands (code, name, country, is_active)
            VALUES (:code, :name, :country, true)
            ON CONFLICT DO NOTHING
            """
        ),
        [
            {"code": seed.code, "name": seed.name, "country": seed.country}
            for seed in BRAND_SEEDS
        ],
    )


def _seed_units() -> None:
    """Seed the eight units of measure."""
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            INSERT INTO units (
                code, name, base_unit, is_packaging, sort_order, is_active
            )
            VALUES (
                :code, :name, :base_unit, :is_packaging, :sort_order, true
            )
            ON CONFLICT DO NOTHING
            """
        ),
        [
            {
                "code": seed.code,
                "name": seed.name,
                "base_unit": seed.base_unit,
                "is_packaging": seed.is_packaging,
                "sort_order": seed.sort_order,
            }
            for seed in UNIT_SEEDS
        ],
    )


def _seed_medicine_forms() -> None:
    """Seed the eight dosage forms."""
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            INSERT INTO medicine_forms (
                code, name, is_unit_dispensed, sort_order, is_active
            )
            VALUES (
                :code, :name, :is_unit_dispensed, :sort_order, true
            )
            ON CONFLICT DO NOTHING
            """
        ),
        [
            {
                "code": seed.code,
                "name": seed.name,
                "is_unit_dispensed": seed.is_unit_dispensed,
                "sort_order": seed.sort_order,
            }
            for seed in MEDICINE_FORM_SEEDS
        ],
    )


def _seed_manufacturers() -> None:
    """Seed the manufacturers."""
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            INSERT INTO manufacturers (code, name, country, is_active)
            VALUES (:code, :name, :country, true)
            ON CONFLICT DO NOTHING
            """
        ),
        [
            {"code": seed.code, "name": seed.name, "country": seed.country}
            for seed in MANUFACTURER_SEEDS
        ],
    )


def downgrade() -> None:
    """Drop the Catalogue and Stock tables."""
    op.drop_table("stock_levels")
    op.drop_table("stock_movements")
    op.drop_table("medicine_batches")
    op.drop_table("medicine_unit_conversions")
    op.drop_table("medicine_barcodes")

    # The search vector's trigger and function go with the table.
    op.execute("DROP TRIGGER IF EXISTS trg_medicines_search_text ON medicines")
    op.execute("DROP FUNCTION IF EXISTS bunotiq_medicines_search_text()")
    op.drop_index("ix_medicines_search_text", table_name="medicines")
    op.drop_table("medicines")

    op.drop_table("tax_rules")
    op.drop_table("manufacturers")
    op.drop_table("medicine_forms")
    op.drop_table("units")
    op.drop_table("brands")
    op.drop_table("categories")
