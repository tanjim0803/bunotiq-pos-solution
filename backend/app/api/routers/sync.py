"""The sync endpoints — the server's half of the offline protocol.

Three endpoints (api-contracts §13.5, §13.6, §13.7):

- `POST /sync/push` — the client sends its outbox.
- `GET /sync/pull` — the client asks for what changed since its cursor.
- `GET /sync/status` — where the device stands.

Plus `GET /sync/conflicts` — the operations that need a human decision,
because **a conflict is never auto-resolved** (spec §8).

Every route requires the **device credential header** as well as the
session cookie. A request from an unregistered, unapproved or revoked
device is refused at the door: `device.not_approved`, `device.revoked` or
`device.offline_not_enabled`. A revoked device is told to purge its local
cache, because its local cache holds data the server no longer trusts it
with.

Syncing also **binds the session to the device**. The first sync through
a terminal makes that session a session *of that terminal*, and it stays
bound. That is what lets a revocation kill the sessions on a stolen
terminal: without the binding, the stolen terminal's sessions were never
the device's sessions, and sweeping the device would have swept nothing.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, status

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import (
    CurrentDevice,
    CurrentUser,
    RequirePermission,
    bind_session_to_device,
    require_csrf,
)
from app.schemas.common import DataResponse
from app.schemas.sync import (
    SyncConflictSummary,
    SyncPullResponse,
    SyncPushRequest,
    SyncPushResponse,
    SyncStatusResponse,
)
from app.services import sync_service

router = APIRouter(prefix="/sync", tags=["sync"])

_push = RequirePermission("sync.push")
_pull = RequirePermission("sync.pull")
_view_conflicts = RequirePermission("sync.view_conflicts")

#: The permission a batch override needs (DEC-5). The offline sale goes
#: through the same batch selection as an online one, so it needs the same
#: right to name a batch.
BATCH_OVERRIDE_PERMISSION = "sales.batch.override"


def _require_idempotency_key(value: str | None) -> str:
    """The `Idempotency-Key` header, required on a push (api-contracts §1.6).

    The key identifies the **batch**, while each operation carries its own
    `idempotency_key` for the operation itself. The batch key is what
    makes a retried *push* idempotent; the operation keys are what make a
    retried *operation* idempotent.
    """
    if value is None or not value.strip():
        raise ApiError(
            "validation.failed",
            "The Idempotency-Key header is required.",
            params={"header": "Idempotency-Key"},
        )
    return value.strip()


@router.post(
    "/push",
    response_model=DataResponse[SyncPushResponse],
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[
        Depends(_push),
        Depends(bind_session_to_device),
        Depends(require_csrf),
    ],
    summary="Push pending offline operations",
)
async def push_operations(
    body: SyncPushRequest,
    session: SessionDep,
    user: CurrentUser,
    device: CurrentDevice,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    _: Annotated[None, Depends(require_csrf)] = None,
) -> dict[str, Any]:
    """Apply a batch of pending operations.

    The batch arrives **in creation order**, and each operation is
    processed in **its own transaction** — one failure does not block the
    batch.

    The answer is `202`: the operations have been received and each one
    carries its own outcome.

    The push is a **write** on a cookie-authenticated route, so it needs
    the double-submit CSRF token like every other write. The device
    credential raises the bar further, but it is not a substitute: the
    device key is a bearer credential that travels with every request
    from that terminal, and the CSRF token is what proves the *browser*
    meant to make the call.
    """
    _require_idempotency_key(idempotency_key)

    result = await sync_service.push_operations(
        session,
        device=device,
        operations=body.operations,
        actor_id=user.staff_member_id,
        may_override=user.has_permission(BATCH_OVERRIDE_PERMISSION),
    )

    return {"data": result.model_dump(mode="json")}


@router.get(
    "/pull",
    response_model=DataResponse[SyncPullResponse],
    dependencies=[Depends(_pull), Depends(bind_session_to_device)],
    summary="Pull the changes since a cursor",
)
async def pull_changes(
    session: SessionDep,
    user: CurrentUser,
    device: CurrentDevice,
    resource_type: Annotated[str, Query(min_length=1, max_length=40)],
    cursor: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    """The changes to one resource type since the client's cursor.

    The client records the returned `next_cursor` **only after a
    successful apply**. If the apply fails, the cursor stays where it was
    and the next pull re-delivers the same changes.
    """
    result = await sync_service.pull_changes(
        session,
        device=device,
        resource_type=resource_type,
        cursor=cursor,
        staff_member_id=user.staff_member_id,
    )
    return {"data": result.model_dump(mode="json")}


@router.get(
    "/status",
    response_model=DataResponse[SyncStatusResponse],
    dependencies=[Depends(_pull), Depends(bind_session_to_device)],
    summary="The device's sync state",
)
async def sync_status(
    session: SessionDep,
    user: CurrentUser,
    device: CurrentDevice,
) -> dict[str, Any]:
    """Where the device stands: its cursors, its counts and its last sync.

    The counts are the **server's** view of what it has received. The
    client's own outbox is its own truth.

    The status is the calling device's **own** state — its cursors, its
    received counts, its last sync — so it needs the same right as a
    pull: a staff member who may not sync has no business asking what
    the sync is doing.
    """
    result = await sync_service.get_status(session, device=device)

    # The session-to-device binding is flushed by the dependency, and
    # this route does no work of its own — so nothing else would commit
    # it. Without this the binding would be discarded when the session
    # closed, and the binding is what makes a revocation reach the
    # sessions on a stolen terminal.
    await session.commit()

    return {"data": result.model_dump(mode="json")}


@router.get(
    "/conflicts",
    response_model=DataResponse[list[SyncConflictSummary]],
    dependencies=[Depends(_view_conflicts)],
    summary="The operations that need a human decision",
)
async def list_conflicts(
    session: SessionDep,
    user: CurrentUser,
    device_id: Annotated[uuid.UUID | None, Query()] = None,
) -> dict[str, Any]:
    """The rejected and conflicted operations.

    A conflict is **never auto-resolved** — a manager decides. The list
    carries enough context for that decision: what the operation was, why
    it was refused, and when it was received.
    """
    conflicts = await sync_service.list_conflicts(session, device_id=device_id)
    return {"data": conflicts}
