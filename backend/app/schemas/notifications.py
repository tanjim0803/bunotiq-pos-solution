"""The notification response bodies.

**The content is a catalogue key, not a display string.** The server
sends `title` and `message_key` — names of entries in the frontend's
message catalogue — and `message_params` carrying their parameters. The
API never sends a sentence for the screen to print (api-contracts
§1.3), and the frontend never invents a title for a notification whose
key it does not hold (F-111).

**Every field is explicitly named.** A blanket "return the ORM object"
would put the dedupe key and the internal identifiers onto the wire,
and the dedupe key in particular is an implementation detail of the
generator rather than a fact about the alert.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class NotificationItem(BaseModel):
    """One notification, as the caller's inbox shows it."""

    id: str = Field(description="The notification's id.")
    notification_type: str = Field(description="What kind of alert this is.")
    severity: str = Field(description="How urgent it is.")
    title: str = Field(description="A catalogue key, not a display string.")
    message_key: str = Field(description="A catalogue key, not a display string.")
    message_params: dict[str, Any] = Field(
        default_factory=dict, description="The parameters for the message key."
    )
    reference_type: str | None = Field(
        default=None, description="What the notification is about."
    )
    reference_id: str | None = Field(default=None, description="The row it is about.")
    entity_type: str | None = Field(default=None, description="The entity it names.")
    entity_id: str | None = Field(default=None, description="The named entity.")
    is_dismissible: bool = Field(
        description="Whether the member may dismiss this notification."
    )
    expires_at: datetime | None = Field(
        default=None, description="When the notification stops applying."
    )
    created_at: datetime = Field(description="When it was raised.")
    delivered_at: datetime = Field(description="When it was delivered.")
    read_at: datetime | None = Field(
        default=None, description="When it was read. Null means unread."
    )
    dismissed_at: datetime | None = Field(
        default=None, description="When it was dismissed."
    )
    is_read: bool = Field(description="Whether the member has read it.")
    is_dismissed: bool = Field(description="Whether the member has dismissed it.")


class NotificationPreferencesResponse(BaseModel):
    """The member's own notification preferences.

    **Every key in the closed set is present**, whatever the column
    happens to hold — so the screen's toggles always have a value to
    show, and a member who has never visited the settings screen sees
    the same shape as one who has turned everything off.
    """

    preferences: dict[str, bool] = Field(
        description="One boolean per notification type."
    )


class NotificationPreferencesUpdate(BaseModel):
    """The body for changing the member's own preferences.

    **Unknown keys are refused.** A JSONB column has no shape of its
    own, so the shape is stated here and enforced at the edge. A key
    that is stored and never read is a setting that silently does
    nothing.

    **The body is a merge, not a replacement.** The keys it omits keep
    their stored value, so a client that sends one toggle does not
    silently clear the rest.
    """

    model_config = {"extra": "forbid"}

    preferences: dict[str, bool] = Field(
        description="One boolean per notification type. The closed set."
    )
