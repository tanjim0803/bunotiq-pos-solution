"""Phase 4 follow-up: the batch-override permission.

DEC-5 gives the Pharmacist and the Manager the right to sell a batch the
FEFO rule would have passed over. That right is a **permission**, not a
role-wide behaviour, so it is seeded here as a key of its own and granted
to the three roles that hold it.

The catalogue grew from 61 keys to 62, and the grants from 155 to 158.

The seed is idempotent, and it is validated against the canonical
catalogue in `app/core/permissions.py` — a permission key that does not
exist there would be a silently unreachable permission, so the migration
refuses to run rather than creating one.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0006_batch_override_permission"
down_revision: str | Sequence[str] | None = "0005_sales_and_payments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The permission this migration adds.
PERMISSION_KEY = "sales.batch.override"

#: The roles that hold it: the Administrator (every permission), the
#: Pharmacist and the Manager (DEC-5).
ROLE_KEYS: tuple[str, ...] = ("administrator", "pharmacist", "manager")


def upgrade() -> None:
    """Add the permission and grant it to the roles that hold it."""
    from app.core.permissions import PERMISSION_SPECS

    spec = next(
        (spec for spec in PERMISSION_SPECS if spec.key == PERMISSION_KEY),
        None,
    )
    if spec is None:
        # The catalogue no longer names the key, so there is nothing to
        # seed. Failing loudly beats creating a permission the code can
        # never check.
        raise RuntimeError(
            f"The permission {PERMISSION_KEY!r} is not in the catalogue."
        )

    connection = op.get_bind()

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
        [
            {
                "permission_key": spec.key,
                "group_key": spec.group_key,
                "label": spec.label,
                "description": spec.description,
                "is_sensitive": spec.is_sensitive,
            }
        ],
    )

    connection.execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id, granted_at)
            SELECT r.id, p.id, now()
            FROM roles r
            JOIN permissions p ON p.permission_key = :permission_key
            WHERE r.role_key = ANY(:role_keys)
            ON CONFLICT (role_id, permission_id) DO NOTHING
            """
        ),
        {
            "permission_key": PERMISSION_KEY,
            "role_keys": list(ROLE_KEYS),
        },
    )


def downgrade() -> None:
    """Remove the grants and the permission."""
    connection = op.get_bind()

    connection.execute(
        sa.text(
            """
            DELETE FROM role_permissions
            WHERE permission_id = (
                SELECT id FROM permissions WHERE permission_key = :permission_key
            )
            """
        ),
        {"permission_key": PERMISSION_KEY},
    )

    connection.execute(
        sa.text("DELETE FROM permissions WHERE permission_key = :permission_key"),
        {"permission_key": PERMISSION_KEY},
    )
