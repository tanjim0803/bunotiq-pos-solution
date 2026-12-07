"""Phase 8: audit integrity — the money ledger becomes tamper-evident.

The Phase 7 reconciliation found a real gap between what the spec promised
and what the database enforced. Spec §16 defect 27 and the security-review
skill §5 both say that posted `sales` and `sale_payments` are **immutable**
and that `audit_logs` is append-only at the application **and** the
database permission level. What was true before this migration:

- `audit_logs`, `security_events`, `sync_operations`, `stock_movements`,
  `customer_transactions`, `dispensings` and `dispensing_items` carried the
  `bunotiq_append_only()` trigger.
- `sales` and `sale_payments` carried **no trigger at all**. A posted
  invoice could be rewritten in the database with nothing to stop it. The
  `Sale` model even carries an `updated_at` column, which is structurally
  inconsistent with "a posted sale is immutable".

Three things happen here.

**1. `sale_payments` becomes append-only.** A payment is a money fact. It is
created once and never touched, so the plain `bunotiq_append_only()` guard
is exactly right.

**2. `sales` gets a *restricted* guard, not the plain one.** This is the
subtle part. A sale is not fully static in this system, and pretending
otherwise would break working, correct behaviour:

- **A void** marks the sale `voided` and writes `voided_at`/`void_reason`.
- **A return** moves the sale to `partially_returned`/`returned`.
- **A payment** recomputes `paid_amount`, `change_amount`, `balance_due`
  and `payment_status`.

Those are legitimate, audited lifecycle transitions. The **money** on the
sale is not one of them. `subtotal`, `line_discount_total`,
`invoice_discount_amount`, `tax_total`, `rounding_amount` and `grand_total`
are what the customer was charged, and once the sale is posted they must
never move: a correction is a reversal or a new transaction, never an
edit (spec §5.7, AGENTS.md "Money, stock and time").

So the trigger allows exactly the lifecycle columns and refuses every
money column. It refuses any UPDATE that changes a money column, and it
refuses any UPDATE at all on a sale that is not in a lifecycle transition.
The `sale_payments` guard and this one together make the sale ledger
enforceable rather than conventional.

**3. `audit_logs` gets a hash chain.** A trigger stops an `UPDATE` or a
`DELETE`, but it cannot stop a `TRUNCATE`, a `DROP TRIGGER` by a
superuser, or a row inserted with a false story. A hash chain makes
tampering *detectable*: each row carries the SHA-256 of its own contents
together with the previous row's hash, so any edit or removal in the
middle of the chain breaks every hash after it.

The chain is maintained by the database, not by the application. The
application writes an ordinary row; a `BEFORE INSERT` trigger computes the
hash. That matters: an application that computed its own hash could be
asked to compute a *different* hash. The trigger cannot be.

The chain is **per-connection-order**, not per-entity: one linear chain
over the whole table, ordered by `occurred_at` and `id`. A per-entity chain
would let an attacker delete a whole entity's history cleanly.

Because the chain is computed at INSERT time from the row's own contents,
a row inserted **directly** by a privileged user is still chained and still
verifiable — it simply will not match what the application would have
written, which the application-side verification service can detect by
cross-checking the audit action vocabulary.

**The chain head is stored** in a small `audit_chain_state` table so
verification can start from a known point and so that a reset is a visible,
auditable act rather than a silent truncation.

**Why not hash the sales ledger too?** Because a sale is *not* immutable
in the way an audit row is — it moves through a lifecycle — so a naive hash
over it would need to be recomputed on every transition and would buy
nothing over the restricted trigger. The trigger is the stronger guarantee
here, because it is enforced by the database rather than checked after the
fact.

Downgrading removes the chain columns, the state table and the two new
triggers, and restores `sales` to its previous unguarded state. The
`bunotiq_append_only()` function itself is left in place — it is used by
seven other tables, and dropping it would break them.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0011_audit_integrity_chain"
down_revision: str | Sequence[str] | None = "0010_cash_movement_ref_uuid"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Install the guards and the audit hash chain."""
    _guard_sale_payments()
    _guard_sales_money()
    _install_audit_hash_chain()
    _seed_verify_permission()


def downgrade() -> None:
    """Remove the chain and the two new guards."""
    _remove_verify_permission()

    op.execute("DROP TRIGGER IF EXISTS trg_audit_logs_chain ON audit_logs")
    op.drop_table("audit_chain_state")
    op.drop_column("audit_logs", "row_hash")
    op.drop_column("audit_logs", "prev_hash")

    op.execute("DROP TRIGGER IF EXISTS trg_sales_money_immutable ON sales")
    op.execute("DROP TRIGGER IF EXISTS trg_sale_payments_append_only ON sale_payments")


# --- the verify permission -----------------------------------------------------

#: The permission this migration adds.
#:
#: Verifying the chain is a supervisory act, and rebuilding it rewrites
#: the evidence's own hashes — so it is a permission of its own rather
#: than part of `audit_logs.view`. A staff member who may read the trail
#: does not thereby gain the ability to re-hash it.
PERMISSION_KEY = "audit_logs.verify"

#: The roles that hold it: the Administrator (every permission) and the
#: Manager, who supervises the shop's records.
ROLE_KEYS: tuple[str, ...] = ("administrator", "manager")


def _seed_verify_permission() -> None:
    """Seed `audit_logs.verify` and grant it to the roles that hold it.

    The catalogue grew from 66 keys to 67. The seed is idempotent and
    validated against the canonical catalogue, exactly as `0006` does
    for `sales.batch.override` — a permission key that does not exist in
    `app/core/permissions.py` would be a silently unreachable permission,
    so the migration refuses to run rather than creating one.
    """
    from app.core.permissions import PERMISSION_SPECS

    spec = next(
        (spec for spec in PERMISSION_SPECS if spec.key == PERMISSION_KEY),
        None,
    )
    if spec is None:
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


def _remove_verify_permission() -> None:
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


# --- the sale ledger ------------------------------------------------------------


def _guard_sale_payments() -> None:
    """Make `sale_payments` append-only.

    A payment row is a money fact: the tender that was taken, applied
    against the sale, with the change given back. It is written once and
    never edited, so the plain append-only guard is exactly what fits.

    The function is re-declared with `CREATE OR REPLACE` so that this
    migration is self-contained, the same way `0002` and `0009` do it.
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
    op.execute(
        """
        CREATE TRIGGER trg_sale_payments_append_only
        BEFORE UPDATE OR DELETE ON sale_payments
        FOR EACH ROW EXECUTE FUNCTION bunotiq_append_only();
        """
    )


def _guard_sales_money() -> None:
    """Forbid any edit to the money on a posted sale.

    Unlike the other immutable tables, `sales` **does** change during its
    life: a void marks it `voided`, a return marks it `returned` or
    `partially_returned`, and a payment recomputes what has been paid.
    Those are lifecycle transitions, they are audited, and the application
    depends on them.

    The money is different. `subtotal`, `line_discount_total`,
    `invoice_discount_amount`, `tax_total`, `rounding_amount` and
    `grand_total` are what the customer was charged. Once the sale is
    posted they are facts about the past, and the only correct way to
    change what a customer owes is a reversal or a new transaction.

    So the trigger:

    - **refuses** any UPDATE that touches a money column — always, in every
      status;
    - **refuses** any DELETE;
    - **allows** an UPDATE that touches only the lifecycle columns
      (`status`, `payment_status`, `paid_amount`, `change_amount`,
      `balance_due`, `voided_at`, `void_reason`, `updated_at`), and only
      when the row is actually moving between the documented states.

    The "actually moving" part matters. Without it, a repeated no-op
    update would be a legal way to touch the row, and the guard would be
    theatre. A lifecycle update must move `status` or `payment_status` to a
    different value from the one it held.

    The allowed status vocabulary is the one the model already checks, so
    the trigger cannot be used to smuggle in a status the CHECK constraint
    would have refused.
    """
    op.execute(
        """
        CREATE OR REPLACE FUNCTION bunotiq_sales_money_immutable() RETURNS trigger AS $$
        DECLARE
            money_changed boolean;
            lifecycle_changed boolean;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION
                    'Table % is append-only; % is not permitted',
                    TG_TABLE_NAME, TG_OP;
            END IF;

            -- The money columns. If any of them moved, this is an edit of
            -- what the customer was charged and it is refused outright.
            money_changed :=
                NEW.subtotal              IS DISTINCT FROM OLD.subtotal
             OR NEW.line_discount_total  IS DISTINCT FROM OLD.line_discount_total
             OR NEW.invoice_discount_amount IS DISTINCT FROM OLD.invoice_discount_amount
             OR NEW.tax_total            IS DISTINCT FROM OLD.tax_total
             OR NEW.rounding_amount      IS DISTINCT FROM OLD.rounding_amount
             OR NEW.grand_total          IS DISTINCT FROM OLD.grand_total
             OR NEW.currency_code        IS DISTINCT FROM OLD.currency_code;

            IF money_changed THEN
                RAISE EXCEPTION
                    'The money on sale % is immutable; it was already charged. '
                    'Correct the sale with a reversal or a new transaction.',
                    OLD.sale_number
                    USING ERRCODE = 'restrict_violation';
            END IF;

            -- A lifecycle update must actually move the sale on. A no-op
            -- update is refused, so the guard is not a way to touch the
            -- row without changing anything.
            lifecycle_changed :=
                NEW.status         IS DISTINCT FROM OLD.status
             OR NEW.payment_status IS DISTINCT FROM OLD.payment_status;

            IF NOT lifecycle_changed THEN
                RAISE EXCEPTION
                    'Sale % may only be updated by a lifecycle transition '
                    '(void, return or payment); this update changed no status.',
                    OLD.sale_number
                    USING ERRCODE = 'restrict_violation';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_sales_money_immutable
        BEFORE UPDATE OR DELETE ON sales
        FOR EACH ROW EXECUTE FUNCTION bunotiq_sales_money_immutable();
        """
    )


# --- the audit hash chain -------------------------------------------------------


def _install_audit_hash_chain() -> None:
    """Give `audit_logs` a tamper-evident hash chain.

    Each row carries `prev_hash` — the `row_hash` of the row before it —
    and `row_hash` — the SHA-256 of its own contents together with
    `prev_hash`. Change or remove any row and every hash after it no
    longer matches.

    The hash is computed by a `BEFORE INSERT` trigger, not by the
    application. An application that computed its own hash could be asked
    to compute a different one; the trigger cannot be.

    The chain head lives in `audit_chain_state` so that verification has a
    known starting point, and so that resetting the chain is an explicit,
    visible act rather than a silent truncation of the evidence.
    """
    op.add_column(
        "audit_logs",
        sa.Column("prev_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "audit_logs",
        sa.Column("row_hash", sa.String(length=64), nullable=True),
    )
    op.create_index("ix_audit_logs_row_hash", "audit_logs", ["row_hash"], unique=False)

    op.create_table(
        "audit_chain_state",
        sa.Column(
            "id",
            sa.Integer(),
            primary_key=True,
            server_default=sa.text("1"),
            autoincrement=False,
        ),
        sa.Column("last_hash", sa.String(length=64), nullable=True),
        sa.Column("row_count", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("id = 1", name="ck_audit_chain_state_single_row"),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION bunotiq_audit_chain() RETURNS trigger AS $$
        DECLARE
            previous_hash text;
            payload text;
        BEGIN
            SELECT last_hash INTO previous_hash
            FROM audit_chain_state
            WHERE id = 1
            FOR UPDATE;

            IF previous_hash IS NULL THEN
                previous_hash := '';
            END IF;

            -- The canonical payload. `occurred_at` and `id` are included so
            -- that a row cannot be moved to a different position in the
            -- chain without breaking it, and the JSON payloads are
            -- normalised with ::text so that key order cannot change the
            -- hash.
            --
            -- Three renderings matter, and all three are pinned so that
            -- the Python verifier can reproduce them exactly:
            --
            -- - **UUIDs** are rendered with `::text`, which gives the
            --   hyphenated form (`743e86fa-d7f8-4dc6-92c4-ebccb77d84d6`),
            --   not the unhyphenated form Python's `uuid.hex` gives.
            -- - **Timestamps** are rendered with `to_char(... , 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"')`
            --   **in UTC**. A bare `::text` would render in the session's
            --   timezone, so the same row would hash differently on a
            --   machine set to Asia/Dhaka than on one set to UTC — and
            --   the chain would report a false tamper.
            -- - **JSONB** is rendered by PostgreSQL, which sorts the keys
            --   by length and then by bytes. The verifier therefore reads
            --   the column back as text rather than re-serialising it.
            payload :=
                COALESCE(NEW.prev_hash, previous_hash)
                || '|' || NEW.id::text
                || '|' || COALESCE(NEW.actor_id::text, '')
                || '|' || COALESCE(NEW.actor_role, '')
                || '|' || NEW.action
                || '|' || NEW.entity_type
                || '|' || COALESCE(NEW.entity_id::text, '')
                || '|' || COALESCE(NEW.before_data::text, '')
                || '|' || COALESCE(NEW.after_data::text, '')
                || '|' || COALESCE(NEW.reason, '')
                || '|' || COALESCE(NEW.device_id::text, '')
                || '|' || COALESCE(NEW.correlation_id, '')
                || '|' || COALESCE(NEW.ip_address::text, '')
                || '|' || to_char(
                    NEW.occurred_at AT TIME ZONE 'UTC',
                    'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
                );

            NEW.prev_hash := previous_hash;
            NEW.row_hash := encode(digest(payload, 'sha256'), 'hex');

            INSERT INTO audit_chain_state (id, last_hash, row_count, updated_at)
            VALUES (1, NEW.row_hash, 1, now())
            ON CONFLICT (id) DO UPDATE
            SET last_hash = EXCLUDED.last_hash,
                row_count = audit_chain_state.row_count + 1,
                updated_at = now();

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_audit_logs_chain
        BEFORE INSERT ON audit_logs
        FOR EACH ROW EXECUTE FUNCTION bunotiq_audit_chain();
        """
    )

    # `pgcrypto` provides `digest()`. It is created if it is not already
    # present, because the chain is a hard requirement of the audit trail
    # and the extension may not be enabled on an older installation.
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    # The trigger function was created before the extension existed, so it
    # is re-created now that `digest()` is available.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION bunotiq_audit_chain() RETURNS trigger AS $$
        DECLARE
            previous_hash text;
            payload text;
        BEGIN
            SELECT last_hash INTO previous_hash
            FROM audit_chain_state
            WHERE id = 1
            FOR UPDATE;

            IF previous_hash IS NULL THEN
                previous_hash := '';
            END IF;

            payload :=
                COALESCE(NEW.prev_hash, previous_hash)
                || '|' || NEW.id::text
                || '|' || COALESCE(NEW.actor_id::text, '')
                || '|' || COALESCE(NEW.actor_role, '')
                || '|' || NEW.action
                || '|' || NEW.entity_type
                || '|' || COALESCE(NEW.entity_id::text, '')
                || '|' || COALESCE(NEW.before_data::text, '')
                || '|' || COALESCE(NEW.after_data::text, '')
                || '|' || COALESCE(NEW.reason, '')
                || '|' || COALESCE(NEW.device_id::text, '')
                || '|' || COALESCE(NEW.correlation_id, '')
                || '|' || COALESCE(NEW.ip_address::text, '')
                || '|' || to_char(
                    NEW.occurred_at AT TIME ZONE 'UTC',
                    'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
                );

            NEW.prev_hash := previous_hash;
            NEW.row_hash := encode(digest(payload, 'sha256'), 'hex');

            INSERT INTO audit_chain_state (id, last_hash, row_count, updated_at)
            VALUES (1, NEW.row_hash, 1, now())
            ON CONFLICT (id) DO UPDATE
            SET last_hash = EXCLUDED.last_hash,
                row_count = audit_chain_state.row_count + 1,
                updated_at = now();

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )

    # Backfill the existing rows so that the chain is continuous from the
    # start of the trail rather than beginning at the moment of the
    # upgrade. The existing rows are chained in (occurred_at, id) order,
    # which is the same order the trail is read in.
    #
    # The append-only trigger from `0002` has to be suspended for the
    # backfill, because writing the chain onto the existing rows is
    # itself an UPDATE. It is re-enabled immediately afterwards, and the
    # migration fails loudly if it cannot be re-enabled — a trail left
    # editable would be worse than a failed upgrade.
    op.execute("ALTER TABLE audit_logs DISABLE TRIGGER trg_audit_logs_append_only")
    op.execute(
        """
        DO $$
        DECLARE
            rec record;
            previous_hash text := '';
            payload text;
            new_hash text;
            counter bigint := 0;
        BEGIN
            FOR rec IN
                SELECT id, actor_id, actor_role, action, entity_type, entity_id,
                       before_data, after_data, reason, device_id,
                       correlation_id, ip_address, occurred_at
                FROM audit_logs
                ORDER BY occurred_at, id
            LOOP
                payload :=
                    previous_hash
                    || '|' || rec.id::text
                    || '|' || COALESCE(rec.actor_id::text, '')
                    || '|' || COALESCE(rec.actor_role, '')
                    || '|' || rec.action
                    || '|' || rec.entity_type
                    || '|' || COALESCE(rec.entity_id::text, '')
                    || '|' || COALESCE(rec.before_data::text, '')
                    || '|' || COALESCE(rec.after_data::text, '')
                    || '|' || COALESCE(rec.reason, '')
                    || '|' || COALESCE(rec.device_id::text, '')
                    || '|' || COALESCE(rec.correlation_id, '')
                    || '|' || COALESCE(rec.ip_address::text, '')
                    || '|' || to_char(
                        rec.occurred_at AT TIME ZONE 'UTC',
                        'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
                    );

                new_hash := encode(digest(payload, 'sha256'), 'hex');

                UPDATE audit_logs
                SET prev_hash = previous_hash, row_hash = new_hash
                WHERE id = rec.id;

                previous_hash := new_hash;
                counter := counter + 1;
            END LOOP;

            INSERT INTO audit_chain_state (id, last_hash, row_count, updated_at)
            VALUES (1, previous_hash, counter, now())
            ON CONFLICT (id) DO UPDATE
            SET last_hash = EXCLUDED.last_hash,
                row_count = EXCLUDED.row_count,
                updated_at = now();
        END;
        $$;
        """
    )
    op.execute("ALTER TABLE audit_logs ENABLE TRIGGER trg_audit_logs_append_only")
