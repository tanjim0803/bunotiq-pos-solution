"use client";

/**
 * The add-role dialog.
 *
 * **The permission catalogue is the server's.** It comes from
 * `GET /permissions` and is grouped here, from the server's flat list,
 * so the screen and the server cannot disagree about which permissions
 * exist. A catalogue typed into the frontend is a catalogue that can
 * drift — and a role created against a permission key the server does
 * not have is a role whose checkboxes lie.
 *
 * **The key is required and it is permanent.** The server mints no key
 * of its own, and it cannot be edited afterwards: the key is what
 * grants the permission, so changing it would silently move the role's
 * authority.
 */

import { useMemo, useState } from "react";
import { Modal } from "@/components/inventory/modal";
import { TextAreaField, TextField } from "@/components/inventory/modal-fields";
import { PermissionGroupPanel } from "@/components/staff/permission-group";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import {
  createRole,
  groupPermissions,
  listPermissions,
  type Permission,
} from "@/lib/api/staff";

type AddRoleModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the role is created, so the list can reload. */
  onSaved?: () => void;
};

export function AddRoleModal({ open, onClose, onSaved }: AddRoleModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [roleKey, setRoleKey] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [checked, setChecked] = useState<Record<string, boolean>>({});

  const permissions = useResource<Permission[]>(() => listPermissions(), []);

  const groups = useMemo(
    () => groupPermissions(permissions.data ?? []),
    [permissions.data],
  );

  function togglePermission(id: string, value: boolean) {
    setChecked((current) => ({ ...current, [id]: value }));
  }

  function selectGroup(groupId: string, value: boolean) {
    const group = groups.find((item) => item.group_key === groupId);
    if (!group) return;

    setChecked((current) => {
      const next = { ...current };
      for (const permission of group.permissions) {
        next[permission.permission_key] = value;
      }
      return next;
    });
  }

  async function save() {
    const permissionKeys = Object.entries(checked)
      .filter(([, value]) => value)
      .map(([permissionKey]) => permissionKey);

    const failure = await run(() =>
      createRole({
        role_key: roleKey.trim(),
        name: name.trim(),
        description: description.trim() || null,
        permission_keys: permissionKeys,
      }),
    );

    if (failure) return;

    onSaved?.();
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("staff.roles.addRole.title")}
      size="lg"
      onSubmit={() => void save()}
      submitLabel={t("common.save")}
    >
      <div key={key}>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("staff.roles.addRole.key")}
            placeholder="pharmacy_supervisor"
            value={roleKey}
            onChange={(event) => setRoleKey(event.target.value)}
            maxLength={64}
            data-autofocus
          />
          <TextField
            label={t("common.name")}
            placeholder={t("staff.roles.addRole.namePlaceholder")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={120}
          />
        </div>

        <div className="mt-4">
          <TextAreaField
            label={t("common.notes")}
            placeholder={t("staff.roles.addRole.descriptionPlaceholder")}
            rows={2}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            maxLength={500}
          />
        </div>

        <div className="mt-5 space-y-4">
          <p className="text-[12.5px] font-medium text-body">
            {t("staff.permissions.title")}
          </p>

          {permissions.loading ? (
            <p className="text-[12px] text-faint">{t("common.loading")}</p>
          ) : (
            groups.map((group) => (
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
                checked={checked}
                onToggle={togglePermission}
                onSelectAll={(value) => selectGroup(group.group_key, value)}
              />
            ))
          )}
        </div>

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
