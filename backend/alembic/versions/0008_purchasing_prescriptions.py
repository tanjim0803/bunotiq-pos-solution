"""Phase 6: Purchasing and Prescriptions.

The fourteen tables that turn the shop's mock screens into records:

- **Purchasing** — `suppliers`, `purchase_orders`, `purchase_order_items`,
  `purchases`, `purchase_items`, `goods_receipts`, `goods_receipt_items`,
  `purchase_returns`, `purchase_return_items`.
- **Prescriptions** — `prescriptions`, `prescription_items`, `dispensings`,
  `dispensing_items`, `prescription_attachments`.

Four things are worth stating about this migration:

- **The Phase 3 → Phase 6 boundary closes here.** `medicine_batches` has
  carried `supplier_id`, `purchase_id` and `goods_receipt_item_id` as
  plain UUID columns since Phase 3, because the Purchasing tables did not
  exist yet. They become real foreign keys now.

- **The mutual FK between `medicine_batches` and `goods_receipt_items`**
  needs `use_alter` on the `medicine_batches` side, so the constraint is
  added *after* every table exists rather than during table creation. Both
  sides are nullable with `ON DELETE SET NULL`, so PostgreSQL accepts the
  cycle; only the *creation order* needs the help.

- **`customer_transactions` becomes append-only.** It is the customer
  ledger — a stored balance that drifts away from the ledger that produced
  it is worse than no balance at all. The `bunotiq_append_only()` trigger
  from Phase 2 is attached to it, and to the two dispensing tables.

- **No permissions and no number sequences are seeded.** All sixteen
  Phase 6 permissions and all eight Phase 6 sequences were created in
  earlier phases. The only seed here is three more customer groups, which
  brings the count to the six the data dictionary states.

No suppliers, no customers and no prescriptions are seeded: DEC-13 forbids
fake business data. The pharmacy's own records start empty.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0008_purchasing_prescriptions"
down_revision: str | Sequence[str] | None = "0007_sync_operations_and_scopes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the fourteen tables, close the Phase 3 boundary, add the triggers."""
    _create_suppliers()
    _create_purchase_orders()
    _create_purchase_order_items()
    _create_purchases()
    _create_purchase_items()
    _create_goods_receipts()
    _create_goods_receipt_items()
    _create_purchase_returns()
    _create_purchase_return_items()
    _create_prescriptions()
    _create_prescription_items()
    _create_dispensings()
    _create_dispensing_items()
    _create_prescription_attachments()

    # The Phase 3 → Phase 6 boundary. These three columns have been plain
    # UUIDs since Phase 3 because the Purchasing tables did not exist.
    op.create_foreign_key(
        "fk_medicine_batches_supplier_id_suppliers",
        "medicine_batches",
        "suppliers",
        ["supplier_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_medicine_batches_purchase_id_purchases",
        "medicine_batches",
        "purchases",
        ["purchase_id"],
        ["id"],
        ondelete="SET NULL",
    )
    # `use_alter` — this constraint is added after every table exists, so
    # the cycle between `medicine_batches` and `goods_receipt_items` is
    # never a creation-order problem.
    op.create_foreign_key(
        "fk_medicine_batches_goods_receipt_item_id_goods_receipt_items",
        "medicine_batches",
        "goods_receipt_items",
        ["goods_receipt_item_id"],
        ["id"],
        ondelete="SET NULL",
        use_alter=True,
    )
    op.create_foreign_key(
        "fk_sales_prescription_id_prescriptions",
        "sales",
        "prescriptions",
        ["prescription_id"],
        ["id"],
        ondelete="SET NULL",
    )

    _attach_append_only_triggers()
    _seed_customer_groups()


def _create_suppliers() -> None:
    op.create_table(
        "suppliers",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("supplier_code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("legal_name", sa.String(length=200), nullable=True),
        sa.Column("contact_person", sa.String(length=200), nullable=True),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("license_number", sa.String(length=100), nullable=True),
        sa.Column(
            "payment_terms_days", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column(
            "credit_limit",
            sa.Numeric(14, 2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_suppliers_created_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "payment_terms_days >= 0",
            name=op.f("ck_suppliers_payment_terms_days"),
        ),
        sa.CheckConstraint("credit_limit >= 0", name=op.f("ck_suppliers_credit_limit")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_suppliers")),
    )
    op.create_index(
        "uq_suppliers_one_code",
        "suppliers",
        ["supplier_code"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index("ix_suppliers_name", "suppliers", ["name"], unique=False)
    op.create_index("ix_suppliers_is_active", "suppliers", ["is_active"], unique=False)


def _create_purchase_orders() -> None:
    op.create_table(
        "purchase_orders",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("po_number", sa.String(length=30), nullable=False),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status", sa.String(length=30), nullable=False, server_default="draft"
        ),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.Column("expected_delivery_date", sa.Date(), nullable=True),
        sa.Column("currency_code", sa.CHAR(3), nullable=False, server_default="BDT"),
        sa.Column("subtotal", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("tax_total", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column(
            "total_amount", sa.Numeric(14, 2), nullable=False, server_default="0"
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_purchase_orders_supplier_id_suppliers"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_purchase_orders_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["staff_members.id"],
            name=op.f("fk_purchase_orders_approved_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_purchase_orders_created_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('draft','pending_approval','approved','in_transit',"
            "'received','cancelled')",
            name=op.f("ck_purchase_orders_status"),
        ),
        sa.CheckConstraint(
            "total_amount >= 0", name=op.f("ck_purchase_orders_total_amount")
        ),
        sa.CheckConstraint("subtotal >= 0", name=op.f("ck_purchase_orders_subtotal")),
        sa.CheckConstraint("tax_total >= 0", name=op.f("ck_purchase_orders_tax_total")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_purchase_orders")),
    )
    op.create_index(
        "uq_purchase_orders_po_number",
        "purchase_orders",
        ["po_number"],
        unique=True,
    )
    op.create_index(
        "ix_purchase_orders_supplier_id", "purchase_orders", ["supplier_id"]
    )
    op.create_index("ix_purchase_orders_status", "purchase_orders", ["status"])
    op.create_index("ix_purchase_orders_created_at", "purchase_orders", ["created_at"])


def _create_purchase_order_items() -> None:
    op.create_table(
        "purchase_order_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("purchase_order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("medicine_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column(
            "discount_percent", sa.Numeric(7, 4), nullable=False, server_default="0"
        ),
        sa.Column("tax_rate", sa.Numeric(7, 4), nullable=False, server_default="0"),
        sa.Column("tax_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("line_total", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column(
            "received_quantity", sa.Numeric(14, 3), nullable=False, server_default="0"
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name=op.f("fk_purchase_order_items_purchase_order_id_purchase_orders"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_purchase_order_items_medicine_id_medicines"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["unit_id"],
            ["units.id"],
            name=op.f("fk_purchase_order_items_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "quantity > 0", name=op.f("ck_purchase_order_items_quantity")
        ),
        sa.CheckConstraint(
            "unit_cost >= 0", name=op.f("ck_purchase_order_items_unit_cost")
        ),
        sa.CheckConstraint(
            "received_quantity >= 0 AND received_quantity <= quantity",
            name=op.f("ck_purchase_order_items_received_quantity"),
        ),
        sa.CheckConstraint(
            "tax_amount >= 0", name=op.f("ck_purchase_order_items_tax_amount")
        ),
        sa.CheckConstraint(
            "line_total >= 0", name=op.f("ck_purchase_order_items_line_total")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_purchase_order_items")),
    )
    op.create_index(
        "ix_purchase_order_items_purchase_order_id",
        "purchase_order_items",
        ["purchase_order_id"],
    )
    op.create_index(
        "ix_purchase_order_items_medicine_id", "purchase_order_items", ["medicine_id"]
    )


def _create_purchases() -> None:
    op.create_table(
        "purchases",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("purchase_number", sa.String(length=30), nullable=False),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("purchase_order_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="draft"
        ),
        sa.Column(
            "payment_status",
            sa.String(length=20),
            nullable=False,
            server_default="unpaid",
        ),
        sa.Column(
            "goods_receipt_status",
            sa.String(length=20),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("invoice_number", sa.String(length=60), nullable=True),
        sa.Column("invoice_date", sa.Date(), nullable=True),
        sa.Column("purchase_date", sa.Date(), nullable=False),
        sa.Column("currency_code", sa.CHAR(3), nullable=False, server_default="BDT"),
        sa.Column("subtotal", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column(
            "discount_total", sa.Numeric(14, 2), nullable=False, server_default="0"
        ),
        sa.Column("tax_total", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column(
            "rounding_amount", sa.Numeric(14, 2), nullable=False, server_default="0"
        ),
        sa.Column(
            "total_amount", sa.Numeric(14, 2), nullable=False, server_default="0"
        ),
        sa.Column("paid_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("balance_due", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_purchases_supplier_id_suppliers"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name=op.f("fk_purchases_purchase_order_id_purchase_orders"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_purchases_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_purchases_created_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('draft','posted','partially_paid','paid','cancelled')",
            name=op.f("ck_purchases_status"),
        ),
        sa.CheckConstraint(
            "payment_status IN ('unpaid','partial','paid','refunded')",
            name=op.f("ck_purchases_payment_status"),
        ),
        sa.CheckConstraint(
            "goods_receipt_status IN ('pending','partial','received')",
            name=op.f("ck_purchases_goods_receipt_status"),
        ),
        sa.CheckConstraint("total_amount >= 0", name=op.f("ck_purchases_total_amount")),
        sa.CheckConstraint("balance_due >= 0", name=op.f("ck_purchases_balance_due")),
        sa.CheckConstraint("paid_amount >= 0", name=op.f("ck_purchases_paid_amount")),
        sa.CheckConstraint("subtotal >= 0", name=op.f("ck_purchases_subtotal")),
        sa.CheckConstraint("tax_total >= 0", name=op.f("ck_purchases_tax_total")),
        sa.CheckConstraint(
            "discount_total >= 0", name=op.f("ck_purchases_discount_total")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_purchases")),
    )
    op.create_index(
        "uq_purchases_purchase_number", "purchases", ["purchase_number"], unique=True
    )
    op.create_index(
        "uq_purchases_idempotency_key",
        "purchases",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.create_index("ix_purchases_supplier_id", "purchases", ["supplier_id"])
    op.create_index("ix_purchases_status", "purchases", ["status"])
    op.create_index("ix_purchases_payment_status", "purchases", ["payment_status"])
    op.create_index("ix_purchases_created_at", "purchases", ["created_at"])


def _create_purchase_items() -> None:
    op.create_table(
        "purchase_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("purchase_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("medicine_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_number", sa.String(length=80), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column(
            "received_quantity", sa.Numeric(14, 3), nullable=False, server_default="0"
        ),
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column(
            "selling_price", sa.Numeric(14, 2), nullable=False, server_default="0"
        ),
        sa.Column("mrp", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column(
            "discount_percent", sa.Numeric(7, 4), nullable=False, server_default="0"
        ),
        sa.Column(
            "discount_amount", sa.Numeric(14, 2), nullable=False, server_default="0"
        ),
        sa.Column("tax_rate", sa.Numeric(7, 4), nullable=False, server_default="0"),
        sa.Column("tax_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("line_total", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("medicine_name_snapshot", sa.String(length=250), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["purchase_id"],
            ["purchases.id"],
            name=op.f("fk_purchase_items_purchase_id_purchases"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_purchase_items_medicine_id_medicines"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["unit_id"],
            ["units.id"],
            name=op.f("fk_purchase_items_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_purchase_items_quantity")),
        sa.CheckConstraint("unit_cost >= 0", name=op.f("ck_purchase_items_unit_cost")),
        sa.CheckConstraint(
            "selling_price >= 0", name=op.f("ck_purchase_items_selling_price")
        ),
        sa.CheckConstraint("mrp >= 0", name=op.f("ck_purchase_items_mrp")),
        sa.CheckConstraint(
            "tax_amount >= 0", name=op.f("ck_purchase_items_tax_amount")
        ),
        sa.CheckConstraint(
            "discount_amount >= 0", name=op.f("ck_purchase_items_discount_amount")
        ),
        sa.CheckConstraint(
            "line_total >= 0", name=op.f("ck_purchase_items_line_total")
        ),
        sa.CheckConstraint(
            "received_quantity >= 0 AND received_quantity <= quantity",
            name=op.f("ck_purchase_items_received_quantity"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_purchase_items")),
    )
    op.create_index("ix_purchase_items_purchase_id", "purchase_items", ["purchase_id"])
    op.create_index("ix_purchase_items_medicine_id", "purchase_items", ["medicine_id"])


def _create_goods_receipts() -> None:
    op.create_table(
        "goods_receipts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("grn_number", sa.String(length=30), nullable=False),
        sa.Column("purchase_order_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("purchase_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="draft"
        ),
        sa.Column("receipt_date", sa.Date(), nullable=False),
        sa.Column("supplier_delivery_note_number", sa.String(length=60), nullable=True),
        sa.Column(
            "total_quantity", sa.Numeric(14, 3), nullable=False, server_default="0"
        ),
        sa.Column("total_value", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("posted_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name=op.f("fk_goods_receipts_purchase_order_id_purchase_orders"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_id"],
            ["purchases.id"],
            name=op.f("fk_goods_receipts_purchase_id_purchases"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_goods_receipts_supplier_id_suppliers"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_goods_receipts_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["posted_by"],
            ["staff_members.id"],
            name=op.f("fk_goods_receipts_posted_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_goods_receipts_created_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('draft','posted','cancelled')",
            name=op.f("ck_goods_receipts_status"),
        ),
        sa.CheckConstraint(
            "total_quantity >= 0", name=op.f("ck_goods_receipts_total_quantity")
        ),
        sa.CheckConstraint(
            "total_value >= 0", name=op.f("ck_goods_receipts_total_value")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_goods_receipts")),
    )
    op.create_index(
        "uq_goods_receipts_grn_number", "goods_receipts", ["grn_number"], unique=True
    )
    op.create_index(
        "ix_goods_receipts_purchase_order_id", "goods_receipts", ["purchase_order_id"]
    )
    op.create_index("ix_goods_receipts_purchase_id", "goods_receipts", ["purchase_id"])
    op.create_index("ix_goods_receipts_status", "goods_receipts", ["status"])
    op.create_index("ix_goods_receipts_supplier_id", "goods_receipts", ["supplier_id"])


def _create_goods_receipt_items() -> None:
    op.create_table(
        "goods_receipt_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("goods_receipt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("medicine_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("purchase_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("batch_number", sa.String(length=80), nullable=False),
        sa.Column("manufacture_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column(
            "selling_price", sa.Numeric(14, 2), nullable=False, server_default="0"
        ),
        sa.Column("mrp", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column(
            "manufactured_batch_id", postgresql.UUID(as_uuid=True), nullable=True
        ),
        sa.Column(
            "rejection_quantity", sa.Numeric(14, 3), nullable=False, server_default="0"
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name=op.f("fk_goods_receipt_items_goods_receipt_id_goods_receipts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_goods_receipt_items_medicine_id_medicines"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_item_id"],
            ["purchase_items.id"],
            name=op.f("fk_goods_receipt_items_purchase_item_id_purchase_items"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["unit_id"],
            ["units.id"],
            name=op.f("fk_goods_receipt_items_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["manufactured_batch_id"],
            ["medicine_batches.id"],
            name=op.f("fk_goods_receipt_items_manufactured_batch_id_medicine_batches"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "quantity > 0", name=op.f("ck_goods_receipt_items_quantity")
        ),
        sa.CheckConstraint(
            "unit_cost >= 0", name=op.f("ck_goods_receipt_items_unit_cost")
        ),
        sa.CheckConstraint(
            "selling_price >= 0", name=op.f("ck_goods_receipt_items_selling_price")
        ),
        sa.CheckConstraint("mrp >= 0", name=op.f("ck_goods_receipt_items_mrp")),
        sa.CheckConstraint(
            "rejection_quantity >= 0",
            name=op.f("ck_goods_receipt_items_rejection_quantity"),
        ),
        sa.CheckConstraint(
            "manufacture_date IS NULL OR expiry_date > manufacture_date",
            name=op.f("ck_goods_receipt_items_expiry_after_manufacture"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_goods_receipt_items")),
    )
    op.create_index(
        "ix_goods_receipt_items_goods_receipt_id",
        "goods_receipt_items",
        ["goods_receipt_id"],
    )
    op.create_index(
        "ix_goods_receipt_items_medicine_id", "goods_receipt_items", ["medicine_id"]
    )
    op.create_index(
        "ix_goods_receipt_items_manufactured_batch_id",
        "goods_receipt_items",
        ["manufactured_batch_id"],
    )


def _create_purchase_returns() -> None:
    op.create_table(
        "purchase_returns",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("return_number", sa.String(length=30), nullable=False),
        sa.Column("purchase_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="pending"
        ),
        sa.Column("return_date", sa.Date(), nullable=False),
        sa.Column("reason_code", sa.String(length=40), nullable=False),
        sa.Column("reason_note", sa.Text(), nullable=True),
        sa.Column(
            "total_amount", sa.Numeric(14, 2), nullable=False, server_default="0"
        ),
        sa.Column("credit_note_number", sa.String(length=60), nullable=True),
        sa.Column("credit_issued_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["purchase_id"],
            ["purchases.id"],
            name=op.f("fk_purchase_returns_purchase_id_purchases"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_purchase_returns_supplier_id_suppliers"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["staff_members.id"],
            name=op.f("fk_purchase_returns_approved_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_purchase_returns_created_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('pending','approved','rejected','completed')",
            name=op.f("ck_purchase_returns_status"),
        ),
        sa.CheckConstraint(
            "reason_code IN ('expired','damaged','wrong_item','quality_issue',"
            "'over_stock')",
            name=op.f("ck_purchase_returns_reason_code"),
        ),
        sa.CheckConstraint(
            "total_amount >= 0", name=op.f("ck_purchase_returns_total_amount")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_purchase_returns")),
    )
    op.create_index(
        "uq_purchase_returns_return_number",
        "purchase_returns",
        ["return_number"],
        unique=True,
    )
    op.create_index(
        "uq_purchase_returns_idempotency_key",
        "purchase_returns",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.create_index(
        "ix_purchase_returns_purchase_id", "purchase_returns", ["purchase_id"]
    )
    op.create_index("ix_purchase_returns_status", "purchase_returns", ["status"])


def _create_purchase_return_items() -> None:
    op.create_table(
        "purchase_return_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("purchase_return_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("purchase_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("medicine_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("line_total", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column(
            "restock_quantity", sa.Numeric(14, 3), nullable=False, server_default="0"
        ),
        sa.Column(
            "disposition",
            sa.String(length=20),
            nullable=False,
            server_default="supplier",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["purchase_return_id"],
            ["purchase_returns.id"],
            name=op.f("fk_purchase_return_items_purchase_return_id_purchase_returns"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_item_id"],
            ["purchase_items.id"],
            name=op.f("fk_purchase_return_items_purchase_item_id_purchase_items"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_purchase_return_items_medicine_id_medicines"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["medicine_batches.id"],
            name=op.f("fk_purchase_return_items_batch_id_medicine_batches"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["unit_id"],
            ["units.id"],
            name=op.f("fk_purchase_return_items_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "quantity > 0", name=op.f("ck_purchase_return_items_quantity")
        ),
        sa.CheckConstraint(
            "unit_cost >= 0", name=op.f("ck_purchase_return_items_unit_cost")
        ),
        sa.CheckConstraint(
            "line_total >= 0", name=op.f("ck_purchase_return_items_line_total")
        ),
        sa.CheckConstraint(
            "restock_quantity >= 0 AND restock_quantity <= quantity",
            name=op.f("ck_purchase_return_items_restock_quantity"),
        ),
        sa.CheckConstraint(
            "disposition IN ('supplier','restock','quarantine','dispose')",
            name=op.f("ck_purchase_return_items_disposition"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_purchase_return_items")),
    )
    op.create_index(
        "ix_purchase_return_items_purchase_return_id",
        "purchase_return_items",
        ["purchase_return_id"],
    )
    op.create_index(
        "ix_purchase_return_items_batch_id", "purchase_return_items", ["batch_id"]
    )


def _create_prescriptions() -> None:
    op.create_table(
        "prescriptions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("prescription_number", sa.String(length=30), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("patient_name", sa.String(length=200), nullable=False),
        sa.Column("patient_age", sa.Integer(), nullable=True),
        sa.Column("patient_gender", sa.String(length=20), nullable=True),
        sa.Column("patient_contact", sa.String(length=30), nullable=True),
        sa.Column("doctor_name", sa.String(length=200), nullable=True),
        sa.Column("doctor_registration_no", sa.String(length=100), nullable=True),
        sa.Column("hospital_or_clinic", sa.String(length=200), nullable=True),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("validity_days", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("valid_until", sa.Date(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="received"
        ),
        sa.Column(
            "priority", sa.String(length=20), nullable=False, server_default="normal"
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("clinical_notes", sa.Text(), nullable=True),
        sa.Column("diagnosed_condition", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.id"],
            name=op.f("fk_prescriptions_customer_id_customers"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_prescriptions_created_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('received','partially_dispensed','dispensed','cancelled',"
            "'expired')",
            name=op.f("ck_prescriptions_status"),
        ),
        sa.CheckConstraint(
            "priority IN ('normal','urgent')", name=op.f("ck_prescriptions_priority")
        ),
        sa.CheckConstraint(
            "validity_days > 0", name=op.f("ck_prescriptions_validity_days")
        ),
        sa.CheckConstraint(
            "valid_until >= issue_date", name=op.f("ck_prescriptions_valid_until")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prescriptions")),
    )
    op.create_index(
        "uq_prescriptions_prescription_number",
        "prescriptions",
        ["prescription_number"],
        unique=True,
    )
    op.create_index("ix_prescriptions_patient_name", "prescriptions", ["patient_name"])
    op.create_index("ix_prescriptions_customer_id", "prescriptions", ["customer_id"])
    op.create_index(
        "ix_prescriptions_status_issue_date", "prescriptions", ["status", "issue_date"]
    )
    op.create_index(
        "ix_prescriptions_valid_until",
        "prescriptions",
        ["valid_until"],
        postgresql_where=sa.text("status IN ('received','partially_dispensed')"),
    )
    op.create_index(
        "uq_prescriptions_idempotency_key",
        "prescriptions",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )


def _create_prescription_items() -> None:
    op.create_table(
        "prescription_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("prescription_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("medicine_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dosage", sa.String(length=120), nullable=True),
        sa.Column("frequency", sa.String(length=120), nullable=True),
        sa.Column("duration", sa.String(length=120), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column(
            "dispensed_quantity", sa.Numeric(14, 3), nullable=False, server_default="0"
        ),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="pending"
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["prescription_id"],
            ["prescriptions.id"],
            name=op.f("fk_prescription_items_prescription_id_prescriptions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_prescription_items_medicine_id_medicines"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["unit_id"],
            ["units.id"],
            name=op.f("fk_prescription_items_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_prescription_items_quantity")),
        sa.CheckConstraint(
            "dispensed_quantity >= 0 AND dispensed_quantity <= quantity",
            name=op.f("ck_prescription_items_dispensed_quantity"),
        ),
        sa.CheckConstraint(
            "status IN ('pending','partially_dispensed','dispensed','cancelled')",
            name=op.f("ck_prescription_items_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prescription_items")),
    )
    op.create_index(
        "ix_prescription_items_prescription_id",
        "prescription_items",
        ["prescription_id"],
    )
    op.create_index(
        "ix_prescription_items_medicine_id", "prescription_items", ["medicine_id"]
    )
    op.create_index("ix_prescription_items_status", "prescription_items", ["status"])


def _create_dispensings() -> None:
    op.create_table(
        "dispensings",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("prescription_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sale_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dispensed_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dispensed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="completed"
        ),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["prescription_id"],
            ["prescriptions.id"],
            name=op.f("fk_dispensings_prescription_id_prescriptions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sale_id"],
            ["sales.id"],
            name=op.f("fk_dispensings_sale_id_sales"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["dispensed_by"],
            ["staff_members.id"],
            name=op.f("fk_dispensings_dispensed_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('completed','reversed')", name=op.f("ck_dispensings_status")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dispensings")),
    )
    op.create_index(
        "ix_dispensings_prescription_id", "dispensings", ["prescription_id"]
    )
    op.create_index("ix_dispensings_sale_id", "dispensings", ["sale_id"])
    op.create_index("ix_dispensings_dispensed_at", "dispensings", ["dispensed_at"])


def _create_dispensing_items() -> None:
    op.create_table(
        "dispensing_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("dispensing_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "prescription_item_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("medicine_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sale_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("unit_cost_snapshot", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("line_total", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["dispensing_id"],
            ["dispensings.id"],
            name=op.f("fk_dispensing_items_dispensing_id_dispensings"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["prescription_item_id"],
            ["prescription_items.id"],
            name=op.f("fk_dispensing_items_prescription_item_id_prescription_items"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_dispensing_items_medicine_id_medicines"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["medicine_batches.id"],
            name=op.f("fk_dispensing_items_batch_id_medicine_batches"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sale_item_id"],
            ["sale_items.id"],
            name=op.f("fk_dispensing_items_sale_item_id_sale_items"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["unit_id"],
            ["units.id"],
            name=op.f("fk_dispensing_items_unit_id_units"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_dispensing_items_quantity")),
        sa.CheckConstraint(
            "unit_price >= 0", name=op.f("ck_dispensing_items_unit_price")
        ),
        sa.CheckConstraint(
            "unit_cost_snapshot >= 0",
            name=op.f("ck_dispensing_items_unit_cost_snapshot"),
        ),
        sa.CheckConstraint(
            "tax_amount >= 0", name=op.f("ck_dispensing_items_tax_amount")
        ),
        sa.CheckConstraint(
            "line_total >= 0", name=op.f("ck_dispensing_items_line_total")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dispensing_items")),
    )
    op.create_index(
        "ix_dispensing_items_dispensing_id", "dispensing_items", ["dispensing_id"]
    )
    op.create_index(
        "ix_dispensing_items_prescription_item_id",
        "dispensing_items",
        ["prescription_item_id"],
    )
    op.create_index("ix_dispensing_items_batch_id", "dispensing_items", ["batch_id"])


def _create_prescription_attachments() -> None:
    op.create_table(
        "prescription_attachments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("prescription_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("stored_path", sa.String(length=500), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("file_hash", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=250), nullable=True),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["prescription_id"],
            ["prescriptions.id"],
            name=op.f("fk_prescription_attachments_prescription_id_prescriptions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"],
            ["staff_members.id"],
            name=op.f("fk_prescription_attachments_uploaded_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "file_size > 0", name=op.f("ck_prescription_attachments_file_size")
        ),
        sa.CheckConstraint(
            "file_size <= 10485760",
            name=op.f("ck_prescription_attachments_file_size_max"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prescription_attachments")),
    )
    op.create_index(
        "ix_prescription_attachments_prescription_id",
        "prescription_attachments",
        ["prescription_id"],
    )


def _attach_append_only_triggers() -> None:
    """Make the ledgers append-only.

    `customer_transactions` is the **customer ledger** — a stored balance
    that drifts away from the ledger that produced it is worse than no
    balance at all, so a row is never edited or deleted (F-58, F-60). The
    `dispensings` tables are append-only for the same reason: a row saying
    a pack left the shelf is evidence, and evidence is not edited.
    """
    # The trigger function already exists — Phase 2 created it for the
    # audit tables and Phase 7 re-created it — but it is re-created here
    # with `CREATE OR REPLACE` so this migration works on its own.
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
    for table in ("customer_transactions", "dispensings", "dispensing_items"):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_append_only
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION bunotiq_append_only();
            """
        )


def _seed_customer_groups() -> None:
    """Seed three more customer groups.

    The data dictionary lists six groups; Phase 4 seeded three. These
    three bring the count to six.

    The **discount rates are provisional** (DEC-6), exactly as the Phase 4
    seeds were: the decision settled *who* may discount and *how* the cap
    is enforced, but the numeric ceilings are a business setting the pilot
    pharmacy sets. The seeded values are a benefit, not an authority.
    """
    connection = op.get_bind()
    seeds = [
        # code, name, discount_percent, max_discount_percent, credit_limit
        ("STAFF", "Staff", 10, 15, 0),
        ("STUDENT", "Student", 5, 10, 2000),
        ("HEALTH_CARE", "Health Care", 0, 5, 0),
    ]
    for code, name, discount, max_discount, credit_limit in seeds:
        connection.execute(
            sa.text(
                """
                INSERT INTO customer_groups (
                    code, name, discount_percent, max_discount_percent,
                    credit_limit, is_default, is_active
                )
                SELECT CAST(:code AS varchar), CAST(:name AS varchar),
                       CAST(:discount_percent AS numeric),
                       CAST(:max_discount_percent AS numeric),
                       CAST(:credit_limit AS numeric),
                       false, true
                WHERE NOT EXISTS (
                    SELECT 1 FROM customer_groups WHERE code = CAST(:code AS varchar)
                )
                """
            ),
            {
                "code": code,
                "name": name,
                "discount_percent": discount,
                "max_discount_percent": max_discount,
                "credit_limit": credit_limit,
            },
        )


def downgrade() -> None:
    """Remove the triggers, the seeds, the foreign keys and the fourteen tables."""
    for table in ("customer_transactions", "dispensings", "dispensing_items"):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_append_only ON {table}")

    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            DELETE FROM customer_groups
            WHERE code IN ('STAFF','STUDENT','HEALTH_CARE')
            """
        )
    )

    # The foreign keys are dropped before the tables they point at, or the
    # drop order would be a cycle.
    op.drop_constraint(
        "fk_sales_prescription_id_prescriptions", "sales", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_medicine_batches_goods_receipt_item_id_goods_receipt_items",
        "medicine_batches",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_medicine_batches_purchase_id_purchases",
        "medicine_batches",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_medicine_batches_supplier_id_suppliers",
        "medicine_batches",
        type_="foreignkey",
    )

    op.drop_table("prescription_attachments")
    op.drop_table("dispensing_items")
    op.drop_table("dispensings")
    op.drop_table("prescription_items")
    op.drop_table("prescriptions")
    op.drop_table("purchase_return_items")
    op.drop_table("purchase_returns")
    op.drop_table("goods_receipt_items")
    op.drop_table("goods_receipts")
    op.drop_table("purchase_items")
    op.drop_table("purchases")
    op.drop_table("purchase_order_items")
    op.drop_table("purchase_orders")
    op.drop_table("suppliers")
