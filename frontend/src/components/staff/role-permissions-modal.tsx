"use client";

/**
 * The role's permission editor.
 *
 * **The catalogue is the server's**, read from `GET /permissions` and
 * grouped here, so the screen and the server cannot disagree about
 * which permissions exist.
 *
 * **Saving replaces the whole set.** The server's
 * `PUT /roles/{id}/permissions` is a full replacement, not a patch:
 * anything not sent is revoked. The dialog therefore starts from the
 * role's current keys and sends the complete new set — sending only
 * the changed permissions would silently strip everything else.
 *
 * **A system role's permissions are read-only.** The server will not
 * change them, and a screen that offers a Save button for something
 * that cannot be saved is a screen that invites a failure.
 */

import { useMemo, useState } from "react";
import { Modal } from "@/components/inventory/modal";
import { PermissionGroupPanel } from "@/components/staff/permission-group";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import {
  getRole,
  groupPermissions,
  listPermissions,
  setRolePermissions,
  type Permission,
  type Role,
} from "@/lib/api/staff";

type RolePermissionsModalProps = {
  open: boolean;
  onClose: () => void;
  /** The role to edit. `null` means "nobody". */
  role: Role | null;
  /** Called after the permissions are saved, so the list can reload. */
  onSaved?: () => void;
};

export function RolePermissionsModal({
  open,
  onClose,
  role,
  onSaved,
}: RolePermissionsModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [checked, setChecked] = useState<Record<string, boolean>>({});

  const permissions = useResource<Permission[]>(() => listPermissions(), []);

  // The role's own keys. They are read when the dialog opens, because
  // the server is the only one that knows which permissions the role
  // holds today.
  const roleDetail = useResource(
    () => (role ? getRole(role.id) : Promise.reject(new Error("No role."))),
    [role?.id, open],
  );

  const groups = useMemo(
    () => groupPermissions(permissions.data ?? []),
    [permissions.data],
  );

  /**
   * The starting set.
   *
   * The role's own `permission_keys` are the truth; the detail route
   * is read when the dialog opens. The state starts empty and is
   * **seeded** from the server's answer on the first render that has
   * one — the dialog is keyed on the role, so a new role remounts the
   * form and the seed happens once.
   */
  const seeded = useMemo(() => {
    const keys = roleDetail.data?.permission_keys;
    if (!keys) return null;

    const set: Record<string, boolean> = {};
    for (const permission of permissions.data ?? []) {
      set[permission.permission_key] = keys.includes(permission.permission_key);
    }
    return set;
  }, [roleDetail.data, permissions.data]);

  const current = seeded && Object.keys(checked).length === 0 ? seeded : checked;

  function togglePermission(permissionKey: string, value: boolean) {
    setChecked({ ...current, [permissionKey]: value });
  }

  function selectGroup(groupKey: string, value: boolean) {
    const group = groups.find((item) => item.group_key === groupKey);
    if (!group) return;

    const next = { ...current };
    for (const permission of group.permissions) {
      next[permission.permission_key] = value;
    }
    setChecked(next);
  }

  async function save() {
    if (!role) return;

    const permissionKeys = Object.entries(current)
      .filter(([, value]) => value)
      .map(([permissionKey]) => permissionKey);

    const failure = await run(() =>
      setRolePermissions(role.id, permissionKeys),
    );

    if (failure) return;

    onSaved?.();
    onClose();
  }

  const readOnly = role?.is_system === true;

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={role ? t("staff.roles.permissions.title", { name: role.name }) : t("staff.permissions.title")}
      size="lg"
      onSubmit={readOnly ? undefined : () => void save()}
      submitLabel={t("common.save")}
      showSubmit={!readOnly}
    >
      <div key={key}>
        {readOnly ? (
          <p className="mb-4 rounded-md border border-info/25 bg-info/10 px-3 py-2 text-[12px] text-info">
            {t("staff.roles.permissions.systemRole")}
          </p>
        ) : null}

        {permissions.loading || roleDetail.loading ? (
          <p className="text-[12px] text-faint">{t("common.loading")}</p>
        ) : (
          <div className="space-y-4">
            {groups.map((group) => (
              <PermissionGroupPanel
                key={group.group_key}
                group={{
                  group_key: group.group_key,
                  label: group.group_key,
                  permissions: group.permissions.map((permission) => ({
                    permission_key: permission.permission_key,
                    label: permission.label,
                    description: permission.description,
                    is_sensitive: permission.is_sensitive,
                  })),
                }}
                checked={current}
                onToggle={togglePermission}
                onSelectAll={(value) => selectGroup(group.group_key, value)}
              />
            ))}
          </div>
        )}

        {error ? (
          <p className="mt-3 text-[12px] text-negative" role="alert">
            {error.message}
          </p>
        ) : null}

        {busy ? (
          <p className="mt-3 text-[12px] text-muted-foreground">
            {t("common.loading")}
          </p>
        ) : null}
      </div>
    </Modal>
  );
}
