"""Staff account request and response bodies.

`password_hash` never appears in any of these — a staff member is never
returned with their credential material.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common_types import EmailAddress


class StaffCreate(BaseModel):
    """The body for creating a staff account."""

    staff_code: str = Field(min_length=1, max_length=20)
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailAddress
    password: str = Field(min_length=1, max_length=256)
    username: str | None = Field(default=None, max_length=80)
    phone: str | None = Field(default=None, max_length=30)
    role_ids: list[uuid.UUID] = Field(default_factory=list)
    language: str = Field(default="en", max_length=10)


class StaffUpdate(BaseModel):
    """The body for editing a staff account.

    A member may edit their own name, phone and language, but **not**
    their roles or permissions — that is the administrator's job.
    """

    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    language: str | None = Field(default=None, max_length=10)
    notification_preferences: dict[str, bool] | None = None


class StaffStatusUpdate(BaseModel):
    """The body for changing an account's status."""

    status: str = Field(description="One of active, inactive, disabled")
    reason: str | None = Field(default=None, max_length=500)


class StaffRoleAssignment(BaseModel):
    """The body for replacing a member's roles.

    The **full** set — what is not listed is removed (api-contracts §2.9).
    """

    role_ids: list[uuid.UUID] = Field(default_factory=list)


class ResetPasswordRequest(BaseModel):
    """The body for an owner resetting somebody else's password."""

    new_password: str = Field(min_length=1, max_length=256)
    must_change_password: bool = True


class StaffRoleSummary(BaseModel):
    """One role a member holds."""

    role_id: uuid.UUID
    role_key: str
    role_name: str


class StaffSummary(BaseModel):
    """A staff member as the staff list shows them."""

    id: uuid.UUID
    staff_code: str
    full_name: str
    email: EmailAddress
    username: str | None
    phone: str | None
    language: str
    status: str
    is_owner: bool
    two_factor_enabled: bool
    must_change_password: bool
    last_login_at: datetime | None
    created_at: datetime


class StaffDetail(StaffSummary):
    """A staff member with their roles."""

    roles: list[StaffRoleSummary] = Field(default_factory=list)
    updated_at: datetime


class StaffProfile(BaseModel):
    """The caller's own profile."""

    id: uuid.UUID
    staff_code: str
    full_name: str
    email: EmailAddress
    username: str | None
    phone: str | None
    language: str
    status: str
    is_owner: bool
    two_factor_enabled: bool
    must_change_password: bool
    roles: list[StaffRoleSummary] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    last_login_at: datetime | None
