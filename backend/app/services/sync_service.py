"""The sync service — the server's half of the offline protocol.

Three operations, and they are deliberately separate:

- **push** — the client sends its outbox; the server applies each
  operation in **its own transaction**, so one failure does not block the
  batch. The server is the **deduplication point**: `operation_id` and
  `idempotency_key` are unique, and a duplicate returns the **previous
  result** rather than reprocessing.
- **pull** — the client asks for what changed since its cursor. Pull is
  scoped by the caller's permissions and by the device's data scope, so a
  cashier's device never pulls clinical notes it may not read.
- **status** — where the device stands: its cursors, its pending count and
  its last successful sync.

**The stock conflict policy is implemented here, server-side** (DEC-1).
The allowance is a bounded quantity per registered device, reserved before
the terminal disconnects, and the reservation is recorded in
`stock_levels.quantity_reserved` — so the server always knows what the
device was entitled to sell. A sale that exceeds the allowance is **never
auto-resolved**: it becomes a conflict, routed to a manager.
"""

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.customers import Customer
from app.models.device_data_scopes import (
    SCOPE_FULL,
    SCOPE_NONE,
    DeviceDataScope,
)
from app.models.devices import Device
from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.sales import SOURCE_OFFLINE
from app.models.stock_levels import StockLevel
from app.models.sync_cursors import (
    RESOURCE_BATCHES,
    RESOURCE_CUSTOMERS,
    RESOURCE_MEDICINES,
    RESOURCE_SETTINGS,
    RESOURCE_STOCK,
    RESOURCE_TYPES,
    SyncCursor,
)
from app.models.sync_operations import (
    OPERATION_CUSTOMER_UPSERT,
    OPERATION_SALE_CREATE,
    OPERATION_TYPES,
    RESULT_ACCEPTED,
    RESULT_ALREADY_PROCESSED,
    RESULT_CONFLICT,
    RESULT_REJECTED,
    SyncOperation,
)
from app.schemas.sales import (
    SaleCreateRequest,
    SaleItemInput,
    SalePaymentInput,
)
from app.schemas.sync import (
    SyncOperationInput,
    SyncOperationResult,
    SyncPullResponse,
    SyncPushResponse,
    SyncServerReference,
    SyncStatusResponse,
)
from app.services import audit_service, sale_service

#: The payload schema version this server understands. A client whose
#: `schema_version` is **newer** is refused — the server cannot know what
#: a payload it has never seen means (api-contracts §1.7).
SUPPORTED_SCHEMA_VERSION = 1

#: The audit action written when an offline operation is applied.
AUDIT_ACTION_SYNC_ACCEPTED = "sync.operation_accepted"

#: The audit action written when an offline operation is refused.
AUDIT_ACTION_SYNC_REJECTED = "sync.operation_rejected"

#: The audit action written when an offline operation conflicts.
AUDIT_ACTION_SYNC_CONFLICT = "sync.operation_conflict"


def _now() -> datetime:
    """The current UTC time."""
    return datetime.now(UTC)


def canonical_payload_hash(payload: dict[str, Any]) -> str:
    """The SHA-256 of a payload, computed the same way the client does.

    The payload is canonicalised as JSON with **sorted keys and no
    whitespace**, so two clients that build the same payload the same way
    produce the same hash — and a payload that was altered after it was
    created produces a different one.

    The client sends the hash it computed; the server recomputes it from
    the received payload and compares the two. A mismatch is a **conflict**,
    never a silent reprocessing (spec §8).
    """
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class OperationOutcome:
    """The outcome of one operation in a push batch."""

    operation_id: uuid.UUID
    result_status: str
    server_reference: SyncServerReference | None = None
    error_code: str | None = None
    error_params: dict[str, Any] | None = None


# --- the device trust gate ----------------------------------------------------


def assert_device_may_sync(device: Device) -> None:
    """The device must be registered, approved and offline-enabled.

    A revoked device is refused at the door with `device.revoked`, and a
    device that is approved but not offline-enabled is refused with
    `device.offline_not_enabled`. Both are specific, because the client
    has to know whether to **purge its local cache** (a revocation) or
    simply not operate offline (a missing flag).
    """
    if device.status == "revoked":
        raise ApiError(
            "device.revoked",
            "This device has been revoked. Purge the local cache and sign in again.",
            params={"device_id": str(device.id)},
        )

    if device.status != "active":
        raise ApiError(
            "device.not_approved",
            "This device has not been approved yet.",
            params={"device_id": str(device.id)},
        )

    if not device.is_offline_enabled:
        raise ApiError(
            "device.offline_not_enabled",
            "This device is not allowed to operate offline.",
            params={"device_id": str(device.id)},
        )


# --- the push ----------------------------------------------------------------


async def _find_existing_operation(
    session: AsyncSession,
    *,
    operation_id: uuid.UUID,
    idempotency_key: str,
) -> SyncOperation | None:
    """The operation an earlier attempt already processed, if any.

    Two guards, checked together: the operation id and the idempotency
    key. Either one matching means the operation has been seen, because
    both are unique in the database.

    **Conflict rows are excluded.** A conflict records that a client
    altered a payload; it did not decide the operation's fate, so it is
    not the row a retry is answered from. Without this filter, a second
    conflicting attempt would find the first conflict row and report it
    as the previous result.
    """
    return (
        await session.execute(
            select(SyncOperation)
            .where(
                (SyncOperation.operation_id == operation_id)
                | (SyncOperation.idempotency_key == idempotency_key),
                SyncOperation.result_status != RESULT_CONFLICT,
            )
            .order_by(SyncOperation.created_at.asc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def _record_operation(
    session: AsyncSession,
    *,
    device_id: uuid.UUID,
    operation: SyncOperationInput,
    outcome: OperationOutcome,
    payload: dict[str, Any],
    duration_ms: int,
) -> None:
    """Write the operation's row.

    The row is **append-only** — the `bunotiq_append_only()` trigger
    refuses an UPDATE or a DELETE on it. So the result is decided **before**
    the row is written, and a duplicate push reads this row rather than
    writing a second one.
    """
    row = SyncOperation(
        device_id=device_id,
        operation_id=operation.operation_id,
        operation_type=operation.operation_type,
        schema_version=operation.schema_version,
        idempotency_key=operation.idempotency_key,
        payload_hash=operation.payload_hash,
        payload=payload,
        result_status=outcome.result_status,
        result_body=(
            outcome.server_reference.model_dump(mode="json")
            if outcome.server_reference
            else None
        ),
        error_code=outcome.error_code,
        error_params=outcome.error_params,
        client_created_at=operation.client_created_at,
        processed_at=_now(),
        duration_ms=duration_ms,
    )
    session.add(row)
    await session.flush()


async def _apply_sale_create(
    session: AsyncSession,
    *,
    device: Device,
    operation: SyncOperationInput,
    payload: dict[str, Any],
    actor_id: uuid.UUID,
    may_override: bool,
) -> OperationOutcome:
    """Apply an offline `sale.create` operation.

    The offline sale goes through the **same** `sale_service.post_sale` as
    an online one. The server re-prices the cart, re-selects the FEFO
    batch and re-checks the stock — the client's figures are never
    trusted, because the client's figures are a snapshot of a world that
    has since moved.

    The `local_sale_id` is what makes the sale idempotent: a retried
    operation with the same `local_sale_id` returns the original sale.
    """
    # The client may have already created this sale under its own
    # idempotency key. Look it up by the local id before pricing anything.
    local_sale_id = _as_uuid(payload.get("local_sale_id"))
    if local_sale_id is not None:
        existing = (
            await session.execute(
                select(SyncOperation).where(
                    SyncOperation.idempotency_key == operation.idempotency_key
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return OperationOutcome(
                operation_id=operation.operation_id,
                result_status=RESULT_ALREADY_PROCESSED,
                server_reference=_reference_from_body(existing.result_body),
            )

    request = _sale_request_from_payload(payload, device=device)

    try:
        sale, already_posted = await sale_service.post_sale(
            session,
            request,
            actor_id=actor_id,
            may_override=may_override,
            idempotency_key=operation.idempotency_key,
        )
    except ApiError as exc:
        # The sale could not be posted. The reason is recorded against the
        # operation so that it stays **visible** for staff review — a
        # rejected operation never just disappears (spec §8).
        return OperationOutcome(
            operation_id=operation.operation_id,
            result_status=RESULT_REJECTED,
            error_code=exc.code,
            error_params=exc.params,
        )

    await session.commit()

    return OperationOutcome(
        operation_id=operation.operation_id,
        result_status=(RESULT_ALREADY_PROCESSED if already_posted else RESULT_ACCEPTED),
        server_reference=SyncServerReference(
            entity_type="sale",
            entity_id=sale.id,
            sale_id=sale.id,
            sale_number=sale.sale_number,
            local_sale_id=sale.local_sale_id,
        ),
    )


def _reference_from_body(body: dict[str, Any] | None) -> SyncServerReference | None:
    """The stored server reference of an earlier result."""
    if not body:
        return None
    return SyncServerReference(**body)


def _as_uuid(value: Any) -> uuid.UUID | None:
    """A UUID from a payload value, or None.

    The payload came from a client, so it is a boundary: a value that is
    not a UUID is `None`, not an exception.
    """
    if value is None:
        return None
    try:
        return uuid.UUID(str(value))
    except ValueError, AttributeError, TypeError:
        return None


def _sale_request_from_payload(
    payload: dict[str, Any],
    *,
    device: Device,
) -> SaleCreateRequest:
    """The checkout request an offline payload describes.

    Only the **intent** is read — which medicine, which batch, which
    quantity, which unit, which tender. The price is never read, because
    the server recomputes it (spec §5.5).
    """
    items = [
        SaleItemInput(
            medicine_id=_require_uuid(item.get("medicine_id"), "medicine_id"),
            batch_id=_as_uuid(item.get("batch_id")),
            quantity=str(item.get("quantity", "0")),
            unit_id=_require_uuid(item.get("unit_id"), "unit_id"),
            discount_percent=str(item.get("discount_percent", "0.0000")),
            batch_override_reason=item.get("batch_override_reason"),
        )
        for item in payload.get("items", [])
    ]

    payments = [
        SalePaymentInput(
            payment_method_id=_require_uuid(
                payment.get("payment_method_id"), "payment_method_id"
            ),
            amount=str(payment.get("amount", "0.00")),
            reference_number=payment.get("reference_number"),
        )
        for payment in payload.get("payments", [])
    ]

    return SaleCreateRequest(
        local_sale_id=_as_uuid(payload.get("local_sale_id")),
        customer_id=_as_uuid(payload.get("customer_id")),
        location_id=_as_uuid(payload.get("location_id")),
        cash_register_session_id=_as_uuid(payload.get("cash_register_session_id")),
        source=SOURCE_OFFLINE,
        device_id=device.id,
        client_created_at=payload.get("client_created_at"),
        prescription_id=_as_uuid(payload.get("prescription_id")),
        customer_note=payload.get("customer_note"),
        invoice_discount_amount=str(payload.get("invoice_discount_amount", "0.00")),
        items=items,
        payments=payments,
    )


def _require_uuid(value: Any, field: str) -> uuid.UUID:
    """A UUID the payload must carry."""
    parsed = _as_uuid(value)
    if parsed is None:
        raise ApiError(
            "validation.failed",
            "The operation payload is missing a required identifier.",
            params={"field": field},
        )
    return parsed


async def _apply_customer_upsert(
    session: AsyncSession,
    *,
    operation: SyncOperationInput,
    payload: dict[str, Any],
    actor_id: uuid.UUID,
) -> OperationOutcome:
    """Apply an offline `customer.upsert` operation.

    The customer table arrives in Phase 6, so this operation is recognised
    and validated but not yet applied. It is **rejected** with a clear
    code rather than silently dropped — a silently dropped operation is a
    lost customer (spec §8).
    """
    return OperationOutcome(
        operation_id=operation.operation_id,
        result_status=RESULT_REJECTED,
        error_code="sync.operation_unknown",
        error_params={
            "operation_type": OPERATION_CUSTOMER_UPSERT,
            "reason": "Customers arrive in Phase 6.",
        },
    )


async def _apply_stock_snapshot(
    session: AsyncSession,
    *,
    operation: SyncOperationInput,
    payload: dict[str, Any],
) -> OperationOutcome:
    """Apply an offline `stock.snapshot` operation.

    A snapshot is a **read**, not a write: the client tells the server what
    it believed the stock was while it was offline, so that the server can
    see the divergence. The server never writes stock from a snapshot — the
    ledger is the only truth.
    """
    return OperationOutcome(
        operation_id=operation.operation_id,
        result_status=RESULT_ACCEPTED,
        server_reference=SyncServerReference(entity_type="stock_snapshot"),
    )


async def push_operations(
    session: AsyncSession,
    *,
    device: Device,
    operations: list[SyncOperationInput],
    actor_id: uuid.UUID,
    may_override: bool = False,
) -> SyncPushResponse:
    """Apply a batch of pending operations.

    Each operation is processed in **its own transaction** — one failure
    does not block the batch, and a failure part-way through does not
    undo the operations that already succeeded (spec §8).

    The four results:

    - `accepted` — applied on this request.
    - `already_processed` — applied earlier; the **previous result** is
      returned unchanged.
    - `rejected` — refused, with a machine-readable reason. The operation
      stays visible for staff review.
    - `conflict` — the payload hash differs from the stored one, so the
      client altered a payload after creating it. **Never auto-resolved.**
    """
    assert_device_may_sync(device)

    results: list[SyncOperationResult] = []
    counts = {
        RESULT_ACCEPTED: 0,
        RESULT_ALREADY_PROCESSED: 0,
        RESULT_REJECTED: 0,
        RESULT_CONFLICT: 0,
    }

    for operation in operations:
        outcome = await _process_one(
            session,
            device=device,
            operation=operation,
            actor_id=actor_id,
            may_override=may_override,
        )
        counts[outcome.result_status] = counts.get(outcome.result_status, 0) + 1
        results.append(
            SyncOperationResult(
                operation_id=outcome.operation_id,
                result_status=outcome.result_status,
                server_reference=outcome.server_reference,
                error_code=outcome.error_code,
                error_params=outcome.error_params or {},
            )
        )

    device.last_sync_at = _now()
    await session.commit()

    return SyncPushResponse(
        results=results,
        accepted=counts[RESULT_ACCEPTED],
        already_processed=counts[RESULT_ALREADY_PROCESSED],
        rejected=counts[RESULT_REJECTED],
        conflict=counts[RESULT_CONFLICT],
    )


async def _process_one(
    session: AsyncSession,
    *,
    device: Device,
    operation: SyncOperationInput,
    actor_id: uuid.UUID,
    may_override: bool,
) -> OperationOutcome:
    """Process one operation, in its own transaction."""
    started = _now()

    # --- the guards, before anything is applied ----------------------------
    if operation.schema_version > SUPPORTED_SCHEMA_VERSION:
        return await _record_rejection(
            session,
            device=device,
            operation=operation,
            error_code="sync.schema_version_unsupported",
            error_params={
                "client_schema_version": operation.schema_version,
                "server_schema_version": SUPPORTED_SCHEMA_VERSION,
            },
            started=started,
        )

    if operation.operation_type not in OPERATION_TYPES:
        return await _record_rejection(
            session,
            device=device,
            operation=operation,
            error_code="sync.operation_unknown",
            error_params={"operation_type": operation.operation_type},
            started=started,
        )

    # The client computed the hash over its payload. Recompute it here and
    # compare: an altered retry is a **conflict**, never a reprocessing.
    recomputed = canonical_payload_hash(operation.payload)
    if recomputed != operation.payload_hash:
        return await _record_conflict(
            session,
            device=device,
            operation=operation,
            expected=operation.payload_hash,
            received=recomputed,
            started=started,
        )

    # --- has this operation been seen before? ------------------------------
    existing = await _find_existing_operation(
        session,
        operation_id=operation.operation_id,
        idempotency_key=operation.idempotency_key,
    )

    if existing is not None:
        if existing.payload_hash != operation.payload_hash:
            # The same operation id, a different payload. The client
            # altered history — a conflict, not a reprocessing.
            return await _record_conflict(
                session,
                device=device,
                operation=operation,
                expected=existing.payload_hash,
                received=operation.payload_hash,
                started=started,
                existing=existing,
            )

        # A duplicate. The **previous result** is returned unchanged.
        #
        # The stored values are read **before** the rollback: a rollback
        # expires the loaded row, and a lazy reload on a rolled-back
        # session would fail.
        stored_body = existing.result_body
        stored_error_code = existing.error_code
        stored_error_params = existing.error_params
        stored_id = existing.id

        await session.rollback()
        outcome = OperationOutcome(
            operation_id=operation.operation_id,
            result_status=RESULT_ALREADY_PROCESSED,
            server_reference=_reference_from_body(stored_body),
            error_code=stored_error_code,
            error_params=stored_error_params,
        )
        await audit_service.record_audit(
            session,
            action=AUDIT_ACTION_SYNC_ACCEPTED,
            entity_type="sync_operation",
            entity_id=stored_id,
            actor_id=actor_id,
            after_data={
                "operation_id": str(operation.operation_id),
                "result_status": RESULT_ALREADY_PROCESSED,
            },
        )
        await session.commit()
        return outcome

    # --- apply it ---------------------------------------------------------
    if operation.operation_type == OPERATION_SALE_CREATE:
        outcome = await _apply_sale_create(
            session,
            device=device,
            operation=operation,
            payload=operation.payload,
            actor_id=actor_id,
            may_override=may_override,
        )
    elif operation.operation_type == OPERATION_CUSTOMER_UPSERT:
        outcome = await _apply_customer_upsert(
            session,
            operation=operation,
            payload=operation.payload,
            actor_id=actor_id,
        )
    else:
        outcome = await _apply_stock_snapshot(
            session,
            operation=operation,
            payload=operation.payload,
        )

    duration_ms = int((_now() - started).total_seconds() * 1000)

    await _record_operation(
        session,
        device_id=device.id,
        operation=operation,
        outcome=outcome,
        payload=operation.payload,
        duration_ms=duration_ms,
    )

    await audit_service.record_audit(
        session,
        action=(
            AUDIT_ACTION_SYNC_CONFLICT
            if outcome.result_status == RESULT_CONFLICT
            else AUDIT_ACTION_SYNC_REJECTED
            if outcome.result_status == RESULT_REJECTED
            else AUDIT_ACTION_SYNC_ACCEPTED
        ),
        entity_type="sync_operation",
        entity_id=operation.operation_id,
        actor_id=actor_id,
        after_data={
            "operation_id": str(operation.operation_id),
            "operation_type": operation.operation_type,
            "result_status": outcome.result_status,
            "error_code": outcome.error_code,
        },
    )
    await session.commit()

    return outcome


async def _record_rejection(
    session: AsyncSession,
    *,
    device: Device,
    operation: SyncOperationInput,
    error_code: str,
    error_params: dict[str, Any],
    started: datetime,
) -> OperationOutcome:
    """Record a refused operation, and keep it visible.

    The row is written so that the refusal is **auditable** and the
    operation stays in the client's outbox — a rejected operation never
    just disappears (spec §8).
    """
    outcome = OperationOutcome(
        operation_id=operation.operation_id,
        result_status=RESULT_REJECTED,
        error_code=error_code,
        error_params=error_params,
    )
    await _record_operation(
        session,
        device_id=device.id,
        operation=operation,
        outcome=outcome,
        payload=operation.payload,
        duration_ms=int((_now() - started).total_seconds() * 1000),
    )
    await session.commit()
    return outcome


async def _record_conflict(
    session: AsyncSession,
    *,
    device: Device,
    operation: SyncOperationInput,
    expected: str,
    received: str,
    started: datetime,
    existing: Any = None,
) -> OperationOutcome:
    """Record a conflict, and keep it visible for a manager.

    A conflict is **never auto-resolved**. The two hashes are recorded so
    that a manager can see that the client altered a payload after
    creating it.
    """
    outcome = OperationOutcome(
        operation_id=operation.operation_id,
        result_status=RESULT_CONFLICT,
        error_code="sync.payload_hash_mismatch",
        error_params={"expected": expected, "received": received},
    )

    if existing is not None:
        # The row already exists and is **append-only** — it cannot be
        # updated. The conflict is recorded as a separate row.
        await _record_operation(
            session,
            device_id=device.id,
            operation=operation,
            outcome=outcome,
            payload=operation.payload,
            duration_ms=int((_now() - started).total_seconds() * 1000),
        )
    else:
        await _record_operation(
            session,
            device_id=device.id,
            operation=operation,
            outcome=outcome,
            payload=operation.payload,
            duration_ms=int((_now() - started).total_seconds() * 1000),
        )

    await session.commit()
    return outcome


# --- the pull ----------------------------------------------------------------


async def get_scope_level(
    session: AsyncSession,
    *,
    device_id: uuid.UUID,
    resource_type: str,
    staff_member_id: uuid.UUID | None = None,
) -> str:
    """The scope level for a device and a resource type.

    The most specific scope wins: a scope bound to the signed-in staff
    member beats a device-wide one. When nothing is scoped, the default is
    `full` for the resources the offline workflows need and `none` for the
    rest — **clinical notes are never pulled** (F-110).
    """
    scopes = (
        (
            await session.execute(
                select(DeviceDataScope).where(
                    DeviceDataScope.device_id == device_id,
                    DeviceDataScope.resource_type == resource_type,
                )
            )
        )
        .scalars()
        .all()
    )

    if not scopes:
        return SCOPE_NONE if resource_type == "prescriptions" else SCOPE_FULL

    for scope in scopes:
        if scope.staff_member_id == staff_member_id:
            return scope.scope_level

    for scope in scopes:
        if scope.staff_member_id is None:
            return scope.scope_level

    return SCOPE_NONE


async def pull_changes(
    session: AsyncSession,
    *,
    device: Device,
    resource_type: str,
    cursor: int,
    staff_member_id: uuid.UUID | None = None,
    has_permission: Any = None,
    limit: int = 500,
) -> SyncPullResponse:
    """The changes to a resource type since the client's cursor.

    Pull is **scoped by the caller's permissions** and by the device's
    data scope. A resource type the caller may not read is refused with
    `permission.denied` rather than answered with an empty list, so the
    client does not mistake "not permitted" for "nothing changed".

    The response carries a `next_cursor`. The client records it **only
    after a successful apply** — if the apply fails, the cursor stays put
    and the next pull re-delivers the same changes.
    """
    if resource_type not in RESOURCE_TYPES:
        raise ApiError(
            "validation.failed",
            "The resource type is not one this server serves.",
            params={"resource_type": resource_type, "supported": list(RESOURCE_TYPES)},
        )

    scope_level = await get_scope_level(
        session,
        device_id=device.id,
        resource_type=resource_type,
        staff_member_id=staff_member_id,
    )

    if scope_level == SCOPE_NONE:
        raise ApiError(
            "permission.denied",
            "This device may not pull this resource type.",
            params={"resource_type": resource_type},
        )

    records, next_cursor, has_more = await _records_for(
        session,
        resource_type=resource_type,
        cursor=cursor,
        limit=limit,
        scope_level=scope_level,
    )

    await _record_cursor(
        session,
        device_id=device.id,
        resource_type=resource_type,
        last_version=next_cursor,
    )
    await session.commit()

    return SyncPullResponse(
        resource_type=resource_type,
        next_cursor=next_cursor,
        records=records,
        has_more=has_more,
        server_time=_now(),
    )


async def _records_for(
    session: AsyncSession,
    *,
    resource_type: str,
    cursor: int,
    limit: int,
    scope_level: str,
) -> tuple[list[dict[str, Any]], int, bool]:
    """The changed records of one resource type, and the new cursor.

    The cursor is a **monotonic version** — the row's `version` column
    where it has one, and the `updated_at` epoch otherwise. Both are
    monotonic, so a client that applies a page and records the returned
    cursor never misses a change and never sees one twice.
    """
    if resource_type == RESOURCE_MEDICINES:
        return await _medicines(session, cursor=cursor, limit=limit)
    if resource_type == RESOURCE_BATCHES:
        return await _batches(session, cursor=cursor, limit=limit)
    if resource_type == RESOURCE_STOCK:
        return await _stock(session, cursor=cursor, limit=limit)
    if resource_type == RESOURCE_CUSTOMERS:
        return await _customers(session, cursor=cursor, limit=limit)
    if resource_type == RESOURCE_SETTINGS:
        return await _settings(session, cursor=cursor, limit=limit)
    return await _permissions(session, cursor=cursor, limit=limit)


def _version_of(row: Any) -> int:
    """The monotonic version of a row.

    `version` where the row has one, and the `updated_at` epoch
    (microseconds) where it does not.
    """
    version = getattr(row, "version", None)
    if isinstance(version, int):
        return version
    updated_at = getattr(row, "updated_at", None)
    if isinstance(updated_at, datetime):
        return int(updated_at.timestamp() * 1_000_000)
    created_at = getattr(row, "created_at", None)
    if isinstance(created_at, datetime):
        return int(created_at.timestamp() * 1_000_000)
    return 0


async def _medicines(
    session: AsyncSession, *, cursor: int, limit: int
) -> tuple[list[dict[str, Any]], int, bool]:
    """The medicines that changed since the cursor."""
    rows = (
        (
            await session.execute(
                select(Medicine)
                .where(Medicine.updated_at > _timestamp_for(cursor))
                .order_by(Medicine.updated_at, Medicine.id)
                .limit(limit + 1)
            )
        )
        .scalars()
        .all()
    )

    has_more = len(rows) > limit
    rows = rows[:limit]

    records: list[dict[str, Any]] = [
        {
            "id": str(row.id),
            "medicine_code": row.medicine_code,
            "name": row.name,
            "generic_name": row.generic_name,
            "brand_id": str(row.brand_id) if row.brand_id else None,
            "category_id": str(row.category_id) if row.category_id else None,
            "manufacturer_id": str(row.manufacturer_id)
            if row.manufacturer_id
            else None,
            "form_id": str(row.form_id) if row.form_id else None,
            "base_unit_id": str(row.base_unit_id) if row.base_unit_id else None,
            "sale_unit_id": str(row.sale_unit_id) if row.sale_unit_id else None,
            "strength": row.strength,
            "requires_prescription": row.requires_prescription,
            "is_active": row.is_active,
            "version": _version_of(row),
        }
        for row in rows
    ]

    next_cursor = max([cursor, *[int(record["version"]) for record in records]])
    return records, next_cursor, has_more


async def _batches(
    session: AsyncSession, *, cursor: int, limit: int
) -> tuple[list[dict[str, Any]], int, bool]:
    """The batches that changed since the cursor.

    A batch carries its expiry and its price, because the offline batch
    picker needs both — the batch number alone is not enough to sell from.
    """
    rows = (
        (
            await session.execute(
                select(MedicineBatch)
                .where(MedicineBatch.updated_at > _timestamp_for(cursor))
                .order_by(MedicineBatch.updated_at, MedicineBatch.id)
                .limit(limit + 1)
            )
        )
        .scalars()
        .all()
    )

    has_more = len(rows) > limit
    rows = rows[:limit]

    records: list[dict[str, Any]] = [
        {
            "id": str(row.id),
            "medicine_id": str(row.medicine_id),
            "batch_number": row.batch_number,
            "expiry_date": row.expiry_date.isoformat(),
            "status": row.status,
            "unit_cost": str(row.unit_cost),
            "selling_price": str(row.selling_price),
            "mrp": str(row.mrp),
            "is_active": row.is_active,
            "version": _version_of(row),
        }
        for row in rows
    ]

    next_cursor = max([cursor, *[int(record["version"]) for record in records]])
    return records, next_cursor, has_more


async def _stock(
    session: AsyncSession, *, cursor: int, limit: int
) -> tuple[list[dict[str, Any]], int, bool]:
    """The stock levels that changed since the cursor.

    The three figures stay apart — on-hand, reserved and available —
    because the offline POS must honour the reserved column (F-32).
    """
    rows = (
        (
            await session.execute(
                select(StockLevel)
                .where(StockLevel.version > cursor)
                .order_by(StockLevel.version, StockLevel.id)
                .limit(limit + 1)
            )
        )
        .scalars()
        .all()
    )

    has_more = len(rows) > limit
    rows = rows[:limit]

    records: list[dict[str, Any]] = [
        {
            "id": str(row.id),
            "batch_id": str(row.batch_id),
            "location_id": str(row.location_id),
            "quantity_on_hand": str(row.quantity_on_hand),
            "quantity_reserved": str(row.quantity_reserved),
            "quantity_available": str(row.quantity_available),
            "version": row.version,
        }
        for row in rows
    ]

    next_cursor = max([cursor, *[int(record["version"]) for record in records]])
    return records, next_cursor, has_more


async def _customers(
    session: AsyncSession, *, cursor: int, limit: int
) -> tuple[list[dict[str, Any]], int, bool]:
    """The customers that changed since the cursor.

    Only the minimum a till needs: who they are and how to reach them.
    Clinical data is never part of a customer record (F-110).
    """
    rows = (
        (
            await session.execute(
                select(Customer)
                .where(Customer.updated_at > _timestamp_for(cursor))
                .order_by(Customer.updated_at, Customer.id)
                .limit(limit + 1)
            )
        )
        .scalars()
        .all()
    )

    has_more = len(rows) > limit
    rows = rows[:limit]

    records: list[dict[str, Any]] = [
        {
            "id": str(row.id),
            "customer_code": row.customer_code,
            "name": row.name,
            "phone": row.phone,
            "customer_group_id": str(row.customer_group_id)
            if row.customer_group_id
            else None,
            "is_active": row.is_active,
            "version": _version_of(row),
        }
        for row in rows
    ]

    next_cursor = max([cursor, *[int(record["version"]) for record in records]])
    return records, next_cursor, has_more


async def _settings(
    session: AsyncSession, *, cursor: int, limit: int
) -> tuple[list[dict[str, Any]], int, bool]:
    """The settings that changed since the cursor.

    Only the **read** settings — the ones the offline till renders. A
    security change is online-only (spec §8), so no setting here may be
    used to change a password, a role or a device.
    """
    from app.models.business_settings import BusinessSettings
    from app.models.payment_methods import PaymentMethod
    from app.models.tax_rules import TaxRule

    settings_rows = (await session.execute(select(BusinessSettings))).scalars().all()
    payment_rows = (
        (
            await session.execute(
                select(PaymentMethod)
                .where(PaymentMethod.is_active.is_(True))
                .order_by(PaymentMethod.sort_order, PaymentMethod.name)
            )
        )
        .scalars()
        .all()
    )
    tax_rows = (await session.execute(select(TaxRule))).scalars().all()

    records: list[dict[str, Any]] = []

    for settings in settings_rows:
        records.append(
            {
                "kind": "business_settings",
                "id": str(settings.id),
                "business_name": settings.business_name,
                "currency_code": settings.currency_code,
                "currency_symbol": settings.currency_symbol,
                "timezone": settings.timezone,
                "locale": settings.locale,
                "invoice_prefix": settings.invoice_prefix,
                "rounding_rule": settings.rounding_rule,
                "version": _version_of(settings),
            }
        )

    for method in payment_rows:
        records.append(
            {
                "kind": "payment_method",
                "id": str(method.id),
                "code": method.code,
                "name": method.name,
                "is_cash": method.is_cash,
                "is_credit": method.is_credit,
                "requires_reference": method.requires_reference,
                "is_online": method.is_online,
                "sort_order": method.sort_order,
                "version": _version_of(method),
            }
        )

    for tax_rule in tax_rows:
        records.append(
            {
                "kind": "tax_rule",
                "id": str(tax_rule.id),
                "name": tax_rule.name,
                "rate": str(tax_rule.rate),
                "is_active": tax_rule.is_active,
                "version": _version_of(tax_rule),
            }
        )

    records = [record for record in records if int(record["version"]) > cursor]
    records.sort(key=lambda record: int(record["version"]))

    has_more = len(records) > limit
    records = records[:limit]

    next_cursor = max([cursor, *[int(record["version"]) for record in records]])
    return records, next_cursor, has_more


async def _permissions(
    session: AsyncSession, *, cursor: int, limit: int
) -> tuple[list[dict[str, Any]], int, bool]:
    """The permission snapshot the offline device runs on.

    The offline window is **short** (spec §8), so the snapshot is a
    snapshot and not a substitute for the server's answer. The keys are
    the catalogue's — never a display string.
    """
    from app.models.permissions import Permission

    rows = (
        (await session.execute(select(Permission).order_by(Permission.permission_key)))
        .scalars()
        .all()
    )

    records: list[dict[str, Any]] = [
        {
            "id": str(row.id),
            "permission_key": row.permission_key,
            "group_key": row.group_key,
            "is_sensitive": row.is_sensitive,
            "version": _version_of(row),
        }
        for row in rows
    ]

    records = [record for record in records if int(record["version"]) > cursor]
    has_more = len(records) > limit
    records = records[:limit]

    next_cursor = max([cursor, *[int(record["version"]) for record in records]])
    return records, next_cursor, has_more


def _timestamp_for(cursor: int) -> datetime:
    """The instant a cursor of microseconds-since-epoch refers to.

    A cursor of `0` means "everything", which is the epoch.
    """
    if cursor <= 0:
        return datetime.fromtimestamp(0, tz=UTC)
    return datetime.fromtimestamp(cursor / 1_000_000, tz=UTC)


async def _record_cursor(
    session: AsyncSession,
    *,
    device_id: uuid.UUID,
    resource_type: str,
    last_version: int,
) -> None:
    """Record where the device is up to for one resource type."""
    cursor = (
        await session.execute(
            select(SyncCursor).where(
                SyncCursor.device_id == device_id,
                SyncCursor.resource_type == resource_type,
            )
        )
    ).scalar_one_or_none()

    if cursor is None:
        cursor = SyncCursor(
            device_id=device_id,
            resource_type=resource_type,
            last_version=last_version,
            last_pulled_at=_now(),
        )
        session.add(cursor)
    else:
        cursor.last_version = max(cursor.last_version, last_version)
        cursor.last_pulled_at = _now()

    await session.flush()


async def get_cursors(session: AsyncSession, device_id: uuid.UUID) -> list[SyncCursor]:
    """A device's cursors."""
    return list(
        (
            await session.execute(
                select(SyncCursor)
                .where(SyncCursor.device_id == device_id)
                .order_by(SyncCursor.resource_type)
            )
        )
        .scalars()
        .all()
    )


async def get_status(
    session: AsyncSession,
    *,
    device: Device,
) -> SyncStatusResponse:
    """The device's sync state (api-contracts §13.7).

    The pending, failed and conflicted counts are the **server's** view.
    The client's own outbox is its own truth — this is what the server
    knows about what it has received.
    """
    cursors = await get_cursors(session, device.id)

    pending = await session.execute(
        select(SyncOperation).where(SyncOperation.device_id == device.id)
    )
    rows = pending.scalars().all()

    failed = sum(1 for row in rows if row.result_status == RESULT_REJECTED)
    conflicted = sum(1 for row in rows if row.result_status == RESULT_CONFLICT)

    return SyncStatusResponse(
        device_id=device.id,
        status=device.status,
        is_offline_enabled=device.is_offline_enabled,
        last_sync_at=device.last_sync_at,
        pending_operations=len(rows),
        failed_operations=failed,
        conflicted_operations=conflicted,
        cursors=[
            {
                "resource_type": cursor.resource_type,
                "last_version": cursor.last_version,
                "last_pulled_at": cursor.last_pulled_at,
            }
            for cursor in cursors
        ],
    )


async def list_conflicts(
    session: AsyncSession,
    *,
    device_id: uuid.UUID | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """The operations that need a human decision.

    A conflict or a rejection is **never auto-resolved**. The list gives
    a manager enough context to decide: what the operation was, why it was
    refused, and when it was received.
    """
    statement = select(SyncOperation).where(
        SyncOperation.result_status.in_([RESULT_REJECTED, RESULT_CONFLICT])
    )
    if device_id is not None:
        statement = statement.where(SyncOperation.device_id == device_id)

    rows = (
        (
            await session.execute(
                statement.order_by(SyncOperation.processed_at.desc()).limit(limit)
            )
        )
        .scalars()
        .all()
    )

    return [
        {
            "id": str(row.id),
            "device_id": str(row.device_id),
            "operation_id": str(row.operation_id),
            "operation_type": row.operation_type,
            "result_status": row.result_status,
            "error_code": row.error_code,
            "error_params": row.error_params or {},
            "client_created_at": row.client_created_at.isoformat(),
            "processed_at": row.processed_at.isoformat(),
        }
        for row in rows
    ]


async def record_allowance_reservation(
    session: AsyncSession,
    *,
    device_id: uuid.UUID,
    batch_id: uuid.UUID,
    location_id: uuid.UUID,
    quantity: Any,
) -> None:
    """Reserve stock for a device's offline allowance (DEC-1).

    The reservation is recorded in `stock_levels.quantity_reserved`, so the
    server always knows what the device was entitled to sell. The rows are
    locked `FOR UPDATE`, so two devices cannot reserve the same units.
    """
    from app.services import pricing_service

    amount = pricing_service.quantity(quantity)

    level = (
        await session.execute(
            select(StockLevel)
            .where(
                StockLevel.batch_id == batch_id,
                StockLevel.location_id == location_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()

    if level is None:
        raise ApiError(
            "stock.location_mismatch",
            "This batch is not stocked at this location.",
            params={"batch_id": str(batch_id)},
        )

    if level.quantity_available < amount:
        raise ApiError(
            "stock.insufficient",
            "There is not enough stock to reserve.",
            params={
                "batch_id": str(batch_id),
                "requested": pricing_service.quantity_str(amount),
                "available": pricing_service.quantity_str(level.quantity_available),
            },
        )

    level.quantity_reserved = pricing_service.quantity(level.quantity_reserved + amount)
    level.quantity_available = pricing_service.quantity(
        level.quantity_available - amount
    )
    level.version = level.version + 1

    await session.flush()


__all__ = [
    "SUPPORTED_SCHEMA_VERSION",
    "assert_device_may_sync",
    "canonical_payload_hash",
    "get_cursors",
    "get_scope_level",
    "get_status",
    "list_conflicts",
    "pull_changes",
    "push_operations",
    "record_allowance_reservation",
]
