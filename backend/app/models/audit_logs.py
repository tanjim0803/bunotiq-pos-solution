"""`audit_logs` — the append-only audit trail.

Written for every financial, stock, prescription and permission action.

**Append-only at the application and the database level** (F-127): the
application never issues an UPDATE or a DELETE against this table, and a
PostgreSQL trigger raises if anything tries to. Evidence that cannot be
edited is evidence.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, String, Text, text
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class AuditLog(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "audit_logs"

    __table_args__ = (
        Index(
            "ix_audit_logs_actor_id_occurred_at", "actor_id", text("occurred_at DESC")
        ),
        Index(
            "ix_audit_logs_entity_type_entity_id_occurred_at",
            "entity_type",
            "entity_id",
            text("occurred_at DESC"),
        ),
        Index("ix_audit_logs_action_occurred_at", "action", text("occurred_at DESC")),
        Index("ix_audit_logs_occurred_at", "occurred_at"),
    )

    # Who acted. NULL for a system action.
    #
    # This is a **soft reference**, deliberately not a foreign key. The
    # table is append-only, and the FK's `ON DELETE SET NULL` would
    # implement a staff-member delete as an UPDATE on this table — which
    # the append-only trigger forbids, and which would rewrite evidence
    # besides. An audit row must survive its actor exactly as it was
    # written; the actor's role is captured alongside it for that reason.
    actor_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    # The role at the time of the action.
    actor_role: Mapped[str | None] = mapped_column(String(50))

    # The composite indexes above cover `action`, `entity_type` and
    # `entity_id`; a separate single-column index on each would be
    # redundant.
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)

    before_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    after_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    # The stated reason, e.g. for a batch override.
    reason: Mapped[str | None] = mapped_column(Text)

    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(Text)

    device_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)

    # Ties related log lines together.
    correlation_id: Mapped[str | None] = mapped_column(String(64), index=True)

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # --- the tamper-evident hash chain (Phase 8) -------------------------------
    #
    # The append-only trigger stops an UPDATE and a DELETE. It cannot stop
    # a TRUNCATE, a `DROP TRIGGER` by a superuser, or a row written with a
    # false story. The hash chain makes that tampering **detectable**.
    #
    # Each row carries the SHA-256 of its own contents together with the
    # previous row's hash. Change or remove any row and every hash after
    # it stops matching.
    #
    # The hash is computed by a database trigger, not by the application.
    # An application that computed its own hash could be asked to compute
    # a different one; the trigger cannot be.
    prev_hash: Mapped[str | None] = mapped_column(String(64))
    row_hash: Mapped[str | None] = mapped_column(String(64), index=True)
