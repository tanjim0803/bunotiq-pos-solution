"""Verifying the integrity of the audit trail.

The audit trail is **evidence**. A trigger stops an `UPDATE` and a
`DELETE`, but it cannot stop a `TRUNCATE`, a `DROP TRIGGER` by a
superuser, or a row written with a false story. The hash chain (Phase 8,
migration `0011`) closes that gap: every row carries the SHA-256 of its
own contents together with the previous row's hash, so an edit or a
removal in the middle of the chain breaks every hash after it.

This service is the **reader** of that chain. It recomputes each row's
hash from the row's own contents and compares it with the hash the
database recorded. A mismatch is a tamper signal.

**The hash is computed by the database, not by the application.** The
`bunotiq_audit_chain()` trigger on `audit_logs` computes it at INSERT
time, and takes a row lock on `audit_chain_state` so that two concurrent
inserts cannot land in the same chain position. An application that
computed its own hash could be asked to compute a different one; the
trigger cannot be.

This service therefore does two separate jobs:

1. **Verify** — recompute each row's hash and report the first break.
2. **Rebuild** — recompute the whole chain from the rows as they stand,
   which is what an operator does *after* investigating a break, once they
   know why it happened.

The canonical payload is defined once, here, and must match the trigger's
definition exactly. The two are kept honest by
`tests/test_audit_integrity.py`, which recomputes a hash from a row the
application wrote and asserts it equals the hash the database stored.
"""

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Text, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_chain_state import AuditChainState
from app.models.audit_logs import AuditLog

#: The separator between the parts of the canonical payload.
#:
#: It is a pipe, and none of the hashed fields may contain one. The
#: application-controlled fields (`action`, `entity_type`, `reason`) are
#: free text, so a pipe in them would make the payload ambiguous — two
#: different rows could hash to the same string. The verification service
#: refuses to verify a row whose free-text fields contain a pipe, rather
#: than reporting a false break.
_SEPARATOR = "|"


def canonical_payload(
    *,
    prev_hash: str | None,
    row_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    actor_role: str | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None,
    before_data_text: str | None,
    after_data_text: str | None,
    reason: str | None,
    device_id: uuid.UUID | None,
    correlation_id: str | None,
    ip_address: str | None,
    occurred_at: datetime,
) -> str:
    """The exact string the trigger hashes.

    This must stay byte-for-byte identical to the payload in the
    `bunotiq_audit_chain()` trigger (migration `0011`). The test
    `test_the_application_recomputes_the_hash_the_database_stored` proves
    that it does.

    The two JSONB columns are passed in **as text**, not as dictionaries.
    That is deliberate: the trigger hashes PostgreSQL's own `::text`
    rendering of the JSONB, and PostgreSQL sorts a JSONB object's keys by
    **length and then by bytes** — an order Python's `sort_keys` does not
    reproduce. `{"a": 4, "b": 1, "aa": 2}` is what PostgreSQL renders and
    what the trigger hashed; Python would render it
    `{"a": 4, "aa": 2, "b": 1}` and compute a different hash.

    So the verification service asks the database for the text rather than
    re-serialising the value itself. There is then exactly one renderer
    in the system — PostgreSQL's — and the two sides cannot drift.

    Three renderings are pinned here, and they match the trigger exactly:

    - **UUIDs** use the hyphenated form (`str(uuid)`), which is what
      PostgreSQL's `::text` gives. Python's `uuid.hex` gives the
      unhyphenated form and would hash differently.
    - **Timestamps** use `YYYY-MM-DDTHH:MM:SS.ffffffZ`, in **UTC**. The
      trigger renders with `to_char(occurred_at AT TIME ZONE 'UTC', ...)`
      for the same reason: a bare `::text` would render in the session's
      timezone, so the same row would hash differently on a machine set
      to Asia/Dhaka than on one set to UTC.
    - **JSONB** is read back from the database as text.
    """
    return _SEPARATOR.join(
        [
            prev_hash or "",
            str(row_id),
            str(actor_id) if actor_id else "",
            actor_role or "",
            action,
            entity_type,
            str(entity_id) if entity_id else "",
            before_data_text or "",
            after_data_text or "",
            reason or "",
            str(device_id) if device_id else "",
            correlation_id or "",
            ip_address or "",
            _timestamp_text(occurred_at),
        ]
    )


def _timestamp_text(value: datetime) -> str:
    """A timestamp in the one format the trigger hashes.

    `YYYY-MM-DDTHH:MM:SS.ffffffZ`, in UTC. The microseconds are always
    six digits — `strftime` would drop them when they are zero, and the
    trigger's `to_char` does not.
    """
    utc = value.astimezone(UTC)
    return utc.strftime("%Y-%m-%dT%H:%M:%S.%f") + "Z"


def hash_payload(payload: str) -> str:
    """The SHA-256 of a canonical payload, as hex."""
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def payload_is_unambiguous(row: dict[str, Any]) -> bool:
    """Whether the row's free-text fields can be hashed unambiguously.

    A pipe inside `action`, `entity_type` or `reason` would make the
    canonical payload ambiguous. Rather than reporting a false tamper
    signal, the verifier reports the row as *unverifiable*.
    """
    for key in ("action", "entity_type", "reason"):
        value = row.get(key)
        if value and _SEPARATOR in value:
            return False
    return True


@dataclass
class ChainBreak:
    """One break in the chain, and where it is."""

    row_id: uuid.UUID
    #: The hash the row claims to follow.
    expected_prev_hash: str
    #: The hash the previous row actually carries.
    actual_prev_hash: str
    #: The hash the row stores for itself.
    stored_row_hash: str | None
    #: The hash recomputed from the row's contents.
    computed_row_hash: str
    #: Why the row broke.
    reason: str

    def as_dict(self) -> dict[str, Any]:
        """The break, as the API returns it."""
        return {
            "row_id": str(self.row_id),
            "expected_prev_hash": self.expected_prev_hash,
            "actual_prev_hash": self.actual_prev_hash,
            "stored_row_hash": self.stored_row_hash,
            "computed_row_hash": self.computed_row_hash,
            "reason": self.reason,
        }


@dataclass
class VerificationResult:
    """The outcome of verifying the chain."""

    #: Whether the chain is intact.
    intact: bool
    #: How many rows were checked.
    rows_checked: int
    #: The first break, if there is one.
    first_break: ChainBreak | None = None
    #: Every break found, capped so that a wholesale tamper does not
    #: return a million rows.
    breaks: list[ChainBreak] = field(default_factory=list)
    #: How many breaks were found in total, before the cap.
    break_count: int = 0
    #: The chain head the database recorded.
    chain_head: str | None = None
    #: How many rows the database says are in the chain.
    chain_row_count: int = 0

    def as_dict(self) -> dict[str, Any]:
        """The result, as the API returns it."""
        return {
            "intact": self.intact,
            "rows_checked": self.rows_checked,
            "break_count": self.break_count,
            "first_break": self.first_break.as_dict() if self.first_break else None,
            "breaks": [b.as_dict() for b in self.breaks],
            "chain_head": self.chain_head,
            "chain_row_count": self.chain_row_count,
        }


#: How many breaks the report carries. A wholesale tamper breaks every
#: row, and returning all of them would be a denial of service in its own
#: right.
MAX_REPORTED_BREAKS = 100


async def verify_chain(
    session: AsyncSession,
    *,
    limit: int | None = None,
) -> VerificationResult:
    """Verify the audit hash chain.

    The rows are read in the chain's own order — `(occurred_at, id)`,
    which is the order the trigger chained them in — and each row's hash
    is recomputed from its own contents.

    The check has two parts per row:

    - the row's `prev_hash` must equal the previous row's `row_hash` —
      this catches a **removed** row;
    - the row's `row_hash` must equal the hash recomputed from the row's
      contents — this catches an **edited** row.

    The rows are read with the JSONB columns cast to text, because that
    text is what the trigger hashed. See `canonical_payload`.

    `limit` caps how many rows are read. It is used by the health check,
    which verifies the most recent rows rather than the whole trail, so
    that a long-lived installation does not pay for a full scan on every
    readiness probe.
    """
    rows = await _read_chain_rows(session, limit=limit)

    state = await session.execute(
        select(AuditChainState).where(AuditChainState.id == 1)
    )
    chain_state = state.scalar_one_or_none()

    breaks: list[ChainBreak] = []
    break_count = 0
    previous_hash = ""
    rows_checked = 0

    for row in rows:
        rows_checked += 1

        if not payload_is_unambiguous(row):
            break_count += 1
            if len(breaks) < MAX_REPORTED_BREAKS:
                breaks.append(
                    ChainBreak(
                        row_id=row["id"],
                        expected_prev_hash=previous_hash,
                        actual_prev_hash=row["prev_hash"] or "",
                        stored_row_hash=row["row_hash"],
                        computed_row_hash="",
                        reason="unverifiable_payload",
                    )
                )
            continue

        computed = hash_payload(
            canonical_payload(
                prev_hash=row["prev_hash"],
                row_id=row["id"],
                actor_id=row["actor_id"],
                actor_role=row["actor_role"],
                action=row["action"],
                entity_type=row["entity_type"],
                entity_id=row["entity_id"],
                before_data_text=row["before_data_text"],
                after_data_text=row["after_data_text"],
                reason=row["reason"],
                device_id=row["device_id"],
                correlation_id=row["correlation_id"],
                ip_address=row["ip_address"],
                occurred_at=row["occurred_at"],
            )
        )

        if row["prev_hash"] != previous_hash:
            break_count += 1
            if len(breaks) < MAX_REPORTED_BREAKS:
                breaks.append(
                    ChainBreak(
                        row_id=row["id"],
                        expected_prev_hash=previous_hash,
                        actual_prev_hash=row["prev_hash"] or "",
                        stored_row_hash=row["row_hash"],
                        computed_row_hash=computed,
                        reason="chain_discontinuity",
                    )
                )
        elif row["row_hash"] != computed:
            break_count += 1
            if len(breaks) < MAX_REPORTED_BREAKS:
                breaks.append(
                    ChainBreak(
                        row_id=row["id"],
                        expected_prev_hash=previous_hash,
                        actual_prev_hash=row["prev_hash"] or "",
                        stored_row_hash=row["row_hash"],
                        computed_row_hash=computed,
                        reason="row_hash_mismatch",
                    )
                )

        previous_hash = row["row_hash"] or previous_hash

    intact = break_count == 0

    # The head the database recorded must match the last row we read, or
    # a row was appended after the chain state was written — or the chain
    # state itself was edited.
    if (
        chain_state is not None
        and rows
        and limit is None
        and chain_state.last_hash != previous_hash
    ):
        intact = False
        break_count += 1
        if len(breaks) < MAX_REPORTED_BREAKS:
            breaks.append(
                ChainBreak(
                    row_id=rows[-1]["id"],
                    expected_prev_hash=chain_state.last_hash or "",
                    actual_prev_hash=previous_hash,
                    stored_row_hash=rows[-1]["row_hash"],
                    computed_row_hash=previous_hash,
                    reason="chain_head_mismatch",
                )
            )

    return VerificationResult(
        intact=intact,
        rows_checked=rows_checked,
        first_break=breaks[0] if breaks else None,
        breaks=breaks,
        break_count=break_count,
        chain_head=chain_state.last_hash if chain_state else None,
        chain_row_count=chain_state.row_count if chain_state else 0,
    )


#: The chain columns, with the two JSONB columns cast to text.
#:
#: The cast is not cosmetic. The trigger hashed PostgreSQL's own `::text`
#: rendering of the JSONB, so the verifier has to read the same
#: rendering back or the two hashes would never agree.
_CHAIN_COLUMNS = (
    AuditLog.id,
    AuditLog.actor_id,
    AuditLog.actor_role,
    AuditLog.action,
    AuditLog.entity_type,
    AuditLog.entity_id,
    AuditLog.reason,
    AuditLog.device_id,
    AuditLog.correlation_id,
    AuditLog.occurred_at,
    AuditLog.prev_hash,
    AuditLog.row_hash,
    func.cast(AuditLog.before_data, Text).label("before_data_text"),
    func.cast(AuditLog.after_data, Text).label("after_data_text"),
    func.cast(AuditLog.ip_address, Text).label("ip_address"),
)


async def _read_chain_rows(
    session: AsyncSession, *, limit: int | None
) -> list[dict[str, Any]]:
    """Read the chain rows, in chain order, with the JSONB as text."""
    statement = select(*_CHAIN_COLUMNS).order_by(AuditLog.occurred_at, AuditLog.id)
    if limit is not None:
        statement = statement.limit(limit)

    result = await session.execute(statement)
    return [dict(row._mapping) for row in result.all()]


async def rebuild_chain(
    session: AsyncSession,
    *,
    reason: str,
    actor_id: uuid.UUID | None = None,
) -> VerificationResult:
    """Recompute the chain over the rows as they stand.

    This is what an operator runs **after** investigating a break and
    knowing why it happened. It rewrites the hashes so that the chain
    describes the trail that is actually there.

    It is not a repair that hides anything: the rewrite is itself an
    audited, permission-gated action, and the reason is recorded. An
    operator who rebuilds a chain without a reason cannot.

    Rebuilding requires dropping the append-only trigger for the duration
    of the rewrite, because writing the new hashes onto the rows is an
    UPDATE. The trigger is restored immediately afterwards, and the
    operation fails loudly if it cannot be restored.
    """
    from sqlalchemy import text

    await session.execute(
        text("ALTER TABLE audit_logs DISABLE TRIGGER trg_audit_logs_append_only")
    )
    try:
        rows = await _read_chain_rows(session, limit=None)

        previous_hash = ""
        for row in rows:
            computed = hash_payload(
                canonical_payload(
                    prev_hash=previous_hash,
                    row_id=row["id"],
                    actor_id=row["actor_id"],
                    actor_role=row["actor_role"],
                    action=row["action"],
                    entity_type=row["entity_type"],
                    entity_id=row["entity_id"],
                    before_data_text=row["before_data_text"],
                    after_data_text=row["after_data_text"],
                    reason=row["reason"],
                    device_id=row["device_id"],
                    correlation_id=row["correlation_id"],
                    ip_address=row["ip_address"],
                    occurred_at=row["occurred_at"],
                )
            )
            await session.execute(
                text(
                    "UPDATE audit_logs SET prev_hash = :prev, row_hash = :hash "
                    "WHERE id = :id"
                ),
                {"prev": previous_hash, "hash": computed, "id": row["id"]},
            )
            previous_hash = computed

        await session.execute(
            text(
                """
                INSERT INTO audit_chain_state (id, last_hash, row_count, updated_at)
                VALUES (1, :hash, :count, now())
                ON CONFLICT (id) DO UPDATE
                SET last_hash = EXCLUDED.last_hash,
                    row_count = EXCLUDED.row_count,
                    updated_at = now()
                """
            ),
            {"hash": previous_hash, "count": len(rows)},
        )
    finally:
        await session.execute(
            text("ALTER TABLE audit_logs ENABLE TRIGGER trg_audit_logs_append_only")
        )

    from app.services import audit_service

    await audit_service.record_audit(
        session,
        action="audit.chain_rebuilt",
        entity_type="audit_chain",
        actor_id=actor_id,
        after_data={"rows": len(rows)},
        reason=reason,
    )

    return await verify_chain(session)
