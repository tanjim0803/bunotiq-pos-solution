"""Wave 6: seed the `notifications.view` permission and its grants.

**The gap this closes.** The contract (§11.2, §11.3) says the inbox is
guarded by `notifications.view`. The catalogue held only
`notifications.manage` — the right to *configure* notifications and
their recipients — and the notifications group has **one** key. So the
guard named by the contract could not be written, and the key that did
exist was held by the Administrator alone.

That would have left the inbox reachable by exactly one role. The
inbox is **per person**: the generator writes a recipient row for every
member whose preferences allow the alert, and the query starts at
`notification_recipients` and is bounded by the caller's own id. A
Cashier's own stock alert is the Cashier's own business — reading it is
not an administrative act, and gating it behind the same key as
*configuring* the notifications would put it out of reach of four roles
out of five.

So the catalogue gains `notifications.view` — the right to read **your
own** inbox and mark things read or dismissed — alongside the existing
`notifications.manage`. Every system role holds `notifications.view`;
`notifications.manage` stays with the Administrator alone, because
configuring what the shop is told is the owner's call.

**The seed is idempotent and validated**, exactly as `0002`, `0006`,
`0007`, `0011` and `0013` were: the key must exist in the catalogue or
the migration raises, and every write is an upsert. The grants follow
`ROLE_SEEDS`, so a role that holds the key in the catalogue holds it in
the database afterwards.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
#
# The id is **29 characters**, because `alembic_version.version_num` is a
# `varchar(32)` and a longer id fails the migration with a `DataError`
# when Alembic tries to write it — the revision is applied but the
# version stamp is not, which leaves the database claiming to be behind.
revision: str = "0017_seed_notifications_view"
down_revision: str | Sequence[str] | None = "0016_notifications"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The one permission this migration seeds.
PERMISSION_KEYS: tuple[str, ...] = ("notifications.view",)


def upgrade() -> None:
    """Seed the permission and the grants that follow from it."""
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
    """Remove the grants and the permission."""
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
