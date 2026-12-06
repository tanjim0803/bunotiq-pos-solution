"""Role and permission request and response bodies.

`PUT /roles/{id}/permissions` takes the **full** permission set and
replaces what the role holds (api-contracts §2.10). That is why the
request body is a flat list of keys rather than a list of grants and
revokes — a partial update would need a second endpoint and a second
mental model in the frontend.
"""

import uuid

from pydantic import BaseModel, Field


class RoleCreate(BaseModel):
    """The body for creating a custom role."""

    role_key: str = Field(
        min_length=1,
        max_length=50,
        description="The stable identifier, e.g. 'night-cashier'",
    )
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    permission_keys: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    """The body for editing a role.

    The role **key** is not editable: it is what the frontend and the
    permission catalogue refer to.
    """

    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None


class SetPermissionsRequest(BaseModel):
    """The body for replacing a role's permission set.

    The **full** set. Anything not listed is revoked.
    """

    permission_keys: list[str] = Field(default_factory=list)


class PermissionSummary(BaseModel):
    """One permission in the catalogue."""

    id: uuid.UUID
    permission_key: str
    group_key: str
    label: str
    description: str
    is_sensitive: bool


class PermissionGroup(BaseModel):
    """One group of permissions, as the settings screen shows them."""

    group_key: str
    permissions: list[PermissionSummary]


class RoleSummary(BaseModel):
    """A role as the roles list shows them."""

    id: uuid.UUID
    role_key: str
    name: str
    description: str | None
    is_system: bool
    is_active: bool
    permission_count: int
    # Computed, not stored: whether the role holds every permission in the
    # catalogue. The frontend's "All Access" tag reads this rather than
    # hardcoding it.
    has_all_permissions: bool
    created_at: str


class RoleDetail(RoleSummary):
    """A role with its permission keys."""

    permission_keys: list[str] = Field(default_factory=list)
