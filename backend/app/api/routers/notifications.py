"""The notification endpoints — the per-person inbox.

These are the endpoints the contract specifies in §11.2-§11.4 and the
frontend had no endpoint to call.

**One permission, and it is the catalogue's key.**
`notifications.view` — the right to read **your own** inbox. The
notifications group holds two keys: `notifications.view` (read your
own inbox, mark things read or dismissed) and `notifications.manage`
(configure notifications and their recipients, for the
Administrator). Reading your own alerts is not an administrative act —
it is part of doing the job — so every system role holds `notifications.view`
and only the Administrator holds `notifications.manage`.

**The inbox is per person, and that is not a filter applied afterwards.**
The query *starts* at `notification_recipients` and is bounded by the
caller's own id, so a member can only ever be shown what was addressed
to them. The read and the dismiss write to **their own** recipient
row — a notification addressed to somebody else is not found, and the
caller is told it does not exist.

**The preferences are the column that already exists.**
`staff_members.notification_preferences` is read and written by these
endpoints. No second table holds the same fact. The endpoint takes no
member id, so there is nothing for a caller to aim the write at
somebody else's row: the row written is the one the session belongs to,
always.

**The preferences endpoint needs only a session.** Every member has
preferences — the column is `NOT NULL` with a `{}` default — so
reading and writing your own preferences is not an administrative act
and is not gated on `notifications.manage`. A member who cannot see the
notifications list can still turn off the alerts they do not want.

**Every write needs the CSRF token.** Every mutation in this codebase
is double-submit checked.

**The transaction boundary belongs to the router.** The services flush;
the router commits.
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission, require_csrf
from app.schemas.common import ListResponse, build_page_meta
from app.schemas.notifications import (
    NotificationItem,
    NotificationPreferencesResponse,
    NotificationPreferencesUpdate,
)
from app.services import notification_service

router = APIRouter(tags=["notifications"])

#: The right to read and act on your own inbox.
_view_notifications = RequirePermission("notifications.view")


@router.get(
    "/notifications",
    response_model=ListResponse[NotificationItem],
    dependencies=[Depends(_view_notifications)],
    summary="The caller's notifications",
)
async def list_notifications(
    session: SessionDep,
    user: CurrentUser,
    unread_only: Annotated[bool, Query()] = False,
    type: Annotated[
        Literal["low_stock", "expiry", "sale", "purchase", "system"] | None,
        Query(),
    ] = None,
    severity: Annotated[Literal["info", "warning", "critical"] | None, Query()] = None,
    include_dismissed: Annotated[bool, Query()] = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ListResponse[NotificationItem]:
    """The caller's own notifications, newest first.

    **A dismissed notification is out of the inbox by default.** It is
    not deleted — the recipient row keeps its `dismissed_at` — so the
    record that the member was told, and dealt with it, survives.

    The filters are the **server's** filters. `unread_only`, `type` and
    `severity` narrow the query the server runs, not the rows it has
    already sent, so a page of twenty-five that says there are more
    behind it is telling the truth.
    """
    items, total = await notification_service.list_inbox(
        session,
        user.staff_member_id,
        unread_only=unread_only,
        notification_type=type,
        severity=severity,
        include_dismissed=include_dismissed,
        page=page,
        page_size=page_size,
    )

    return ListResponse[NotificationItem](
        data=[NotificationItem.model_validate(item.as_dict()) for item in items],
        meta=build_page_meta(page, page_size, total),
    )


@router.get(
    "/notifications/unread-count",
    response_model=dict[str, int],
    dependencies=[Depends(_view_notifications)],
    summary="How many notifications the caller has not read",
)
async def get_unread_count(
    session: SessionDep,
    user: CurrentUser,
) -> dict[str, int]:
    """The number of unread notifications.

    **Dismissed ones do not count.** A notification the member has
    dismissed is one they have dealt with; counting it as unread would
    keep the bell badge lit for something they have already answered.
    """
    count = await notification_service.unread_count(session, user.staff_member_id)
    return {"unread_count": count}


@router.post(
    "/notifications/{notification_id}/read",
    dependencies=[Depends(_view_notifications), Depends(require_csrf)],
    summary="Mark one of the caller's notifications as read",
)
async def mark_notification_read(
    notification_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> dict[str, str]:
    """Mark the caller's own notification as read.

    **Reading it twice is not an error.** The second call finds
    `read_at` already set and leaves it — the timestamp of the first
    reading is the fact, and overwriting it would lose it.
    """
    recipient = await notification_service.mark_read(
        session, user.staff_member_id, notification_id
    )
    if recipient is None:
        raise ApiError(
            "notification.not_found",
            "The notification was not found.",
            params={"notification_id": str(notification_id)},
        )

    await session.commit()
    return {"status": "read"}


@router.post(
    "/notifications/{notification_id}/dismiss",
    dependencies=[Depends(_view_notifications), Depends(require_csrf)],
    summary="Dismiss one of the caller's notifications",
)
async def dismiss_notification(
    notification_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> dict[str, str]:
    """Dismiss the caller's own notification.

    **Dismissing also reads it.** A member who has dismissed a
    notification has dealt with it, and leaving `read_at` null would
    leave the bell badge lit for something they have answered.
    """
    recipient = await notification_service.dismiss(
        session, user.staff_member_id, notification_id
    )
    if recipient is None:
        raise ApiError(
            "notification.not_found",
            "The notification was not found.",
            params={"notification_id": str(notification_id)},
        )

    await session.commit()
    return {"status": "dismissed"}


@router.get(
    "/notifications/preferences",
    response_model=NotificationPreferencesResponse,
    summary="The caller's own notification preferences",
)
async def get_notification_preferences(
    session: SessionDep,
    user: CurrentUser,
) -> NotificationPreferencesResponse:
    """The caller's own preferences.

    **No permission beyond a session.** Every member has preferences —
    the column is `NOT NULL` with a `{}` default — so reading your own
    is not an administrative act.

    The answer carries **every key in the closed set**, whatever the
    column happens to hold, so the screen's toggles always have a value
    to show.
    """
    preferences = await notification_service.get_preferences(
        session, user.staff_member_id
    )
    return NotificationPreferencesResponse(preferences=preferences)


@router.patch(
    "/notifications/preferences",
    response_model=NotificationPreferencesResponse,
    dependencies=[Depends(require_csrf)],
    summary="Change the caller's own notification preferences",
)
async def update_notification_preferences(
    payload: NotificationPreferencesUpdate,
    session: SessionDep,
    user: CurrentUser,
) -> NotificationPreferencesResponse:
    """Change the caller's own preferences.

    **Only the calling member's row is written.** The endpoint takes no
    member id, so there is nothing for a caller to aim the write at
    somebody else's row — the row written is the one the session
    belongs to, always.

    **An unknown key is refused** with `422 validation.failed`, rather
    than being stored and never read. A setting that silently does
    nothing is worse than one that is refused.
    """
    try:
        preferences = notification_service.validate_preferences(payload.preferences)
    except notification_service.NotificationPreferencesError as exc:
        raise ApiError(
            "validation.failed",
            str(exc),
            params={"preferences": payload.preferences},
        ) from exc

    written = await notification_service.set_preferences(
        session, user.staff_member_id, preferences
    )
    await session.commit()

    return NotificationPreferencesResponse(preferences=written)
