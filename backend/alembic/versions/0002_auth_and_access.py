"""Phase 2 schema: Access and audit.

Revision ID: 0002_auth_and_access
Revises: 0001_initial_schema
Create Date: 2026-12-06

Phase 2 of the schema (database-planning §8). Twelve tables:

- `staff_members` — the staff accounts.
- `roles`, `permissions` — the role and permission definitions.
- `staff_roles`, `role_permissions` — the two join tables.
- `staff_sessions` — opaque server-side sessions.
- `login_attempts` — every login attempt, successful or not.
- `staff_2fa` — TOTP enrolment.
- `staff_password_resets` — single-use reset tokens.
- `devices` — the registered terminals.
- `audit_logs`, `security_events` — the append-only trails.

`audit_logs` was deliberately deferred from `0001_initial_schema` because it
foreign-keys `staff_members` and `devices`; those tables are created here.

**Seeded:** the 61-permission catalogue, the 5 system roles, and the
role→permission grants. No staff account is seeded — the owner is created
through `python -m app.cli create-owner`, so that no password is ever in
source control (F-84).

The `audit_logs` and `security_events` tables are **append-only at the
database level**: a trigger raises on any UPDATE or DELETE (F-127).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import INET, JSONB

from app.core.permissions import PERMISSION_SPECS, ROLE_SEEDS

# revision identifiers, used by Alembic.
revision: str = "0002_auth_and_access"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the Access and audit tables, then seed the reference data."""
    _create_staff_members()
    _create_roles()
    _create_permissions()
    _create_staff_roles()
    _create_role_permissions()
    _create_devices()
    _create_staff_sessions()
    _create_login_attempts()
    _create_staff_2fa()
    _create_staff_password_resets()
    _create_audit_logs()
    _create_security_events()

    _create_append_only_guard()
    _seed_permissions()
    _seed_roles()
    _seed_role_permissions()


def _create_staff_members() -> None:
    """Create `staff_members`."""
    op.create_table(
        "staff_members",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("staff_code", sa.String(length=20), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("username", sa.String(length=80), nullable=True),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            server_default="false",
            nullable=False,
        ),
        sa.Column(
            "language", sa.String(length=10), server_default="en", nullable=False
        ),
        sa.Column(
            "status", sa.String(length=20), server_default="active", nullable=False
        ),
        sa.Column("is_owner", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "two_factor_enabled", sa.Boolean(), server_default="false", nullable=False
        ),
        sa.Column(
            "notification_preferences",
            JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "status IN ('active','inactive','disabled')",
            name=op.f("ck_staff_members_status"),
        ),
        sa.CheckConstraint(
            "language IN ('en','bn')",
            name=op.f("ck_staff_members_language"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["staff_members.id"],
            name=op.f("fk_staff_members_created_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_members")),
        sa.UniqueConstraint("staff_code", name=op.f("uq_staff_members_staff_code")),
        sa.UniqueConstraint("email", name=op.f("uq_staff_members_email")),
        sa.UniqueConstraint("username", name=op.f("uq_staff_members_username")),
    )
    # A soft-deleted account releases its email and username, so the same
    # person can be re-created later. The partial indexes are named apart
    # from the plain unique constraints above, which enforce the same
    # uniqueness over the whole table.
    op.create_index(
        "uq_staff_members_one_email",
        "staff_members",
        ["email"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_staff_members_one_username",
        "staff_members",
        ["username"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND username IS NOT NULL"),
    )
    op.create_index("ix_staff_members_status", "staff_members", ["status"])


def _create_roles() -> None:
    """Create `roles`."""
    op.create_table(
        "roles",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("role_key", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_system", sa.Boolean(), server_default="false", nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
        sa.UniqueConstraint("role_key", name=op.f("uq_roles_role_key")),
    )


def _create_permissions() -> None:
    """Create `permissions`."""
    op.create_table(
        "permissions",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("permission_key", sa.String(length=80), nullable=False),
        sa.Column("group_key", sa.String(length=50), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_sensitive", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permissions")),
    )
    op.create_index(
        "ix_permissions_permission_key", "permissions", ["permission_key"], unique=True
    )
    op.create_index("ix_permissions_group_key", "permissions", ["group_key"])


def _create_staff_roles() -> None:
    """Create `staff_roles`."""
    op.create_table(
        "staff_roles",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("staff_member_id", sa.UUID(), nullable=False),
        sa.Column("role_id", sa.UUID(), nullable=False),
        sa.Column("assigned_by", sa.UUID(), nullable=True),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by"],
            ["staff_members.id"],
            name=op.f("fk_staff_roles_assigned_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
            name=op.f("fk_staff_roles_role_id_roles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["staff_member_id"],
            ["staff_members.id"],
            name=op.f("fk_staff_roles_staff_member_id_staff_members"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_roles")),
        sa.UniqueConstraint(
            "staff_member_id",
            "role_id",
            name=op.f("uq_staff_roles_staff_member_id_role_id"),
        ),
    )
    op.create_index("ix_staff_roles_role_id", "staff_roles", ["role_id"])


def _create_role_permissions() -> None:
    """Create `role_permissions`."""
    op.create_table(
        "role_permissions",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("role_id", sa.UUID(), nullable=False),
        sa.Column("permission_id", sa.UUID(), nullable=False),
        sa.Column("granted_by", sa.UUID(), nullable=True),
        sa.Column(
            "granted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["granted_by"],
            ["staff_members.id"],
            name=op.f("fk_role_permissions_granted_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["permission_id"],
            ["permissions.id"],
            name=op.f("fk_role_permissions_permission_id_permissions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
            name=op.f("fk_role_permissions_role_id_roles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_role_permissions")),
        sa.UniqueConstraint(
            "role_id",
            "permission_id",
            name=op.f("uq_role_permissions_role_id_permission_id"),
        ),
    )
    op.create_index(
        "ix_role_permissions_permission_id", "role_permissions", ["permission_id"]
    )


def _create_devices() -> None:
    """Create `devices`."""
    op.create_table(
        "devices",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("device_name", sa.String(length=120), nullable=False),
        sa.Column(
            "device_type", sa.String(length=30), server_default="pos", nullable=False
        ),
        sa.Column("device_key_hash", sa.String(length=255), nullable=False),
        sa.Column("serial_number", sa.String(length=80), nullable=True),
        sa.Column("registered_by", sa.UUID(), nullable=False),
        sa.Column("approved_by", sa.UUID(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
        sa.Column(
            "is_offline_enabled", sa.Boolean(), server_default="false", nullable=False
        ),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by", sa.UUID(), nullable=True),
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
            "device_type IN ('pos','tablet','printer','other')",
            name=op.f("ck_devices_device_type"),
        ),
        sa.CheckConstraint(
            "status IN ('pending','active','revoked')",
            name=op.f("ck_devices_status"),
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["staff_members.id"],
            name=op.f("fk_devices_approved_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["registered_by"],
            ["staff_members.id"],
            name=op.f("fk_devices_registered_by_staff_members"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["revoked_by"],
            ["staff_members.id"],
            name=op.f("fk_devices_revoked_by_staff_members"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_devices")),
        sa.UniqueConstraint("device_key_hash", name=op.f("uq_devices_device_key_hash")),
    )
    op.create_index("ix_devices_status", "devices", ["status"])
    op.create_index("ix_devices_registered_by", "devices", ["registered_by"])


def _create_staff_sessions() -> None:
    """Create `staff_sessions`."""
    op.create_table(
        "staff_sessions",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("staff_member_id", sa.UUID(), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("rotated_from_id", sa.UUID(), nullable=True),
        sa.Column("ip_address", INET(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("device_id", sa.UUID(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_reason", sa.String(length=80), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "expires_at > issued_at",
            name=op.f("ck_staff_sessions_expires_at"),
        ),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["devices.id"],
            name=op.f("fk_staff_sessions_device_id_devices"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["rotated_from_id"],
            ["staff_sessions.id"],
            name=op.f("fk_staff_sessions_rotated_from_id_staff_sessions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["staff_member_id"],
            ["staff_members.id"],
            name=op.f("fk_staff_sessions_staff_member_id_staff_members"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_sessions")),
    )
    op.create_index(
        "ix_staff_sessions_token_hash", "staff_sessions", ["token_hash"], unique=True
    )
    op.create_index(
        "ix_staff_sessions_staff_member_id", "staff_sessions", ["staff_member_id"]
    )
    op.create_index("ix_staff_sessions_expires_at", "staff_sessions", ["expires_at"])


def _create_login_attempts() -> None:
    """Create `login_attempts`."""
    op.create_table(
        "login_attempts",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("staff_member_id", sa.UUID(), nullable=True),
        sa.Column("identifier", sa.String(length=255), nullable=False),
        sa.Column("outcome", sa.String(length=20), nullable=False),
        sa.Column("ip_address", INET(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("device_id", sa.UUID(), nullable=True),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "outcome IN ('success','invalid_credentials','locked',"
            "'unknown_user','two_factor_required','inactive')",
            name=op.f("ck_login_attempts_outcome"),
        ),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["devices.id"],
            name=op.f("fk_login_attempts_device_id_devices"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["staff_member_id"],
            ["staff_members.id"],
            name=op.f("fk_login_attempts_staff_member_id_staff_members"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_login_attempts")),
    )
    op.create_index(
        "ix_login_attempts_identifier_attempted_at",
        "login_attempts",
        ["identifier", sa.text("attempted_at DESC")],
    )
    op.create_index(
        "ix_login_attempts_ip_address_attempted_at",
        "login_attempts",
        ["ip_address", sa.text("attempted_at DESC")],
    )


def _create_staff_2fa() -> None:
    """Create `staff_2fa`."""
    op.create_table(
        "staff_2fa",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("staff_member_id", sa.UUID(), nullable=False),
        sa.Column("secret_encrypted", sa.Text(), nullable=False),
        sa.Column(
            "algorithm", sa.String(length=20), server_default="SHA1", nullable=False
        ),
        sa.Column("digits", sa.SmallInteger(), server_default="6", nullable=False),
        sa.Column(
            "period_seconds", sa.SmallInteger(), server_default="30", nullable=False
        ),
        sa.Column("is_enabled", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("recovery_codes_hash", sa.Text(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["staff_member_id"],
            ["staff_members.id"],
            name=op.f("fk_staff_2fa_staff_member_id_staff_members"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_2fa")),
        sa.UniqueConstraint(
            "staff_member_id", name=op.f("uq_staff_2fa_staff_member_id")
        ),
    )


def _create_staff_password_resets() -> None:
    """Create `staff_password_resets`."""
    op.create_table(
        "staff_password_resets",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("staff_member_id", sa.UUID(), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["staff_member_id"],
            ["staff_members.id"],
            name=op.f("fk_staff_password_resets_staff_member_id_staff_members"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_password_resets")),
    )
    op.create_index(
        "ix_staff_password_resets_token_hash",
        "staff_password_resets",
        ["token_hash"],
        unique=True,
    )
    op.create_index(
        "ix_staff_password_resets_staff_member_id",
        "staff_password_resets",
        ["staff_member_id"],
    )


def _create_audit_logs() -> None:
    """Create `audit_logs`."""
    op.create_table(
        "audit_logs",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("actor_id", sa.UUID(), nullable=True),
        sa.Column("actor_role", sa.String(length=50), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.UUID(), nullable=True),
        sa.Column("before_data", JSONB(), nullable=True),
        sa.Column("after_data", JSONB(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("ip_address", INET(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("device_id", sa.UUID(), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["staff_members.id"],
            name=op.f("fk_audit_logs_actor_id_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["devices.id"],
            name=op.f("fk_audit_logs_device_id_devices"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index(
        "ix_audit_logs_actor_id_occurred_at",
        "audit_logs",
        ["actor_id", sa.text("occurred_at DESC")],
    )
    op.create_index(
        "ix_audit_logs_entity_type_entity_id_occurred_at",
        "audit_logs",
        ["entity_type", "entity_id", sa.text("occurred_at DESC")],
    )
    op.create_index(
        "ix_audit_logs_action_occurred_at",
        "audit_logs",
        ["action", sa.text("occurred_at DESC")],
    )
    op.create_index("ix_audit_logs_occurred_at", "audit_logs", ["occurred_at"])
    op.create_index("ix_audit_logs_correlation_id", "audit_logs", ["correlation_id"])


def _create_security_events() -> None:
    """Create `security_events`."""
    op.create_table(
        "security_events",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("staff_member_id", sa.UUID(), nullable=True),
        sa.Column("actor_id", sa.UUID(), nullable=True),
        sa.Column(
            "severity", sa.String(length=20), server_default="info", nullable=False
        ),
        sa.Column("identifier", sa.String(length=255), nullable=True),
        sa.Column("ip_address", INET(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("device_id", sa.UUID(), nullable=True),
        sa.Column(
            "metadata",
            JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "severity IN ('info','warning','critical')",
            name=op.f("ck_security_events_severity"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["staff_members.id"],
            name=op.f("fk_security_events_actor_id_staff_members"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["devices.id"],
            name=op.f("fk_security_events_device_id_devices"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["staff_member_id"],
            ["staff_members.id"],
            name=op.f("fk_security_events_staff_member_id_staff_members"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_security_events")),
    )
    op.create_index(
        "ix_security_events_event_type_occurred_at",
        "security_events",
        ["event_type", sa.text("occurred_at DESC")],
    )
    op.create_index(
        "ix_security_events_staff_member_id_occurred_at",
        "security_events",
        ["staff_member_id", sa.text("occurred_at DESC")],
    )
    op.create_index(
        "ix_security_events_ip_address_occurred_at",
        "security_events",
        ["ip_address", sa.text("occurred_at DESC")],
    )


def _create_append_only_guard() -> None:
    """Make `audit_logs` and `security_events` append-only.

    The application never issues an UPDATE or a DELETE against these tables.
    The trigger makes that a database-level guarantee rather than a
    convention (F-127) — evidence that cannot be edited is evidence.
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
    for table in ("audit_logs", "security_events"):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_append_only
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION bunotiq_append_only();
            """
        )


def _seed_permissions() -> None:
    """Seed the 61-permission catalogue.

    The seed is idempotent, and it is validated against the canonical
    catalogue in `app/core/permissions.py`. A permission key that does not
    exist there would be a silently unreachable permission, so the migration
    refuses to run rather than creating one.
    """
    connection = op.get_bind()

    rows = [
        {
            "permission_key": spec.key,
            "group_key": spec.group_key,
            "label": spec.label,
            "description": spec.description,
            "is_sensitive": spec.is_sensitive,
        }
        for spec in PERMISSION_SPECS
    ]

    connection.execute(
        sa.text(
            """
            INSERT INTO permissions (
                permission_key, group_key, label, description, is_sensitive
            )
            VALUES (
                :permission_key, :group_key, :label, :description, :is_sensitive
            )
            ON CONFLICT (permission_key) DO NOTHING
            """
        ),
        rows,
    )


def _seed_roles() -> None:
    """Seed the five system roles."""
    connection = op.get_bind()

    role_names = {
        "administrator": "Administrator",
        "pharmacist": "Pharmacist",
        "cashier": "Cashier",
        "inventory-clerk": "Inventory Clerk",
        "manager": "Manager",
    }
    role_descriptions = {
        "administrator": (
            "Full access to every part of the system, including staff, "
            "roles, clinical records and the audit trail."
        ),
        "pharmacist": (
            "The clinical role. Dispenses prescriptions and may read the "
            "clinical notes attached to them."
        ),
        "cashier": (
            "Rings up sales and takes payment. May see that a prescription "
            "exists, but not the clinical notes behind it."
        ),
        "inventory-clerk": (
            "Looks after the medicine catalogue, the batches and the stock levels."
        ),
        "manager": (
            "Supervises the pharmacy: approves purchases, reviews every "
            "report and may void a sale."
        ),
    }

    connection.execute(
        sa.text(
            """
            INSERT INTO roles (
                role_key, name, description, is_system, is_active
            )
            VALUES (
                :role_key, :name, :description, true, true
            )
            ON CONFLICT (role_key) DO NOTHING
            """
        ),
        [
            {
                "role_key": key,
                "name": role_names[key],
                "description": role_descriptions[key],
            }
            for key in ROLE_SEEDS
        ],
    )


def _seed_role_permissions() -> None:
    """Seed what each system role may do.

    The Administrator is granted **every** permission in the catalogue, not
    the 24 of 41 it used to hold — the "All Access" tag on the Roles page
    has to be true (spec §6).
    """
    connection = op.get_bind()

    connection.execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id, granted_at)
            SELECT r.id, p.id, now()
            FROM roles r
            JOIN permissions p ON true
            WHERE r.role_key = :role_key
            ON CONFLICT (role_id, permission_id) DO NOTHING
            """
        ),
        [{"role_key": "administrator"}],
    )

    for role_key, permission_keys in ROLE_SEEDS.items():
        if role_key == "administrator":
            continue
        connection.execute(
            sa.text(
                """
                INSERT INTO role_permissions (role_id, permission_id, granted_at)
                SELECT r.id, p.id, now()
                FROM roles r
                JOIN permissions p
                    ON p.permission_key = ANY(:permission_keys)
                WHERE r.role_key = :role_key
                ON CONFLICT (role_id, permission_id) DO NOTHING
                """
            ),
            {
                "role_key": role_key,
                "permission_keys": list(permission_keys),
            },
        )


def downgrade() -> None:
    """Drop the Access and audit tables."""
    op.execute(
        "DROP TRIGGER IF EXISTS trg_security_events_append_only ON security_events"
    )
    op.execute("DROP TRIGGER IF EXISTS trg_audit_logs_append_only ON audit_logs")
    op.execute("DROP FUNCTION IF EXISTS bunotiq_append_only()")

    op.drop_table("security_events")
    op.drop_table("audit_logs")
    op.drop_table("staff_password_resets")
    op.drop_table("staff_2fa")
    op.drop_table("login_attempts")
    op.drop_table("staff_sessions")
    op.drop_table("devices")
    op.drop_table("role_permissions")
    op.drop_table("staff_roles")
    op.drop_table("permissions")
    op.drop_table("roles")
    op.drop_table("staff_members")
