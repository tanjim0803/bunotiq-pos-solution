"""The ORM models.

Every model is imported here so that Alembic's autogenerate sees the whole
schema. A model that is not imported into `Base.metadata` is silently missing
from the next migration (spec §3, data-dictionary §8).

Phase 1 added the Config tables. Phase 2 adds the Access group
(authentication, sessions, roles and permissions) and the audit tables the
Access group depends on.
"""

from app.models.audit_logs import AuditLog
from app.models.base import (
    Base,
    CreatedAtMixin,
    TimestampAndUpdateMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)
from app.models.business_settings import BusinessSettings
from app.models.devices import Device
from app.models.locations import Location
from app.models.login_attempts import LoginAttempt
from app.models.number_sequences import NumberSequence
from app.models.permissions import Permission
from app.models.pharmacy_profile import PharmacyProfile
from app.models.role_permissions import RolePermission
from app.models.roles import Role
from app.models.security_events import SecurityEvent
from app.models.staff_2fa import StaffTwoFactor
from app.models.staff_members import StaffMember
from app.models.staff_password_resets import StaffPasswordReset
from app.models.staff_roles import StaffRole
from app.models.staff_sessions import StaffSession

__all__ = [
    "AuditLog",
    "Base",
    "BusinessSettings",
    "CreatedAtMixin",
    "Device",
    "Location",
    "LoginAttempt",
    "NumberSequence",
    "Permission",
    "PharmacyProfile",
    "Role",
    "RolePermission",
    "SecurityEvent",
    "StaffMember",
    "StaffPasswordReset",
    "StaffRole",
    "StaffSession",
    "StaffTwoFactor",
    "TimestampAndUpdateMixin",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
]
