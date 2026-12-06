"""Device registration and approval.

A device is registered by a staff member and then **approved** by another
member holding `devices.approve`. Only an approved device may operate.

Device identity is a **hashed credential**, not a browser fingerprint —
fingerprints are spoofable and unstable across browser updates
(data-dictionary §13.1). The raw device key is returned exactly once, in
the response that registers it, and only its hash is stored.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import hash_secret, mint_token
from app.core.errors import ApiError
from app.models.devices import Device

# The device statuses (data-dictionary §13.1).
STATUS_PENDING = "pending"
STATUS_ACTIVE = "active"
STATUS_REVOKED = "revoked"

# The device types (data-dictionary §13.1).
DEVICE_TYPES = ("pos", "tablet", "printer", "other")


def _now() -> datetime:
    return datetime.now(UTC)


async def get_device(session: AsyncSession, device_id: uuid.UUID) -> Device | None:
    """One device by id."""
    result = await session.execute(select(Device).where(Device.id == device_id))
    return result.scalar_one_or_none()


async def get_device_by_key_hash(
    session: AsyncSession, device_key_hash: str
) -> Device | None:
    """One device by the hash of its credential."""
    result = await session.execute(
        select(Device).where(Device.device_key_hash == device_key_hash)
    )
    return result.scalar_one_or_none()


async def list_devices(
    session: AsyncSession, *, status: str | None = None
) -> list[Device]:
    """Every device, newest registration first, optionally filtered."""
    statement = select(Device).order_by(Device.created_at.desc())
    if status is not None:
        statement = statement.where(Device.status == status)
    result = await session.execute(statement)
    return list(result.scalars().all())


async def register_device(
    session: AsyncSession,
    *,
    device_name: str,
    device_type: str,
    registered_by: uuid.UUID,
    serial_number: str | None = None,
) -> tuple[Device, str]:
    """Register a device and return it with its raw key.

    The raw key is returned **once**. Only its hash is stored, so a
    database dump does not hand over the ability to impersonate a
    terminal.
    """
    if device_type not in DEVICE_TYPES:
        raise ApiError(
            "validation.failed",
            "The device type is not supported.",
            params={"device_type": device_type, "supported": list(DEVICE_TYPES)},
        )

    raw_key = mint_token()
    device = Device(
        device_name=device_name,
        device_type=device_type,
        device_key_hash=hash_secret(raw_key),
        serial_number=serial_number,
        registered_by=registered_by,
        status=STATUS_PENDING,
        is_offline_enabled=False,
    )
    session.add(device)
    await session.flush()
    return device, raw_key


async def approve_device(
    session: AsyncSession,
    *,
    device_id: uuid.UUID,
    approved_by: uuid.UUID,
) -> Device:
    """Approve a pending device.

    A revoked device cannot be re-approved — it has to be registered
    again, so that the revocation stays on the record.
    """
    device = await get_device(session, device_id)
    if device is None:
        raise ApiError("not_found", "The device was not found.")

    if device.status == STATUS_REVOKED:
        raise ApiError(
            "device.revoked",
            "A revoked device cannot be approved.",
            params={"device_id": str(device_id)},
        )

    if device.status == STATUS_ACTIVE:
        return device

    device.status = STATUS_ACTIVE
    device.approved_by = approved_by
    device.approved_at = _now()
    await session.flush()
    return device


async def revoke_device(
    session: AsyncSession,
    *,
    device_id: uuid.UUID,
    revoked_by: uuid.UUID,
    reason: str | None = None,
) -> Device:
    """Revoke an approved or pending device."""
    device = await get_device(session, device_id)
    if device is None:
        raise ApiError("not_found", "The device was not found.")

    device.status = STATUS_REVOKED
    device.revoked_by = revoked_by
    device.revoked_at = _now()
    device.revocation_reason = reason
    device.is_offline_enabled = False
    await session.flush()
    return device


async def set_offline_enabled(
    session: AsyncSession,
    *,
    device_id: uuid.UUID,
    enabled: bool,
) -> Device:
    """Turn offline operation on or off for an approved device."""
    device = await get_device(session, device_id)
    if device is None:
        raise ApiError("not_found", "The device was not found.")

    if enabled and device.status != STATUS_ACTIVE:
        raise ApiError(
            "device.not_approved",
            "Only an approved device may operate offline.",
            params={"device_id": str(device_id)},
        )

    device.is_offline_enabled = enabled
    await session.flush()
    return device


async def touch_device(session: AsyncSession, device: Device) -> None:
    """Record that a device was seen."""
    device.last_seen_at = _now()
    await session.flush()
