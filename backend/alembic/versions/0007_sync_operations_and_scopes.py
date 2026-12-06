"""Phase 5: the sync tables.

The offline group — `sync_operations`, `sync_cursors` and
`device_data_scopes` — and the four `sync.*` permissions that go with it.

Three things are worth stating about this migration:

- `sync_operations` is **append-only**. The `bunotiq_append_only()`
  trigger from Phase 2 is extended to it, because an operation's row is
  its evidence: it must never be edited after the fact, and a retried push
  returns the **stored** result rather than reprocessing.
- The permission seed is **validated against the canonical catalogue**
  in `app/core/permissions.py`, exactly as Phase 4's migration did. A key
  that the code cannot check is a silently unreachable permission, so the
  migration refuses to run rather than creating one.
- `device_data_scopes` carries the F-110 enforcement point:
  `include_phi` defaults to `false`, because clinical notes, attachments
  and prescription images are never cached offline in v1.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0007_sync_operations_and_scopes"
down_revision: str | Sequence[str] | None = "0006_batch_override_permission"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The permission group this migration adds.
PERMISSION_KEYS: tuple[str, ...] = (
    "sync.push",
    "sync.pull",
    "sync.view_conflicts",
    "sync.resolve_conflicts",
)


def upgrade() -> None:
    """Create the three sync tables and seed the sync permissions."""
    from app.core.permissions import PERMISSION_SPECS

    specs = {spec.key: spec for spec in PERMISSION_SPECS}
    missing = [key for key in PERMISSION_KEYS if key not in specs]
    if missing:
        raise RuntimeError(
            f"The permission(s) {', '.join(missing)} are not in the catalogue."
        )

    op.create_table(
        "sync_operations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("device_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("operation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("operation_type", sa.String(length=40), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("payload_hash", sa.String(length=128), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "result_status",
            sa.String(length=30),
            nullable=False,
            server_default="rejected",
        ),
        sa.Column(
            "result_body", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column(
            "error_params", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column("client_created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["devices.id"],
            name="fk_sync_operations_device_id_devices",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "result_status IN ('accepted','already_processed','rejected','conflict')",
            name="ck_sync_operations_result_status",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sync_operations"),
    )

    # The duplicate guard, as a **partial** unique index.
    #
    # A conflict is an **event about** an operation — the client altered
    # a payload after creating it. It is recorded as its own row, because
    # the table is append-only and a row's result is never edited. So an
    # operation may have **several** conflict rows, but exactly **one**
    # row for the outcome that decided the operation's fate.
    op.create_index(
        "uq_sync_operations_operation_id",
        "sync_operations",
        ["operation_id"],
        unique=True,
        postgresql_where=sa.text("result_status <> 'conflict'"),
    )
    op.create_index(
        "uq_sync_operations_idempotency_key",
        "sync_operations",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("result_status <> 'conflict'"),
    )
    op.create_index(
        "ix_sync_operations_operation_id",
        "sync_operations",
        ["operation_id"],
        unique=False,
    )
    op.create_index(
        "ix_sync_operations_idempotency_key",
        "sync_operations",
        ["idempotency_key"],
        unique=False,
    )
    op.create_index(
        "ix_sync_operations_operation_type",
        "sync_operations",
        ["operation_type"],
        unique=False,
    )
    op.create_index(
        "ix_sync_operations_result_status",
        "sync_operations",
        ["result_status"],
        unique=False,
    )
    op.create_index(
        "ix_sync_operations_device_id_processed_at",
        "sync_operations",
        ["device_id", "processed_at"],
        unique=False,
    )

    op.create_table(
        "sync_cursors",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("device_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resource_type", sa.String(length=40), nullable=False),
        sa.Column("last_version", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("last_pulled_at", sa.DateTime(timezone=True), nullable=True),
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
            ["device_id"],
            ["devices.id"],
            name="fk_sync_cursors_device_id_devices",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sync_cursors"),
        sa.UniqueConstraint(
            "device_id",
            "resource_type",
            name="uq_sync_cursors_device_id_resource_type",
        ),
    )

    op.create_table(
        "device_data_scopes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("device_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resource_type", sa.String(length=40), nullable=False),
        sa.Column(
            "scope_level",
            sa.String(length=20),
            nullable=False,
            server_default="full",
        ),
        sa.Column("staff_member_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "include_phi",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("granted_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["devices.id"],
            name="fk_device_data_scopes_device_id_devices",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["staff_member_id"],
            ["staff_members.id"],
            name="fk_device_data_scopes_staff_member_id_staff_members",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["granted_by"],
            ["staff_members.id"],
            name="fk_device_data_scopes_granted_by_staff_members",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "scope_level IN ('full','minimal','none')",
            name="ck_device_data_scopes_scope_level",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_device_data_scopes"),
        sa.UniqueConstraint(
            "device_id",
            "resource_type",
            "staff_member_id",
            name="uq_device_data_scopes_device_id_resource_type_staff_member_id",
        ),
    )

    # `sync_operations` is append-only. The trigger function already exists
    # — Phase 2 created it for the audit tables — but it is re-created here
    # with `CREATE OR REPLACE` so that this migration works on its own.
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
        CREATE TRIGGER trg_sync_operations_append_only
        BEFORE UPDATE OR DELETE ON sync_operations
        FOR EACH ROW EXECUTE FUNCTION bunotiq_append_only();
        """
    )

    _seed_sync_permissions()


def _seed_sync_permissions() -> None:
    """Seed the four `sync.*` permissions and their grants.

    The seed is idempotent, and it is validated against the canonical
    catalogue — the same rule Phase 2 and Phase 4 followed.
    """
    from app.core.permissions import PERMISSION_SPECS, ROLE_SEEDS

    specs = {spec.key: spec for spec in PERMISSION_SPECS}
    missing = [key for key in PERMISSION_KEYS if key not in specs]
    if missing:
        raise RuntimeError(
            f"The permission(s) {', '.join(missing)} are not in the catalogue."
        )

    connection = op.get_bind()

    for key in PERMISSION_KEYS:
        spec = specs[key]
        connection.execute(
            sa.text(
                """
                INSERT INTO permissions (
                    permission_key, group_key, label, description, is_sensitive
                )
                VALUES (
                    :permission_key, :group_key, :label, :description, :is_sensitive
                )
                ON CONFLICT (permission_key) DO UPDATE SET
                    group_key = EXCLUDED.group_key,
                    label = EXCLUDED.label,
                    description = EXCLUDED.description,
                    is_sensitive = EXCLUDED.is_sensitive
                """
            ),
            {
                "permission_key": spec.key,
                "group_key": spec.group_key,
                "label": spec.label,
                "description": spec.description,
                "is_sensitive": spec.is_sensitive,
            },
        )

    for role_key, role_permissions in ROLE_SEEDS.items():
        held = [key for key in PERMISSION_KEYS if key in role_permissions]
        if not held:
            continue
        connection.execute(
            sa.text(
                """
                INSERT INTO role_permissions (role_id, permission_id, granted_at)
                SELECT r.id, p.id, now()
                FROM roles r
                JOIN permissions p ON p.permission_key = ANY(:permission_keys)
                WHERE r.role_key = :role_key
                ON CONFLICT (role_id, permission_id) DO NOTHING
                """
            ),
            {"role_key": role_key, "permission_keys": held},
        )


def downgrade() -> None:
    """Remove the grants, the permissions and the three tables."""
    connection = op.get_bind()

    connection.execute(
        sa.text(
            """
            DELETE FROM role_permissions
            WHERE permission_id IN (
                SELECT id FROM permissions WHERE permission_key = ANY(:permission_keys)
            )
            """
        ),
        {"permission_keys": list(PERMISSION_KEYS)},
    )

    connection.execute(
        sa.text("DELETE FROM permissions WHERE permission_key = ANY(:permission_keys)"),
        {"permission_keys": list(PERMISSION_KEYS)},
    )

    op.execute(
        "DROP TRIGGER IF EXISTS trg_sync_operations_append_only ON sync_operations"
    )

    op.drop_table("device_data_scopes")
    op.drop_table("sync_cursors")
    op.drop_table("sync_operations")
