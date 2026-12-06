"""Device registration and approval.

A device is registered by a staff member and then **approved** by another
member holding `devices.approve` before it may operate. Only an approved
device may operate offline.

The raw device key is returned **once**, in the registration response.
Only its hash is stored.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.errors import ApiError
from app.core.logging import get_logger
from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission, require_csrf
from app.schemas.devices import (
    DeviceApprovalRequest,
    DeviceRegistered,
    DeviceRegisterRequest,
    DeviceRevocationRequest,
    DeviceSummary,
)
from app.services import audit_service, device_service

router = APIRouter(prefix="/devices", tags=["devices"])
log = get_logger("bunotiq.devices")

_approve_devices = RequirePermission("devices.approve")
_revoke_devices = RequirePermission("devices.revoke")


def _client_ip(request: Request) -> str | None:
    client = request.client
    return client.host if client else None


def _summary(device: Any) -> DeviceSummary:
    """A device as the devices list shows them."""
    return DeviceSummary(
        id=device.id,
        device_name=device.device_name,
        device_type=device.device_type,
        serial_number=device.serial_number,
        status=device.status,
        is_offline_enabled=device.is_offline_enabled,
        registered_by=device.registered_by,
        approved_by=device.approved_by,
        approved_at=device.approved_at,
        revoked_at=device.revoked_at,
        revocation_reason=device.revocation_reason,
        last_seen_at=device.last_seen_at,
        created_at=device.created_at,
    )


@router.post(
    "",
    response_model=DeviceRegistered,
    status_code=status.HTTP_201_CREATED,
    summary="Register a device",
)
async def register_device(
    payload: DeviceRegisterRequest,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> DeviceRegistered:
    """Register a terminal.

    The response carries the raw `device_key` **once**. It is the only
    time it is available — the server stores only its hash.
    """
    device, raw_key = await device_service.register_device(
        session,
        device_name=payload.device_name,
        device_type=payload.device_type,
        registered_by=user.staff_member_id,
        serial_number=payload.serial_number,
    )

    await audit_service.record_security_event(
        session,
        event_type=audit_service.SECURITY_EVENT_DEVICE_REGISTERED,
        actor_id=user.staff_member_id,
        device_id=device.id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await audit_service.record_audit(
        session,
        action="device.registered",
        entity_type="device",
        entity_id=device.id,
        actor_id=user.staff_member_id,
        after_data={
            "device_name": device.device_name,
            "device_type": device.device_type,
            "status": device.status,
        },
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

    return DeviceRegistered(**_summary(device).model_dump(), device_key=raw_key)


@router.get(
    "",
    response_model=list[DeviceSummary],
    summary="List devices",
)
async def list_devices(
    session: SessionDep,
    user: CurrentUser,
    status_filter: Annotated[str | None, Query(alias="status", max_length=20)] = None,
) -> list[DeviceSummary]:
    """Every registered device."""
    devices = await device_service.list_devices(session, status=status_filter)
    return [_summary(device) for device in devices]


@router.get(
    "/{device_id}",
    response_model=DeviceSummary,
    summary="Read one device",
)
async def read_device(
    device_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> DeviceSummary:
    """One device."""
    device = await device_service.get_device(session, device_id)
    if device is None:
        raise ApiError("not_found", "The device was not found.")
    return _summary(device)


@router.post(
    "/{device_id}/approve",
    response_model=DeviceSummary,
    dependencies=[Depends(_approve_devices)],
    summary="Approve a device",
)
async def approve_device(
    device_id: uuid.UUID,
    payload: DeviceApprovalRequest,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> DeviceSummary:
    """Approve a pending device.

    A revoked device cannot be re-approved — it has to be registered
    again, so that the revocation stays on the record.
    """
    device = await device_service.approve_device(
        session,
        device_id=device_id,
        approved_by=user.staff_member_id,
    )

    await audit_service.record_security_event(
        session,
        event_type=audit_service.SECURITY_EVENT_DEVICE_APPROVED,
        actor_id=user.staff_member_id,
        device_id=device.id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await audit_service.record_audit(
        session,
        action="device.approved",
        entity_type="device",
        entity_id=device.id,
        actor_id=user.staff_member_id,
        after_data={"status": device.status},
        reason=payload.approved_by_note,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

    return _summary(device)


@router.post(
    "/{device_id}/revoke",
    response_model=DeviceSummary,
    dependencies=[Depends(_revoke_devices)],
    summary="Revoke a device",
)
async def revoke_device(
    device_id: uuid.UUID,
    payload: DeviceRevocationRequest,
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> DeviceSummary:
    """Revoke an approved or pending device.

    Revocation also turns offline operation off — a revoked terminal must
    not be able to keep trading offline.
    """
    device = await device_service.revoke_device(
        session,
        device_id=device_id,
        revoked_by=user.staff_member_id,
        reason=payload.reason,
    )

    await audit_service.record_security_event(
        session,
        event_type=audit_service.SECURITY_EVENT_DEVICE_REVOKED,
        actor_id=user.staff_member_id,
        device_id=device.id,
        severity=audit_service.SEVERITY_WARNING,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await audit_service.record_audit(
        session,
        action="device.revoked",
        entity_type="device",
        entity_id=device.id,
        actor_id=user.staff_member_id,
        after_data={"status": device.status},
        reason=payload.reason,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

    return _summary(device)
