"""Phase 3 follow-up: the append-only trails reference their actors softly.

Revision ID: 0004_soft_reference_audit_actors
Revises: 0003_catalogue_and_stock
Create Date: 2026-12-06

**Why this migration exists.** `audit_logs` and `security_events` are
append-only at the database level (F-127): a trigger raises on any UPDATE
or DELETE. Their foreign keys to `staff_members` and `devices`, however,
were declared `ON DELETE SET NULL` — and PostgreSQL implements that
referential action as an **UPDATE** on the referencing table. Deleting a
staff member therefore fired the append-only trigger and the delete was
refused:

    Table audit_logs is append-only; UPDATE is not permitted

The two requirements were in genuine conflict, and the append-only one is
the stronger: evidence that cannot be edited is evidence (F-127). An audit
row must also survive its actor exactly as it was written — nulling the
actor on delete would rewrite history.

**The fix.** The actor columns become **soft references** — plain UUIDs
with no foreign key — the same treatment `stock_movements.reference_id`
already has (the referenced document lives in another module, and the
column is the reference that ties them together).

- `audit_logs.actor_id`, `audit_logs.device_id`
- `security_events.staff_member_id`, `security_events.actor_id`,
  `security_events.device_id`

The columns keep their names, types, indexes and nullability. Only the
constraints are dropped, so the downgrade restores the previous schema
exactly.
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004_soft_reference_audit_actors"
down_revision: str | Sequence[str] | None = "0003_catalogue_and_stock"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The foreign keys to drop, as (table, constraint name).
DROPPED_FOREIGN_KEYS: tuple[tuple[str, str], ...] = (
    ("audit_logs", "fk_audit_logs_actor_id_staff_members"),
    ("audit_logs", "fk_audit_logs_device_id_devices"),
    ("security_events", "fk_security_events_staff_member_id_staff_members"),
    ("security_events", "fk_security_events_actor_id_staff_members"),
    ("security_events", "fk_security_events_device_id_devices"),
)

#: The same constraints, recreated on the downgrade.
RESTORED_FOREIGN_KEYS: tuple[tuple[str, str, str, str], ...] = (
    (
        "audit_logs",
        "fk_audit_logs_actor_id_staff_members",
        "actor_id",
        "staff_members",
    ),
    ("audit_logs", "fk_audit_logs_device_id_devices", "device_id", "devices"),
    (
        "security_events",
        "fk_security_events_staff_member_id_staff_members",
        "staff_member_id",
        "staff_members",
    ),
    (
        "security_events",
        "fk_security_events_actor_id_staff_members",
        "actor_id",
        "staff_members",
    ),
    (
        "security_events",
        "fk_security_events_device_id_devices",
        "device_id",
        "devices",
    ),
)


def upgrade() -> None:
    """Drop the foreign keys that conflict with the append-only guard."""
    for table, constraint in DROPPED_FOREIGN_KEYS:
        op.drop_constraint(constraint, table, type_="foreignkey")


def downgrade() -> None:
    """Restore the foreign keys.

    The append-only trigger is left in place — it belongs to `0002` and is
    not this migration's to change. Restoring the constraints therefore
    reinstates the conflict this migration resolved, which is exactly what
    a downgrade means.
    """
    for table, constraint, column, referred in RESTORED_FOREIGN_KEYS:
        op.create_foreign_key(
            constraint,
            table,
            referred,
            [column],
            ["id"],
            ondelete="SET NULL",
        )
