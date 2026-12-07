"""Device registration, approval and revocation.

A device is registered by a staff member and then **approved** by another
member holding `devices.approve`. Only an approved device may operate.

Device identity is a **hashed credential**, not a browser fingerprint —
fingerprints are spoofable and unstable across browser updates
(data-dictionary §13.1). The raw device key is returned exactly once, in
the response that registers it, and only its hash is stored.

**Revocation is not just a status change.** A revoked device that keeps
its staff sessions alive is a revoked device that can still be used, so
revoking a device also revokes the sessions bound to it. That is the
whole point of revoking it: the terminal was lost, or stolen, or
misplaced, and the person holding it must be locked out — not merely
refused at the sync door.

Three operations exist for the situations that actually arise:

- `revoke_device` — one device.
- `revoke_devices_bulk` — many at once, for the case where the whole
  till area was stolen or a shop is being wound down.
- `rotate_device_key` — a new credential for the same device, for the
  case where the key was exposed but the device is still legitimate.
"""

import uuid
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import hash_secret, mint_token
from app.core.errors import ApiError
from app.models.devices import Device
from app.models.staff_sessions import StaffSession

# The device statuses (data-dictionary §13.1).
STATUS_PENDING = "pending"
STATUS_ACTIVE = "active"
STATUS_REVOKED = "revoked"

# The device types (data-dictionary §13.1).
DEVICE_TYPES = ("pos", "tablet", "printer", "other")

#: The reason recorded on a session that was revoked because the device
#: it was bound to was revoked.
SESSION_REVOKED_DEVICE = "device_revoked"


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
    """Revoke an approved or pending device.

    Revoking a device also revokes the **live sessions bound to it**. A
    terminal that was lost or stolen is not neutralised by refusing its
    sync calls: the person holding it can still open the POS and ring up
    a sale on a session that is still valid. The sessions have to die
    with the device.
    """
    device = await get_device(session, device_id)
    if device is None:
        raise ApiError("not_found", "The device was not found.")

    device.status = STATUS_REVOKED
    device.revoked_by = revoked_by
    device.revoked_at = _now()
    device.revocation_reason = reason
    device.is_offline_enabled = False
    await session.flush()

    await revoke_sessions_for_device(session, device_id)
    return device


async def revoke_sessions_for_device(
    session: AsyncSession,
    device_id: uuid.UUID,
) -> int:
    """Revoke every live session bound to a device.

    The sessions are revoked, not deleted: the row is the evidence that
    somebody was signed in on that terminal when it was pulled. The
    `revoked_reason` says why — `device_revoked` — so a reader of the
    trail can tell a device revocation apart from a password change.
    """
    result = await session.execute(
        update(StaffSession)
        .where(
            StaffSession.device_id == device_id,
            StaffSession.revoked_at.is_(None),
        )
        .values(revoked_at=_now(), revoked_reason=SESSION_REVOKED_DEVICE)
    )
    return int(cast("CursorResult[Any]", result).rowcount or 0)


async def revoke_devices_bulk(
    session: AsyncSession,
    *,
    device_ids: list[uuid.UUID],
    revoked_by: uuid.UUID,
    reason: str | None = None,
) -> tuple[list[Device], int]:
    """Revoke several devices at once, and their sessions.

    This is for the case where a single-device revocation is not
    enough: a stolen till drawer with two terminals in it, a shop being
    wound down, or a malware incident where every terminal in the shop
    has to be locked out before anyone thinks about the next step.

    It returns the devices that were revoked and how many sessions were
    killed with them. A device that was **already** revoked is not
    counted as newly revoked, but its sessions are still swept — a
    device revoked in a hurry, before this operation existed, may still
    have live sessions on it.
    """
    if not device_ids:
        return [], 0

    result = await session.execute(select(Device).where(Device.id.in_(device_ids)))
    devices = list(result.scalars().all())

    found = {device.id for device in devices}
    missing = [str(device_id) for device_id in device_ids if device_id not in found]
    if missing:
        raise ApiError(
            "not_found",
            "One or more devices were not found.",
            params={"device_ids": missing},
        )

    now = _now()
    revoked: list[Device] = []
    for device in devices:
        if device.status == STATUS_REVOKED:
            continue
        device.status = STATUS_REVOKED
        device.revoked_by = revoked_by
        device.revoked_at = now
        device.revocation_reason = reason
        device.is_offline_enabled = False
        revoked.append(device)

    await session.flush()

    sessions_revoked = 0
    for device_id in device_ids:
        sessions_revoked += await revoke_sessions_for_device(session, device_id)

    return revoked, sessions_revoked


async def rotate_device_key(
    session: AsyncSession,
    *,
    device_id: uuid.UUID,
    rotated_by: uuid.UUID,
) -> tuple[Device, str]:
    """Issue a new credential for a device, and retire the old one.

    The device keeps its identity, its approval and its offline
    permission — it is the **credential** that changes. That is the
    right operation when the key was exposed (a screenshot, a support
    call, a log) but the terminal itself is still legitimate.

    It is the wrong operation when the terminal is lost. A lost terminal
    has to be revoked, because whoever holds it can still present the old
    key; rotating the key only invalidates the key the *server* knows,
    and the terminal would need to be re-keyed in person.

    The new key is returned **once**, exactly as at registration.
    """
    device = await get_device(session, device_id)
    if device is None:
        raise ApiError("not_found", "The device was not found.")

    if device.status == STATUS_REVOKED:
        raise ApiError(
            "device.revoked",
            "A revoked device cannot be re-keyed. Register it again.",
            params={"device_id": str(device_id)},
        )

    raw_key = mint_token()
    device.device_key_hash = hash_secret(raw_key)
    device.last_seen_at = None
    await session.flush()

    try:
        await session.commit()
    except IntegrityError as exc:
        # The new hash collided with an existing device's. Astronomically
        # unlikely, but the transaction is already aborted, so it has to
        # be unwound before the error can be raised.
        await session.rollback()
        raise ApiError(
            "validation.failed",
            "The new credential collided with an existing device. Try again.",
        ) from exc

    return device, raw_key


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
