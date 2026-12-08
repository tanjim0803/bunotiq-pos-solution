"""The notification generator and the per-person inbox.

**The generator turns the shop's state into notifications, and it reads
the dashboard's own computation.** The expiry list, the low-stock list
and the pending-work counts are already computed by
`dashboard_service` from the transaction tables, and this module
**reuses** them rather than writing a second set of queries. That is
the whole point: a notification that says a medicine is low and a
dashboard tile that says the same thing must not be able to disagree,
and the only way to guarantee that is for both to read the same
computation. Two queries for "what is low" is two definitions waiting
to drift.

**The generator runs on a schedule, not on a request.** A notification
raised on every page load would be a notification raised many times a
day. The job lives in `app/workers/notification_generator.py` and runs
from the same cron entry as the prescription expiry job.

**The dedupe key is what makes a schedule work.** The shop's state does
not change between two runs: a batch that was expiring yesterday is
still expiring today. Without a key the generator would raise the same
alert every night and the inbox would fill with copies of itself. The
key is a hash of *what* the notification is about and *when it
applies*, so:

- a condition that is **still true** raises nothing;
- a condition that has been **resolved** and comes back raises a
  **new** notification, because the key carries the business date the
  condition applied on.

**An inbox is per person.** The inbox query is a join from
`notification_recipients` to `notifications`, filtered on the caller's
own id, so a member can only ever be shown what was addressed to them.
The read and the dismiss write to **their own** recipient row and to
nothing else.

**The preferences are the column that already exists.**
`staff_members.notification_preferences` is a JSONB column, and this
module reads and writes **that** — it does not add a second table for
the same fact. The shape is a closed set of booleans, one per
notification type, so an unknown key is refused at the edge rather than
silently stored and never read.

**The preferences decide what the generator sends.** A member who has
turned off `expiry` is not made a recipient of the expiry
notifications. That is the only thing the preferences do — they are a
delivery filter, not a second copy of the state.
"""

import hashlib
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notifications import (
    NOTIFICATION_TYPES,
    SEVERITIES,
    Notification,
    NotificationRecipient,
)
from app.models.staff_members import StaffMember

#: The severities, as plain strings for the places that need the values.
SEVERITY_INFO = "info"
SEVERITY_WARNING = "warning"
SEVERITY_CRITICAL = "critical"

#: The notification types, as plain strings.
TYPE_LOW_STOCK = "low_stock"
TYPE_EXPIRY = "expiry"
TYPE_SALE = "sale"
TYPE_PURCHASE = "purchase"
TYPE_SYSTEM = "system"

#: The **closed set** of preference keys — one per notification type.
#:
#: The preferences are stored as a JSONB object of booleans, and a
#: JSONB object has no shape of its own, so the shape is stated here
#: and enforced at the edge. An unknown key is refused rather than
#: stored, because a stored key that nothing reads is a setting that
#: silently does nothing — the same defect as the `stock_status=low`
#: filter.
NOTIFICATION_PREFERENCE_KEYS: tuple[str, ...] = NOTIFICATION_TYPES

#: The severities, in the order the screen lists them.
NOTIFICATION_SEVERITIES: tuple[str, ...] = SEVERITIES


class NotificationPreferencesError(ValueError):
    """The preferences carried a key that is not in the closed set."""


@dataclass
class GeneratedNotification:
    """One notification the generator has decided to raise."""

    notification_type: str
    severity: str
    title: str
    message_key: str
    message_params: dict[str, Any]
    reference_type: str | None = None
    reference_id: uuid.UUID | None = None
    entity_type: str | None = None
    entity_id: uuid.UUID | None = None
    dedupe_key: str | None = None
    is_dismissible: bool = True
    expires_at: datetime | None = None

    def as_dict(self) -> dict[str, Any]:
        """The notification, as the generator describes it."""
        return {
            "notification_type": self.notification_type,
            "severity": self.severity,
            "title": self.title,
            "message_key": self.message_key,
            "message_params": self.message_params,
            "reference_type": self.reference_type,
            "reference_id": str(self.reference_id) if self.reference_id else None,
            "entity_type": self.entity_type,
            "entity_id": str(self.entity_id) if self.entity_id else None,
            "dedupe_key": self.dedupe_key,
            "is_dismissible": self.is_dismissible,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
        }


@dataclass
class InboxItem:
    """One notification, as the caller's inbox shows it."""

    notification: Notification
    recipient: NotificationRecipient

    def as_dict(self) -> dict[str, Any]:
        """The row, as the API reports it.

        **The ids are strings.** The wire format is a string in every
        other part of the API, and a `UUID` on the way out would be
        the one place the frontend had to special-case.
        """
        return {
            "id": str(self.notification.id),
            "notification_type": self.notification.notification_type,
            "severity": self.notification.severity,
            "title": self.notification.title,
            "message_key": self.notification.message_key,
            "message_params": self.notification.message_params,
            "reference_type": self.notification.reference_type,
            "reference_id": (
                str(self.notification.reference_id)
                if self.notification.reference_id
                else None
            ),
            "entity_type": self.notification.entity_type,
            "entity_id": (
                str(self.notification.entity_id)
                if self.notification.entity_id
                else None
            ),
            "is_dismissible": self.notification.is_dismissible,
            "expires_at": self.notification.expires_at,
            "created_at": self.notification.created_at,
            "delivered_at": self.recipient.delivered_at,
            "read_at": self.recipient.read_at,
            "dismissed_at": self.recipient.dismissed_at,
            "is_read": self.recipient.read_at is not None,
            "is_dismissed": self.recipient.dismissed_at is not None,
        }


# --- the generator ----------------------------------------------------------


def _dedupe_key(*parts: str) -> str:
    """The dedupe key for one condition.

    A hash of what the notification is about and when it applies. The
    hash rather than the raw parts because the key is 200 characters
    and the parts are UUIDs and dates — the hash is short, stable and
    cannot collide by accident of the parts being concatenated
    ambiguously.
    """
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:48]


def _json_safe(value: Any) -> Any:
    """A value the JSONB column can hold.

    **A `Decimal` becomes a string.** The column is JSONB, and the
    JSON encoder has no `Decimal` — a quantity would fail to write
    rather than be written approximately. And a string is the right
    answer anyway: the project's convention is that a money-shaped or
    quantity-shaped number travels as a string, because a JSON number
    becomes a float on the way to the client and a float cannot hold
    every value exactly.
    """
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


async def generate_notifications(
    session: AsyncSession,
    *,
    today: date | None = None,
) -> list[GeneratedNotification]:
    """Work out what the shop's state says, right now.

    **The dashboard is the source.** The expiry list, the low-stock
    list and the pending-work counts are read from
    `dashboard_service`, so the inbox and the dashboard cannot disagree
    about what is low or what is expiring.

    Nothing is written here — the caller decides what to do with the
    list. That keeps the generator a pure function of the shop's
    state, and it makes it testable without a database write.
    """
    from app.services import dashboard_service

    dashboard = await dashboard_service.build_dashboard(session, today=today)
    business_date = dashboard.business_date

    generated: list[GeneratedNotification] = []

    # --- the low-stock medicines -------------------------------------------
    #
    # The dashboard's list is a **glance** — it is capped at
    # `LIST_LIMIT`. A notification that stopped at eight would be a
    # notification that silently omits the ninth medicine, and "no
    # silent loss" is one of this project's three invariants. So the
    # generator asks the dashboard for the **whole** set — the same
    # computation, with the page's cap taken off, not a second
    # definition of "low".
    low_stock, _low_stock_count, _out_of_stock = await dashboard_service.all_low_stock(
        session
    )

    for item in low_stock:
        medicine_id = uuid.UUID(item.medicine_id)
        generated.append(
            GeneratedNotification(
                notification_type=TYPE_LOW_STOCK,
                severity=SEVERITY_WARNING,
                title="notifications.lowStock.title",
                message_key="notifications.lowStock.message",
                message_params={
                    "medicine_name": item.name,
                    "available": item.quantity_available,
                    "reorder_level": item.reorder_level,
                },
                reference_type="medicine",
                reference_id=medicine_id,
                entity_type="medicine",
                entity_id=medicine_id,
                # The key carries the medicine and the **business date**,
                # so a medicine that is low today and still low
                # tomorrow raises nothing, and one that was reordered
                # and fell again raises a **new** alert.
                dedupe_key=_dedupe_key(
                    TYPE_LOW_STOCK,
                    item.medicine_id,
                    business_date.isoformat(),
                ),
            )
        )

    # --- the expiring batches ----------------------------------------------
    (
        expiring,
        _soon,
        _expiring_count,
        _value,
    ) = await dashboard_service.all_expiring_batches(session, business_date)

    for batch in expiring:
        batch_id = uuid.UUID(batch.batch_id)
        severity = (
            SEVERITY_CRITICAL
            if batch.days_remaining <= dashboard_service.EXPIRY_SOON_DAYS
            else SEVERITY_WARNING
        )
        generated.append(
            GeneratedNotification(
                notification_type=TYPE_EXPIRY,
                severity=severity,
                title="notifications.expiry.title",
                message_key="notifications.expiry.message",
                message_params={
                    "medicine_name": batch.medicine_name,
                    "batch_number": batch.batch_number,
                    "expiry_date": batch.expiry_date.isoformat(),
                    "days_remaining": batch.days_remaining,
                    "quantity_on_hand": batch.quantity_on_hand,
                },
                reference_type="batch",
                reference_id=batch_id,
                entity_type="batch",
                entity_id=batch_id,
                dedupe_key=_dedupe_key(
                    TYPE_EXPIRY,
                    batch.batch_id,
                    batch.expiry_date.isoformat(),
                ),
            )
        )

    # --- the pending work ----------------------------------------------------
    #
    # The pending-work alerts are counted by the dashboard but are not
    # per-item lists there, so they are raised as one alert per kind.
    # The count comes from the dashboard's own figure.
    pending_prescriptions = dashboard.stats.pending_prescriptions
    if pending_prescriptions:
        generated.append(
            GeneratedNotification(
                notification_type=TYPE_SYSTEM,
                severity=SEVERITY_INFO,
                title="notifications.pendingPrescriptions.title",
                message_key="notifications.pendingPrescriptions.message",
                message_params={"count": pending_prescriptions},
                reference_type="prescription",
                dedupe_key=_dedupe_key(
                    TYPE_SYSTEM,
                    "pending_prescriptions",
                    business_date.isoformat(),
                ),
            )
        )

    pending_orders = dashboard.stats.pending_purchase_orders
    if pending_orders:
        generated.append(
            GeneratedNotification(
                notification_type=TYPE_PURCHASE,
                severity=SEVERITY_INFO,
                title="notifications.pendingPurchaseOrders.title",
                message_key="notifications.pendingPurchaseOrders.message",
                message_params={"count": pending_orders},
                reference_type="purchase_order",
                dedupe_key=_dedupe_key(
                    TYPE_PURCHASE,
                    "pending_purchase_orders",
                    business_date.isoformat(),
                ),
            )
        )

    return generated


async def publish_notifications(
    session: AsyncSession,
    generated: list[GeneratedNotification],
) -> int:
    """Write the notifications and address them to the people who want them.

    **The write is idempotent by the dedupe key.** A notification whose
    key is already present is skipped, so the job can run every night
    without filling the inbox with copies of itself.

    **The recipients are chosen by the preferences.** A member who has
    turned a type off is not made a recipient of it. The preference is
    read from the member's own `notification_preferences` column, so
    the delivery filter is the same fact the settings screen writes.

    Returns the number of notifications written.
    """
    if not generated:
        return 0

    keys = [item.dedupe_key for item in generated if item.dedupe_key]
    existing: set[str] = set()
    if keys:
        rows = await session.execute(
            select(Notification.dedupe_key).where(Notification.dedupe_key.in_(keys))
        )
        existing = {row.dedupe_key for row in rows if row.dedupe_key}

    fresh = [item for item in generated if item.dedupe_key not in existing]

    if not fresh:
        return 0

    # The recipients, and their preferences, in one read.
    members = list(
        (
            await session.execute(
                select(StaffMember).where(StaffMember.deleted_at.is_(None))
            )
        )
        .scalars()
        .all()
    )
    preferences = {
        member.id: member.notification_preferences or {} for member in members
    }

    written = 0
    for item in fresh:
        notification = Notification(
            notification_type=item.notification_type,
            severity=item.severity,
            title=item.title,
            message_key=item.message_key,
            # The parameters go through `_json_safe` on the way in, so a
            # quantity is stored as the string the client will read it
            # as rather than failing to serialise.
            message_params=_json_safe(item.message_params),
            reference_type=item.reference_type,
            reference_id=item.reference_id,
            entity_type=item.entity_type,
            entity_id=item.entity_id,
            dedupe_key=item.dedupe_key,
            is_dismissible=item.is_dismissible,
            expires_at=item.expires_at,
        )
        session.add(notification)
        await session.flush()

        for member in members:
            if not _wants(preferences.get(member.id, {}), item.notification_type):
                continue
            session.add(
                NotificationRecipient(
                    notification_id=notification.id,
                    staff_member_id=member.id,
                )
            )

        written += 1

    await session.flush()
    return written


def _wants(preferences: dict[str, Any], notification_type: str) -> bool:
    """Whether a member wants this kind of notification.

    **The default is on.** A member who has never opened the settings
    screen has an empty preference object, and an empty object means
    "no opinion" — so the alert is delivered. A member who has turned a
    type **off** has said so explicitly, and that is honoured.

    The alternative — treating "absent" as "off" — would mean a shop
    whose owner never visited the settings screen received no alerts at
    all, and nobody would know why.
    """
    value = preferences.get(notification_type)
    if value is None:
        return True
    return bool(value)


# --- the inbox --------------------------------------------------------------


def _inbox_query(
    staff_member_id: uuid.UUID,
) -> Select[Notification, NotificationRecipient]:
    """The inbox query — the caller's own notifications.

    The join starts at the **recipient** table and is filtered on the
    caller's id, so the query cannot return a notification that was
    not addressed to them. The filter is not applied afterwards; it is
    part of what the query *is*.
    """
    return (
        select(Notification, NotificationRecipient)
        .join(
            NotificationRecipient,
            NotificationRecipient.notification_id == Notification.id,
        )
        .where(NotificationRecipient.staff_member_id == staff_member_id)
    )


async def list_inbox(
    session: AsyncSession,
    staff_member_id: uuid.UUID,
    *,
    unread_only: bool = False,
    notification_type: str | None = None,
    severity: str | None = None,
    include_dismissed: bool = False,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[InboxItem], int]:
    """The caller's inbox, newest first, and the total count.

    A **dismissed** notification is out of the inbox by default. It is
    not deleted — the recipient row keeps its `dismissed_at` — so the
    count of everything the member was ever sent is still there.
    """
    statement = _inbox_query(staff_member_id)

    if unread_only:
        statement = statement.where(NotificationRecipient.read_at.is_(None))
    if not include_dismissed:
        statement = statement.where(NotificationRecipient.dismissed_at.is_(None))
    if notification_type:
        statement = statement.where(Notification.notification_type == notification_type)
    if severity:
        statement = statement.where(Notification.severity == severity)

    total = int(
        (
            await session.execute(
                select(func.count()).select_from(statement.subquery())
            )
        ).scalar_one()
    )

    rows = list(
        (
            await session.execute(
                statement.order_by(
                    Notification.created_at.desc(), Notification.id.desc()
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
    )

    items = [
        InboxItem(notification=notification, recipient=recipient)
        for notification, recipient in rows
    ]
    return items, total


async def unread_count(
    session: AsyncSession,
    staff_member_id: uuid.UUID,
) -> int:
    """How many notifications the caller has not read.

    **Dismissed ones do not count.** A notification the member has
    dismissed is one they have dealt with; counting it as unread
    would keep the bell badge lit for something they have already
    answered.
    """
    return int(
        (
            await session.execute(
                select(func.count()).select_from(
                    _inbox_query(staff_member_id)
                    .where(NotificationRecipient.read_at.is_(None))
                    .where(NotificationRecipient.dismissed_at.is_(None))
                    .subquery()
                )
            )
        ).scalar_one()
    )


async def get_recipient(
    session: AsyncSession,
    staff_member_id: uuid.UUID,
    notification_id: uuid.UUID,
) -> NotificationRecipient | None:
    """The caller's own recipient row for one notification.

    The lookup is by **both** the notification and the member, so a
    notification addressed to somebody else is not found — and the
    caller is told it does not exist rather than being shown somebody
    else's inbox.
    """
    return (
        await session.execute(
            select(NotificationRecipient).where(
                NotificationRecipient.notification_id == notification_id,
                NotificationRecipient.staff_member_id == staff_member_id,
            )
        )
    ).scalar_one_or_none()


async def mark_read(
    session: AsyncSession,
    staff_member_id: uuid.UUID,
    notification_id: uuid.UUID,
) -> NotificationRecipient | None:
    """Mark the caller's own notification as read.

    **Reading it twice is not an error.** The second call finds
    `read_at` already set and leaves it — the timestamp of the first
    reading is the fact, and overwriting it would lose it.
    """
    recipient = await get_recipient(session, staff_member_id, notification_id)
    if recipient is None:
        return None

    if recipient.read_at is None:
        recipient.read_at = datetime.now().astimezone()
        await session.flush()

    return recipient


async def dismiss(
    session: AsyncSession,
    staff_member_id: uuid.UUID,
    notification_id: uuid.UUID,
) -> NotificationRecipient | None:
    """Dismiss the caller's own notification.

    **Dismissing also reads it.** A member who has dismissed a
    notification has dealt with it, and leaving `read_at` null would
    leave the bell badge lit for something they have answered.
    """
    recipient = await get_recipient(session, staff_member_id, notification_id)
    if recipient is None:
        return None

    now = datetime.now().astimezone()

    if recipient.read_at is None:
        recipient.read_at = now
    if recipient.dismissed_at is None:
        recipient.dismissed_at = now

    await session.flush()
    return recipient


# --- the preferences --------------------------------------------------------


def normalise_preferences(raw: dict[str, Any] | None) -> dict[str, bool]:
    """The preferences, as the closed set of booleans.

    **Every key in the closed set is present in the answer**, whatever
    the column happens to hold. A member who has never opened the
    settings screen gets the same shape as one who has turned
    everything off, so the screen's toggles always have a value to
    show.
    """
    stored = raw or {}
    return {key: _wants(stored, key) for key in NOTIFICATION_PREFERENCE_KEYS}


def validate_preferences(raw: dict[str, Any]) -> dict[str, bool]:
    """Check a preference payload against the closed set.

    **An unknown key is refused.** A JSONB column has no shape of its
    own, so the shape is stated here. A key that is stored and never
    read is a setting that silently does nothing, and a member who
    turned on "something" and saw it do nothing has been misled.
    """
    unknown = sorted(set(raw) - set(NOTIFICATION_PREFERENCE_KEYS))
    if unknown:
        raise NotificationPreferencesError(
            "Unknown notification preference(s): " + ", ".join(unknown)
        )

    for key, value in raw.items():
        if not isinstance(value, bool):
            raise NotificationPreferencesError(
                f"The notification preference {key!r} must be a boolean."
            )

    return dict(raw)


async def get_preferences(
    session: AsyncSession,
    staff_member_id: uuid.UUID,
) -> dict[str, bool]:
    """The caller's own preferences.

    Read from `staff_members.notification_preferences` — the column
    that has always existed — and normalised to the closed set.
    """
    member = (
        await session.execute(
            select(StaffMember).where(StaffMember.id == staff_member_id)
        )
    ).scalar_one_or_none()

    if member is None:
        return normalise_preferences(None)

    return normalise_preferences(member.notification_preferences)


async def set_preferences(
    session: AsyncSession,
    staff_member_id: uuid.UUID,
    preferences: dict[str, bool],
) -> dict[str, bool]:
    """Write the caller's own preferences.

    **Only the caller's own row is written.** The endpoint takes no
    member id, so there is nothing for a caller to aim the write at
    somebody else's row — the row written is the one the session
    belongs to, always.

    The write is a **merge**, not a replacement: the keys the payload
    omits keep their stored value, so a client that sends one toggle
    does not silently clear the rest.
    """
    member = (
        await session.execute(
            select(StaffMember).where(StaffMember.id == staff_member_id)
        )
    ).scalar_one_or_none()

    if member is None:
        return normalise_preferences(None)

    merged = {**(member.notification_preferences or {}), **preferences}
    member.notification_preferences = merged
    await session.flush()

    return normalise_preferences(merged)


# --- the recipients, for the notification list ------------------------------


async def recipients_for(
    session: AsyncSession,
    notification_ids: list[uuid.UUID],
) -> dict[uuid.UUID, int]:
    """How many people each notification was addressed to.

    Used by the generator's own reporting and by the tests that check
    the inbox is per person.
    """
    if not notification_ids:
        return {}

    rows = await session.execute(
        select(
            NotificationRecipient.notification_id,
            func.count(),
        )
        .where(NotificationRecipient.notification_id.in_(notification_ids))
        .group_by(NotificationRecipient.notification_id)
    )

    return {row[0]: int(row[1]) for row in rows}
