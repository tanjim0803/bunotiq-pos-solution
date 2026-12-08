/**
 * Staff administration, roles and the permission catalogue.
 *
 * **No credential material ever appears here.** A staff member is never
 * returned with a password hash, a TOTP secret, a recovery code or a
 * device key. The server does not send them, and there is no shape
 * here that could hold them.
 *
 * **A member may read their own profile but never their own roles**
 * through `/staff/me` — the admin routes are the ones that expose the
 * role list, and they are guarded by the administrator's permissions.
 */

import { del, get, patch, post, put } from "@/lib/offline/api";

/** One role a member holds. */
export type StaffRoleSummary = {
  role_id: string;
  role_key: string;
  role_name: string;
};

/** A staff member as the staff list shows them. */
export type StaffMember = {
  id: string;
  staff_code: string;
  full_name: string;
  email: string;
  username: string | null;
  phone: string | null;
  language: string;
  status: "active" | "inactive" | "disabled";
  is_owner: boolean;
  two_factor_enabled: boolean;
  must_change_password: boolean;
  last_login_at: string | null;
  created_at: string;
};

/** A staff member with their roles. */
export type StaffDetail = StaffMember & {
  roles: StaffRoleSummary[];
  updated_at: string;
};

/** The caller's own profile. */
export type StaffProfile = {
  id: string;
  staff_code: string;
  full_name: string;
  email: string;
  username: string | null;
  phone: string | null;
  language: string;
  status: string;
  is_owner: boolean;
  two_factor_enabled: boolean;
  must_change_password: boolean;
  roles: StaffRoleSummary[];
  permissions: string[];
  last_login_at: string | null;
};

/** One permission in the catalogue. */
export type Permission = {
  id: string;
  permission_key: string;
  group_key: string;
  label: string;
  description: string;
  is_sensitive: boolean;
};

/** One group of permissions, as the settings screen shows them. */
export type PermissionGroup = {
  group_key: string;
  permissions: Permission[];
};

/** A role as the roles list shows them. */
export type Role = {
  id: string;
  role_key: string;
  name: string;
  description: string | null;
  is_system: boolean;
  is_active: boolean;
  permission_count: number;
  /** Whether the role holds every permission in the catalogue. */
  has_all_permissions: boolean;
  created_at: string;
};

/** A role with its permission keys. */
export type RoleDetail = Role & { permission_keys: string[] };

/** The body for creating a staff account. */
export type StaffCreate = {
  staff_code: string;
  full_name: string;
  email: string;
  password: string;
  username?: string | null;
  phone?: string | null;
  role_ids?: string[];
  language?: string;
};

/** The body for editing a staff account. */
export type StaffUpdate = {
  full_name?: string | null;
  phone?: string | null;
  language?: string | null;
  notification_preferences?: Record<string, boolean> | null;
};

/** The body for changing an account's status. */
export type StaffStatusUpdate = {
  status: "active" | "inactive" | "disabled";
  reason?: string | null;
};

// --- staff ------------------------------------------------------------------

/** The staff list. */
export function listStaff(query?: {
  status?: "active" | "inactive" | "disabled";
}): Promise<StaffMember[]> {
  return get<StaffMember[]>("/staff", query);
}

/** One staff account. */
export function getStaff(
  id: string,
): Promise<StaffDetail> {
  return get<StaffDetail>(`/staff/${id}`);
}

/**
 * Create a staff account.
 *
 * The server answers with the **summary**, not the detail: a new
 * account has no roles until they are assigned, and the summary is
 * what the staff list shows.
 */
export function createStaff(
  body: StaffCreate,
): Promise<StaffMember> {
  return post<StaffMember>("/staff", body);
}

/** Edit a staff account. The server answers with the summary. */
export function updateStaff(
  id: string,
  body: StaffUpdate,
): Promise<StaffMember> {
  return patch<StaffMember>(`/staff/${id}`, body);
}

/**
 * Change an account's status.
 *
 * Disabling a member **revokes their live sessions** — a disabled
 * account must not keep working until its token times out.
 */
export function updateStaffStatus(
  id: string,
  body: StaffStatusUpdate,
): Promise<StaffMember> {
  return patch<StaffMember>(`/staff/${id}/status`, body);
}

/**
 * Replace a member's roles — the **full** set.
 *
 * What is not listed is removed. Changing a member's roles revokes
 * their sessions, so the new permissions take effect on the next
 * sign-in rather than the next request on the old session.
 *
 * The server answers with the **roles it assigned**, not with the
 * whole member.
 */
export function setStaffRoles(
  id: string,
  roleIds: string[],
): Promise<StaffRoleSummary[]> {
  return post<StaffRoleSummary[]>(`/staff/${id}/roles`, {
    role_ids: roleIds,
  });
}

/**
 * Reset somebody else's password.
 *
 * The owner does this; the member then changes it at the next sign-in
 * when `must_change_password` is set.
 */
export function resetStaffPassword(
  id: string,
  body: { new_password: string; must_change_password?: boolean },
): Promise<{ message: string }> {
  return post<{ message: string }>(`/staff/${id}/reset-password`, body);
}

// --- your own profile -------------------------------------------------------

/**
 * Your own profile.
 *
 * The permissions are here — the server resolved them on the request —
 * but **your own role list is not**. Reading your own roles through
 * the admin route is an administrator's action, not a self-service one.
 */
export function getOwnProfile(): Promise<StaffProfile> {
  return get<StaffProfile>("/staff/me");
}

/**
 * Edit your own profile.
 *
 * Name, phone and language only. A member cannot grant themselves a
 * role, and the server refuses the attempt regardless of what the
 * client sends.
 */
export function updateOwnProfile(
  body: StaffUpdate,
): Promise<StaffProfile> {
  return patch<StaffProfile>("/staff/me", body);
}

// --- roles and permissions --------------------------------------------------

/** The roles list. */
export function listRoles(): Promise<Role[]> {
  return get<Role[]>("/roles");
}

/** One role with its permission keys. */
export function getRole(id: string): Promise<RoleDetail> {
  return get<RoleDetail>(`/roles/${id}`);
}

/** Create a custom role. */
export function createRole(body: {
  role_key: string;
  name: string;
  description?: string | null;
  permission_keys?: string[];
}): Promise<RoleDetail> {
  return post<RoleDetail>("/roles", body);
}

/** Edit a role. The key is not editable. */
export function updateRole(
  id: string,
  body: { name?: string; description?: string | null; is_active?: boolean },
): Promise<RoleDetail> {
  return patch<RoleDetail>(`/roles/${id}`, body);
}

/** Delete a custom role. A system role cannot be deleted. */
export function deleteRole(id: string): Promise<void> {
  return del<void>(`/roles/${id}`);
}

/**
 * Replace a role's permission set — the **full** set.
 *
 * Anything not listed is revoked. A partial update is not expressible,
 * and that is deliberate: it would need a second endpoint and a second
 * mental model, and the frontend would have to remember which one it
 * was calling.
 */
export function setRolePermissions(
  id: string,
  permissionKeys: string[],
): Promise<RoleDetail> {
  return put<RoleDetail>(`/roles/${id}/permissions`, {
    permission_keys: permissionKeys,
  });
}

/**
 * The permission catalogue.
 *
 * A **flat list**, each permission carrying its own `group_key`. The
 * grouping is a presentation concern, so the server sends the facts
 * and the frontend groups them for the screen.
 *
 * The catalogue is the server's, not the frontend's copy: the server
 * resolves permissions on **every** request, so a toggle here takes
 * effect on the next request without a cache to invalidate.
 */
export function listPermissions(): Promise<Permission[]> {
  return get<Permission[]>("/permissions");
}

/**
 * The catalogue, grouped for the settings screen.
 *
 * The groups are **derived** here, from the server's flat list, so the
 * screen and the server can never disagree about which permissions
 * exist or which group each belongs to.
 */
export function groupPermissions(
  permissions: Permission[],
): PermissionGroup[] {
  const groups = new Map<string, Permission[]>();

  for (const permission of permissions) {
    const existing = groups.get(permission.group_key);
    if (existing) existing.push(permission);
    else groups.set(permission.group_key, [permission]);
  }

  return [...groups.entries()].map(([group_key, items]) => ({
    group_key,
    permissions: items,
  }));
}
