"""`sync_operations` — the server's record of processed outbox operations.

Every operation a client pushes is recorded here **before** it is applied,
whether it succeeded or not. The row is the server's deduplication point:
`operation_id` and `idempotency_key` are both unique, so a retried push
returns the **previous result** instead of applying the operation twice.

The table is **append-only** (data-dictionary §13.2). A row is written once,
with its result, and is never updated afterwards — an operation that has to
be corrected is a **new** operation, not an edit of this one.

Four result statuses, and they are not interchangeable:

- `accepted` — the operation was applied on this request.
- `already_processed` — it was applied on an earlier request. The stored
  `result_body` is returned again, unchanged.
- `rejected` — the operation was refused. The reason is in `error_code`.
- `conflict` — the operation's `payload_hash` differs from the stored one,
  so the client altered a payload after creating it. A conflict is **never
  auto-resolved**; it is routed to a manager.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

# The four result statuses (data-dictionary §13.2).
RESULT_ACCEPTED = "accepted"
RESULT_ALREADY_PROCESSED = "already_processed"
RESULT_REJECTED = "rejected"
RESULT_CONFLICT = "conflict"

RESULT_STATUSES = (
    RESULT_ACCEPTED,
    RESULT_ALREADY_PROCESSED,
    RESULT_REJECTED,
    RESULT_CONFLICT,
)

#: The operation types the server understands. An unrecognised type is
#: `sync.operation_unknown` — never a silent no-op.
OPERATION_SALE_CREATE = "sale.create"
OPERATION_CUSTOMER_UPSERT = "customer.upsert"
OPERATION_STOCK_SNAPSHOT = "stock.snapshot"

OPERATION_TYPES = (
    OPERATION_SALE_CREATE,
    OPERATION_CUSTOMER_UPSERT,
    OPERATION_STOCK_SNAPSHOT,
)


class SyncOperation(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "sync_operations"

    __table_args__ = (
        CheckConstraint(
            "result_status IN ('accepted','already_processed','rejected','conflict')",
            name="result_status",
        ),
        # The duplicate guard, as a **partial** unique index.
        #
        # A conflict is an **event about** an operation — the client
        # altered a payload after creating it. It is recorded as its own
        # row, because the table is append-only and a row's result is
        # never edited. So an operation may have **several** conflict
        # rows, but exactly **one** row for the outcome that actually
        # decided the operation's fate.
        Index(
            "uq_sync_operations_operation_id",
            "operation_id",
            unique=True,
            postgresql_where=text("result_status <> 'conflict'"),
        ),
        Index(
            "uq_sync_operations_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("result_status <> 'conflict'"),
        ),
        Index("ix_sync_operations_device_id_processed_at", "device_id", "processed_at"),
        Index("ix_sync_operations_result_status", "result_status"),
        Index("ix_sync_operations_operation_type", "operation_type"),
    )

    device_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("devices.id", ondelete="RESTRICT"), nullable=False
    )

    #: The client-generated operation id. Unique — the duplicate guard.
    operation_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)

    operation_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)

    schema_version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="1"
    )

    #: Generated once by the client and **reused on every retry**. A new key
    #: on a retry means a duplicate sale.
    idempotency_key: Mapped[str] = mapped_column(
        String(128), nullable=False, index=True
    )

    #: SHA-256 of the payload, as the client computed it. A retried
    #: operation whose hash differs is a **conflict**.
    payload_hash: Mapped[str] = mapped_column(String(128), nullable=False)

    #: The immutable payload, as received. Never edited.
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    result_status: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True, server_default=RESULT_REJECTED
    )

    #: The response returned to the client. A duplicate push returns this
    #: unchanged rather than reprocessing the operation.
    result_body: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_params: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    #: When the client created the operation. The business time of the sale,
    #: not the time the server happened to receive it.
    client_created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
