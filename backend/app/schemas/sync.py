"""Sync request and response bodies.

The shape the offline client and the server agree on (api-contracts §13.5,
§13.6, §13.7 and §15).

**The client owns the operation's identity.** `operation_id` and
`idempotency_key` are client-generated UUIDs, created **before** the first
network attempt, and the idempotency key is **reused on every retry**. A
new key on a retry means a duplicate sale.

The payload is **immutable**. `payload_hash` lets the server detect a
retry whose payload was altered — that is a conflict, not a reprocessing.
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.sync_operations import (
    RESULT_ACCEPTED,
    RESULT_ALREADY_PROCESSED,
    RESULT_CONFLICT,
    RESULT_REJECTED,
)

# --- the push request --------------------------------------------------------


class SyncOperationInput(BaseModel):
    """One operation from the client's outbox.

    The client sends the operation's **intent** — which medicine, which
    quantity, which unit, which tender — and never a price. The server is
    the sole authority on price, discount, tax and totals, so a client-sent
    price is ignored rather than compared (spec §5.5).
    """

    operation_id: uuid.UUID
    operation_type: str = Field(..., max_length=40)
    schema_version: int = Field(default=1, ge=1)
    client_created_at: datetime
    idempotency_key: str = Field(..., min_length=1, max_length=128)
    payload_hash: str = Field(..., min_length=1, max_length=128)
    payload: dict[str, Any] = Field(default_factory=dict)


class SyncPushRequest(BaseModel):
    """A batch of pending operations, **in creation order**.

    The order matters: a sale must not overtake the customer record it
    depends on.
    """

    operations: list[SyncOperationInput] = Field(default_factory=list, max_length=100)


# --- the push response -------------------------------------------------------


class SyncServerReference(BaseModel):
    """What the server minted for the operation.

    For a sale this carries the `sale_id` and the final `sale_number` — the
    invoice number the client never minted. Before sync the client shows
    only its own `local_sale_id`; after sync it shows this (api-contracts
    §15.1).
    """

    entity_type: str
    entity_id: uuid.UUID | None = None
    sale_id: uuid.UUID | None = None
    sale_number: str | None = None
    local_sale_id: uuid.UUID | None = None


class SyncOperationResult(BaseModel):
    """The per-operation outcome.

    `result_status` is one of `accepted`, `already_processed`, `rejected`
    or `conflict` (api-contracts §13.5).
    """

    operation_id: uuid.UUID
    result_status: str
    server_reference: SyncServerReference | None = None
    error_code: str | None = None
    error_params: dict[str, Any] = Field(default_factory=dict)


class SyncPushResponse(BaseModel):
    """The push answer.

    The four counts are a convenience for the header indicator; the client
    marks an operation synced from its own `result_status`, never from the
    counts.
    """

    results: list[SyncOperationResult] = Field(default_factory=list)
    accepted: int = 0
    already_processed: int = 0
    rejected: int = 0
    conflict: int = 0


#: The four result statuses, in the order the contract lists them.
RESULT_STATUSES = (
    RESULT_ACCEPTED,
    RESULT_ALREADY_PROCESSED,
    RESULT_REJECTED,
    RESULT_CONFLICT,
)


# --- the pull request and response -------------------------------------------


class SyncPullResponse(BaseModel):
    """The changes since the client's cursor, per resource type.

    The client records `next_cursor` **only after a successful apply**. If
    the apply fails halfway, the cursor stays where it was and the next
    pull re-delivers the same changes — the safe direction to fail.
    """

    resource_type: str
    #: The highest version in this response. The client's new cursor.
    next_cursor: int
    #: The records that changed since the client's cursor.
    records: list[dict[str, Any]] = Field(default_factory=list)
    #: Whether more changes remain for this resource type.
    has_more: bool = False
    #: When the server produced this response.
    server_time: datetime


# --- the status response -----------------------------------------------------


class SyncCursorSummary(BaseModel):
    """One cursor — where the device is up to for one resource type."""

    resource_type: str
    last_version: int
    last_pulled_at: datetime | None = None


class SyncStatusResponse(BaseModel):
    """The device's sync state (api-contracts §13.7)."""

    device_id: uuid.UUID
    status: str
    is_offline_enabled: bool
    last_sync_at: datetime | None = None
    pending_operations: int = 0
    failed_operations: int = 0
    conflicted_operations: int = 0
    cursors: list[SyncCursorSummary] = Field(default_factory=list)


# --- the conflict list -------------------------------------------------------


class SyncConflictSummary(BaseModel):
    """One operation that needs a human decision (api-contracts §13.5).

    A conflict is **never auto-resolved**. This summary carries enough
    context for a manager to decide: what the operation was, why it was
    refused, and when it was received.
    """

    id: uuid.UUID
    device_id: uuid.UUID
    operation_id: uuid.UUID
    operation_type: str
    result_status: str
    error_code: str | None = None
    error_params: dict[str, Any] = Field(default_factory=dict)
    #: When the client created the operation — the business time.
    client_created_at: datetime
    #: When the server processed it.
    processed_at: datetime
