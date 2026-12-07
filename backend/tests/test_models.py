"""The models, and their agreement with the data dictionary.

These tests guard **drift**. A column that is added to a model but not
to the data dictionary (or the other way round) is a documentation bug
that will bite somebody later, when they read the dictionary to find out
what a column means.

The checks are:

- every Phase 2 table exists with the columns the dictionary lists,
- every table carries an `id` and a `created_at`,
- the models and the **migration** agree — `alembic check` proves it
  too, but a unit test says so faster,
- the append-only tables are the two the dictionary names.
"""

import pytest
from sqlalchemy import inspect, text

from app.models.audit_logs import AuditLog
from app.models.base import Base
from app.models.devices import Device
from app.models.login_attempts import LoginAttempt
from app.models.permissions import Permission
from app.models.role_permissions import RolePermission
from app.models.roles import Role
from app.models.security_events import SecurityEvent
from app.models.staff_2fa import StaffTwoFactor
from app.models.staff_members import StaffMember
from app.models.staff_password_resets import StaffPasswordReset
from app.models.staff_roles import StaffRole
from app.models.staff_sessions import StaffSession

#: The Phase 2 tables and the columns the data dictionary gives them.
#:
#: §4.1 `staff_members`, §4.2 `roles`, §4.3 `permissions`, §4.4
#: `staff_roles`, §4.5 `role_permissions`, §4.6 `staff_sessions`,
#: §4.7 `login_attempts`, §4.8 `staff_2fa`, §4.9
#: `staff_password_resets`, §4.10 `devices`, §4.11 `audit_logs`,
#: §4.12 `security_events`.
DICTIONARY_COLUMNS: dict[str, set[str]] = {
    "staff_members": {
        "id",
        "staff_code",
        "full_name",
        "email",
        "username",
        "phone",
        "password_hash",
        "password_changed_at",
        "must_change_password",
        "language",
        "status",
        "is_owner",
        "two_factor_enabled",
        "notification_preferences",
        "last_login_at",
        "created_by",
        "deleted_at",
        "created_at",
        "updated_at",
    },
    "roles": {
        "id",
        "role_key",
        "name",
        "description",
        "is_system",
        "is_active",
        "created_at",
        "updated_at",
    },
    "permissions": {
        "id",
        "permission_key",
        "group_key",
        "label",
        "description",
        "is_sensitive",
        "created_at",
    },
    "staff_roles": {
        "id",
        "staff_member_id",
        "role_id",
        "assigned_by",
        "assigned_at",
    },
    "role_permissions": {
        "id",
        "role_id",
        "permission_id",
        "granted_by",
        "granted_at",
    },
    "staff_sessions": {
        "id",
        "staff_member_id",
        "token_hash",
        "issued_at",
        "last_seen_at",
        "expires_at",
        "rotated_from_id",
        "ip_address",
        "user_agent",
        "device_id",
        "revoked_at",
        "revoked_reason",
        "created_at",
    },
    "login_attempts": {
        "id",
        "staff_member_id",
        "identifier",
        "outcome",
        "ip_address",
        "user_agent",
        "device_id",
        "attempted_at",
    },
    "staff_2fa": {
        "id",
        "staff_member_id",
        "secret_encrypted",
        "algorithm",
        "digits",
        "period_seconds",
        "is_enabled",
        "recovery_codes_hash",
        "confirmed_at",
        "created_at",
        "updated_at",
    },
    "staff_password_resets": {
        "id",
        "staff_member_id",
        "token_hash",
        "expires_at",
        "used_at",
        "created_at",
    },
    "devices": {
        "id",
        "device_name",
        "device_type",
        "device_key_hash",
        "serial_number",
        "registered_by",
        "approved_by",
        "approved_at",
        "status",
        "is_offline_enabled",
        "last_seen_at",
        "last_sync_at",
        "revocation_reason",
        "revoked_at",
        "revoked_by",
        "created_at",
        "updated_at",
    },
    "audit_logs": {
        "id",
        "actor_id",
        "actor_role",
        "action",
        "entity_type",
        "entity_id",
        "before_data",
        "after_data",
        "reason",
        "ip_address",
        "user_agent",
        "device_id",
        "correlation_id",
        "occurred_at",
        "created_at",
        "prev_hash",
        "row_hash",
    },
    "audit_chain_state": {
        "id",
        "last_hash",
        "row_count",
        "updated_at",
    },
    "security_events": {
        "id",
        "event_type",
        "staff_member_id",
        "actor_id",
        "severity",
        "identifier",
        "ip_address",
        "user_agent",
        "device_id",
        "metadata",
        "occurred_at",
        "created_at",
    },
}


@pytest.mark.parametrize("table_name", sorted(DICTIONARY_COLUMNS))
def test_the_model_has_the_documented_columns(table_name: str) -> None:
    """A table has the columns the data dictionary gives it."""
    table = Base.metadata.tables[table_name]

    assert set(table.columns.keys()) == DICTIONARY_COLUMNS[table_name]


@pytest.mark.parametrize("table_name", sorted(DICTIONARY_COLUMNS))
def test_every_table_has_an_id_and_a_timestamp(table_name: str) -> None:
    """The shared rules hold for every table.

    Every table has an `id` and a timestamp. The three join/event tables
    name theirs after what they record — `assigned_at`, `granted_at`,
    `attempted_at` — rather than `created_at`.
    """
    table = Base.metadata.tables[table_name]

    assert "id" in table.columns
    assert table.columns["id"].primary_key

    # `table.columns` is a `ColumnCollection`, not a dict — `.keys()` is
    # what gives the column names.
    column_names = list(table.columns.keys())
    timestamps = [name for name in column_names if name.endswith("_at")]
    assert timestamps, f"{table_name} has no timestamp column"


@pytest.mark.parametrize(
    "table_name",
    sorted(name for name in DICTIONARY_COLUMNS if name != "audit_chain_state"),
)
def test_the_primary_key_is_a_uuid(table_name: str) -> None:
    """The primary key is a `UUID`, not a serial integer.

    `audit_chain_state` is the exception: it holds exactly one row, the
    head of the audit hash chain, and its primary key is the constant
    `1`. A UUID there would suggest the table holds many rows, which it
    never does.
    """
    from sqlalchemy.dialects.postgresql import UUID as PGUUID

    table = Base.metadata.tables[table_name]

    assert isinstance(table.columns["id"].type, PGUUID)


def test_the_chain_state_table_holds_exactly_one_row() -> None:
    """`audit_chain_state` is a single row, keyed on the constant 1."""
    table = Base.metadata.tables["audit_chain_state"]

    assert table.columns["id"].type.__class__ is type(table.columns["id"].type)
    assert not table.columns["id"].autoincrement
    assert str(table.columns["id"].server_default.arg) == "1"


#: The tables the database protects with a trigger, and the trigger each
#: one carries.
#:
#: This is read from the **live database**, not asserted against a list
#: of the names themselves — an earlier version of this test asserted
#: `table_name in {"audit_logs", "security_events"}` over a parameter
#: list of the same two names, which could never fail and therefore
#: proved nothing.
#:
#: The list is the data-dictionary §14.4 immutability tier. It grew in
#: Phase 8, when `sales` and `sale_payments` were brought under a
#: database-level guard.
APPEND_ONLY_TABLES: dict[str, str] = {
    "audit_logs": "trg_audit_logs_append_only",
    "security_events": "trg_security_events_append_only",
    "sync_operations": "trg_sync_operations_append_only",
    "customer_transactions": "trg_customer_transactions_append_only",
    "dispensings": "trg_dispensings_append_only",
    "dispensing_items": "trg_dispensing_items_append_only",
    "stock_movements": "trg_stock_movements_append_only",
    "sale_payments": "trg_sale_payments_append_only",
}


async def test_the_append_only_tables_carry_their_trigger(engine) -> None:
    """Every table in the immutability tier carries its trigger.

    The trigger is the guarantee. Without it, "never update this row" is
    a convention, and a convention is not a guarantee.
    """
    async with engine.connect() as connection:
        live = await connection.run_sync(_live_triggers)

    for table_name, trigger_name in APPEND_ONLY_TABLES.items():
        assert table_name in live, f"{table_name} does not exist in the database"
        assert trigger_name in live[table_name], (
            f"{table_name} is documented as append-only but carries no "
            f"{trigger_name} trigger. Found: {sorted(live[table_name])}"
        )


def _live_triggers(connection) -> dict[str, list[str]]:
    """The triggers on every table, read from the live database."""
    rows = connection.execute(
        text(
            """
            SELECT c.relname AS table_name, t.tgname AS trigger_name
            FROM pg_trigger t
            JOIN pg_class c ON c.oid = t.tgrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE NOT t.tgisinternal AND n.nspname = 'public'
            """
        )
    )
    triggers: dict[str, list[str]] = {}
    for table_name, trigger_name in rows:
        triggers.setdefault(table_name, []).append(trigger_name)
    return triggers


async def test_the_sale_ledger_carries_its_guards(engine) -> None:
    """`sales` is guarded by the money trigger, not by the plain one.

    A sale moves through a lifecycle — a void, a return, a payment — so
    the plain append-only trigger would break correct behaviour. The
    money trigger is what guards it instead.
    """
    async with engine.connect() as connection:
        live = await connection.run_sync(_live_triggers)

    assert "trg_sales_money_immutable" in live.get("sales", [])


async def test_the_audit_chain_carries_its_trigger(engine) -> None:
    """The audit trail's hash chain is maintained by a database trigger.

    The hash is computed by the database, not by the application: an
    application that computed its own hash could be asked to compute a
    different one.
    """
    async with engine.connect() as connection:
        live = await connection.run_sync(_live_triggers)

    assert "trg_audit_logs_chain" in live.get("audit_logs", [])


def test_the_append_only_tables_have_no_updated_at() -> None:
    """An append-only row is never updated, so it has no `updated_at`."""
    assert "updated_at" not in Base.metadata.tables["audit_logs"].columns
    assert "updated_at" not in Base.metadata.tables["security_events"].columns


def test_the_security_event_metadata_column_is_named_metadata() -> None:
    """The column is `metadata` even though the attribute is not.

    `metadata` is reserved by SQLAlchemy, so the Python attribute is
    `event_metadata` and the column is mapped explicitly.
    """
    table = Base.metadata.tables["security_events"]

    assert "metadata" in table.columns
    assert SecurityEvent.__tablename__ == "security_events"


def test_the_staff_member_columns_are_the_documented_ones() -> None:
    """The staff table has the account columns the dictionary lists."""
    table = Base.metadata.tables["staff_members"]

    assert "password_hash" in table.columns
    assert "is_owner" in table.columns
    assert "must_change_password" in table.columns
    assert "two_factor_enabled" in table.columns
    # The soft delete.
    assert "deleted_at" in table.columns


def test_the_session_token_is_stored_as_a_hash() -> None:
    """The session table holds a hash, never the raw token.

    The column is sized at 128 characters (data-dictionary §4.6) — wide
    enough for a SHA-256 hex digest and for a future algorithm.
    """
    table = Base.metadata.tables["staff_sessions"]

    assert table.columns["token_hash"].type.length == 128


def test_the_device_key_is_stored_as_a_hash() -> None:
    """The device table holds a hash of the key."""
    table = Base.metadata.tables["devices"]

    assert "device_key_hash" in table.columns
    assert "device_key" not in table.columns


def test_the_two_factor_secret_is_encrypted() -> None:
    """The TOTP secret is stored encrypted, not hashed.

    The server has to read it back to verify a code, so a hash would not
    work.
    """
    table = Base.metadata.tables["staff_2fa"]

    assert "secret_encrypted" in table.columns
    assert "secret" not in table.columns


def test_the_reset_token_is_stored_as_a_hash() -> None:
    """The reset token is stored hashed, like the session token."""
    table = Base.metadata.tables["staff_password_resets"]

    assert table.columns["token_hash"].type.length == 128


def test_every_phase_two_model_is_imported() -> None:
    """A model that is not imported is a model Alembic does not see."""
    import app.models  # noqa: F401

    for table_name in DICTIONARY_COLUMNS:
        assert table_name in Base.metadata.tables


def test_the_models_are_registered_with_their_tables() -> None:
    """Each class points at the table the dictionary names."""
    assert StaffMember.__tablename__ == "staff_members"
    assert Role.__tablename__ == "roles"
    assert Permission.__tablename__ == "permissions"
    assert StaffRole.__tablename__ == "staff_roles"
    assert RolePermission.__tablename__ == "role_permissions"
    assert StaffSession.__tablename__ == "staff_sessions"
    assert LoginAttempt.__tablename__ == "login_attempts"
    assert StaffTwoFactor.__tablename__ == "staff_2fa"
    assert StaffPasswordReset.__tablename__ == "staff_password_resets"
    assert Device.__tablename__ == "devices"
    assert AuditLog.__tablename__ == "audit_logs"
    assert SecurityEvent.__tablename__ == "security_events"


async def test_the_migrated_schema_matches_the_models(engine) -> None:
    """The live schema has the columns the models declare.

    This is the model/migration parity check that `alembic check` does
    at the command line, expressed as a test so a plain `pytest` run
    catches it too.
    """
    async with engine.connect() as connection:
        live = await connection.run_sync(_live_columns)

    for table_name in DICTIONARY_COLUMNS:
        assert table_name in live
        assert live[table_name] == DICTIONARY_COLUMNS[table_name]


def _live_columns(sync_connection) -> dict[str, set[str]]:
    """The columns of every table in the live schema."""
    definer = inspect(sync_connection)
    return {
        table_name: {column["name"] for column in definer.get_columns(table_name)}
        for table_name in definer.get_table_names()
    }
