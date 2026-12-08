"""`notifications` and `notification_recipients` — the per-person inbox.

**Two tables, because an inbox is per person.** A notification is a
*fact* about the shop — a batch is expiring, a medicine has fallen to
its reorder level — and that fact is the same for everybody who needs
to know about it. So the fact is **one row** in `notifications`, and
each person who has to see it gets **one row** in
`notification_recipients`.

That shape is what makes the inbox *per person* rather than a global
list with a "seen" flag on it. Reading the inbox is a query on the
recipient table joined to the notification table, so a member can only
ever be shown what was addressed to them. There is no global read flag
that one person's reading would clear for everybody else.

**The content is append-only; the delivery state is not.** The
notification's `title`, `message_key`, `message_params` and its
references are a record of what the server said and when — a fact that
is never edited. The `read_at` and `dismissed_at` on the recipient row
are the **only** things that change, and they change because the person
acting changed them.

**The content is a catalogue key, not a display string.** `title` and
`message_key` name entries in the frontend's message catalogue, and
`message_params` carries their parameters. The server never sends an
English sentence for the screen to print (api-contracts §1.3), and the
frontend never invents a title for a notification whose key it does not
hold (F-111).

**`dedupe_key` is what stops the generator repeating itself.** The
generator runs on a schedule, and the shop's state does not change
between two runs: a batch that was expiring yesterday is still expiring
today. Without a dedupe key the generator would raise the same alert
every night and the inbox would fill with copies of itself. The key is
a hash of *what* the notification is about and *when it applies*, and
it is unique among the rows that have one — so a condition that
reappears after it has been resolved raises a **new** notification,
while a condition that is still true does not.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

#: The kinds of notification the generator can raise.
TYPE_LOW_STOCK = "low_stock"
TYPE_EXPIRY = "expiry"
TYPE_SALE = "sale"
TYPE_PURCHASE = "purchase"
TYPE_SYSTEM = "system"

NOTIFICATION_TYPES = (
    TYPE_LOW_STOCK,
    TYPE_EXPIRY,
    TYPE_SALE,
    TYPE_PURCHASE,
    TYPE_SYSTEM,
)

#: The severities. `info` is a note, `warning` wants attention, and
#: `critical` is the thing that must not be missed.
SEVERITY_INFO = "info"
SEVERITY_WARNING = "warning"
SEVERITY_CRITICAL = "critical"

SEVERITIES = (SEVERITY_INFO, SEVERITY_WARNING, SEVERITY_CRITICAL)


class Notification(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """One raised notification — the content, and nothing else.

    The row is **append-only**. What it says, and the thing it is
    about, are a fact about the shop at the moment the generator ran,
    and they are never edited afterwards.
    """

    __tablename__ = "notifications"

    __table_args__ = (
        CheckConstraint(
            "notification_type IN ('low_stock','expiry','sale','purchase','system')",
            name="notification_type",
        ),
        CheckConstraint(
            "severity IN ('info','warning','critical')",
            name="severity",
        ),
        Index(
            "uq_notifications_one_dedupe_key",
            "dedupe_key",
            unique=True,
            postgresql_where=text("dedupe_key IS NOT NULL"),
        ),
        Index(
            "ix_notifications_notification_type_created_at",
            "notification_type",
            "created_at",
        ),
        Index("ix_notifications_severity", "severity"),
        Index(
            "ix_notifications_reference_type_reference_id",
            "reference_type",
            "reference_id",
        ),
        Index("ix_notifications_entity_id", "entity_id"),
    )

    #: What kind of thing this is. The table's `CHECK` is the closed set.
    notification_type: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=TYPE_SYSTEM
    )

    #: How urgent it is.
    severity: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=SEVERITY_INFO
    )

    #: A short title. **A catalogue key, not a display string.**
    title: Mapped[str] = mapped_column(String(200), nullable=False)

    #: The message-catalogue key the screen renders through (F-111).
    message_key: Mapped[str] = mapped_column(String(120), nullable=False)

    #: The parameters for that key.
    message_params: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default="{}"
    )

    #: What the notification is about — `batch`, `medicine`,
    #: `purchase_order`, `prescription`, and so on.
    reference_type: Mapped[str | None] = mapped_column(String(30), nullable=True)

    #: The row it is about.
    reference_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)

    #: The entity it names — a medicine, a batch.
    entity_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)

    #: What makes this notification *this* notification.
    #:
    #: The generator runs on a schedule and the shop's state does not
    #: change between two runs, so without this the same alert would be
    #: raised again every night. The key is unique among the rows that
    #: have one, so a condition that has been resolved and comes back
    #: raises a **new** notification rather than reviving the old one.
    dedupe_key: Mapped[str | None] = mapped_column(String(200), nullable=True)

    #: Whether a member may dismiss it. A critical stock-out may not be
    #: dismissable — the shelf is still empty.
    is_dismissible: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )

    #: When the notification stops applying. Null means it does not.
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class NotificationRecipient(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """One person's copy of a notification, and what they have done with it.

    The row is **mutable**, and it is the only mutable part of the
    inbox. `read_at` and `dismissed_at` are set by the member who
    owns the row, and by nothing else.
    """

    __tablename__ = "notification_recipients"

    __table_args__ = (
        Index(
            "uq_notification_recipients_one_per_staff",
            "notification_id",
            "staff_member_id",
            unique=True,
        ),
        Index("ix_notification_recipients_staff_member_id", "staff_member_id"),
    )

    notification_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("notifications.id", ondelete="CASCADE"), nullable=False
    )
    staff_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=False
    )

    #: When it was delivered. Set when the recipient row is written.
    delivered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    #: When it was read. **Null means unread.**
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    #: When it was dismissed. A dismissed notification is out of the
    #: inbox, but the record of it stays.
    dismissed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
