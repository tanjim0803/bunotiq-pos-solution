"""Device registration and approval request and response bodies.

The raw device key is returned **once**, in the response that registers
it. Only its hash is stored, so `device_key_hash` never appears in a
response body.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class DeviceRegisterRequest(BaseModel):
    """The body for registering a terminal."""

    device_name: str = Field(min_length=1, max_length=120)
    device_type: str = Field(default="pos", max_length=30)
    serial_number: str | None = Field(default=None, max_length=80)


class DeviceApprovalRequest(BaseModel):
    """The body for approving a terminal."""

    approved_by_note: str | None = Field(default=None, max_length=500)


class DeviceRevocationRequest(BaseModel):
    """The body for revoking a terminal."""

    reason: str | None = Field(default=None, max_length=500)


class DeviceBulkRevocationRequest(BaseModel):
    """The body for revoking several terminals at once.

    The reason is **required** here, unlike the single-device request. A
    bulk revocation kills several terminals at the same moment — a
    stolen till area, a shop being wound down — and the reason is the
    only record of why.
    """

    device_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=8, max_length=500)


class DeviceSummary(BaseModel):
    """A device as the devices list shows them."""

    id: uuid.UUID
    device_name: str
    device_type: str
    serial_number: str | None
    status: str
    is_offline_enabled: bool
    registered_by: uuid.UUID
    approved_by: uuid.UUID | None
    approved_at: datetime | None
    revoked_at: datetime | None
    revocation_reason: str | None
    last_seen_at: datetime | None
    created_at: datetime


class DeviceBulkRevocationResult(BaseModel):
    """What a bulk revocation did."""

    #: How many devices were newly revoked.
    revoked_count: int

    #: How many staff sessions were killed with them.
    sessions_revoked: int

    #: The devices that were revoked.
    devices: list[DeviceSummary]


class DeviceOfflineRequest(BaseModel):
    """The body for turning offline operation on or off."""

    is_offline_enabled: bool
    reason: str | None = Field(default=None, max_length=500)


class DeviceRegistered(DeviceSummary):
    """The registration response.

    `device_key` appears **here and nowhere else** — it is the only time
    the raw credential is available.
    """

    device_key: str


class DeviceKeyRotated(DeviceSummary):
    """The key-rotation response.

    `device_key` appears **here and nowhere else**, exactly as it does
    at registration. The old key is dead the moment this response is
    written.
    """

    device_key: str


DeviceBulkRevocationResult.model_rebuild()
