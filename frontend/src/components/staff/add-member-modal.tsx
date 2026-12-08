"use client";

/**
 * The add-member dialog.
 *
 * **The roles come from the API.** A role list typed into the frontend
 * is a list that can drift from the server's, and a member created
 * against a role the server no longer has is a member who cannot sign
 * in. The list is the whole set, from `GET /roles`.
 *
 * **There is no department.** The staff table has no department column
 * — it has a **language**, a **status** and an **owner** flag. The old
 * dialog asked for a department and a role from a hardcoded list of
 * four, and neither field was in the contract.
 *
 * **The staff code is required.** The server mints the identifier but
 * it wants a human-readable code for the member, and the code is what
 * appears on the till's shift reports.
 */

import { useMemo, useState } from "react";
import { Modal } from "@/components/inventory/modal";
import { SelectField, TextField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import {
  createStaff,
  listRoles,
  type Role,
} from "@/lib/api/staff";

type AddMemberModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the member is created, so the list can reload. */
  onSaved?: () => void;
};

export function AddMemberModal({
  open,
  onClose,
  onSaved,
}: AddMemberModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [staffCode, setStaffCode] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [roleId, setRoleId] = useState("");

  const roles = useResource<Role[]>(() => listRoles(), []);

  const roleOptions = useMemo(
    () =>
      (roles.data ?? [])
        .filter((role) => role.is_active)
        .map((role) => ({ value: role.id, label: role.name })),
    [roles.data],
  );

  async function save() {
    const failure = await run(() =>
      createStaff({
        staff_code: staffCode.trim(),
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        phone: phone.trim() || null,
        role_ids: roleId ? [roleId] : [],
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
      title={t("staff.addMember.title")}
      size="md"
      onSubmit={() => void save()}
      submitLabel={t("common.save")}
    >
      <div key={key}>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("staff.addMember.code")}
            placeholder={t("staff.addMember.codePlaceholder")}
            value={staffCode}
            onChange={(event) => setStaffCode(event.target.value)}
            maxLength={32}
          />
          <TextField
            label={t("common.name")}
            placeholder={t("staff.addMember.namePlaceholder")}
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            maxLength={120}
            data-autofocus
          />
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("common.email")}
            type="email"
            placeholder="name@bunotiq.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            maxLength={254}
          />
          <TextField
            label={t("common.phone")}
            placeholder="+880"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            maxLength={32}
          />
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("staff.addMember.password")}
            type="password"
            placeholder={t("staff.addMember.passwordPlaceholder")}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <SelectField
            label={t("staff.addMember.role")}
            placeholder={t("staff.addMember.rolePlaceholder")}
            value={roleId}
            onChange={(event) => setRoleId(event.target.value)}
            options={roleOptions}
          />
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
