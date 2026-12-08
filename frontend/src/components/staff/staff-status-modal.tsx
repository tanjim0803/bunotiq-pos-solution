"use client";

/**
 * The change-a-member's-status dialog.
 *
 * **Disabling a member revokes their live sessions.** The server does
 * that itself, so the reason is the only thing the client sends. The
 * reason is not decoration — it is the record of why an account that
 * was working stopped working.
 *
 * **A member cannot be disabled without a reason.** The server accepts
 * a missing reason, but the screen asks for one: an account that stops
 * working with no explanation is one somebody will try to work around.
 */

import { useState } from "react";
import { Modal } from "@/components/inventory/modal";
import { TextAreaField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useAction } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import { updateStaffStatus, type StaffMember } from "@/lib/api/staff";

type StaffStatusModalProps = {
  open: boolean;
  onClose: () => void;
  /** The member to change. `null` means "nobody". */
  member: StaffMember | null;
  /** Called after the change, so the list can reload. */
  onSaved?: () => void;
};

export function StaffStatusModal({
  open,
  onClose,
  member,
  onSaved,
}: StaffStatusModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [reason, setReason] = useState("");

  // The next status: an active member is disabled, and an inactive or
  // disabled one is made active again. There is no third move here.
  const nextStatus = member?.status === "active" ? "disabled" : "active";

  async function save() {
    if (!member) return;

    const failure = await run(() =>
      updateStaffStatus(member.id, {
        status: nextStatus,
        reason: reason.trim() || null,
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
      title={t("staff.statusModal.title")}
      size="sm"
      onSubmit={() => void save()}
      submitLabel={t("common.save")}
    >
      <div key={key}>
        <p className="text-[12.5px] text-body">
          {nextStatus === "disabled"
            ? t("staff.statusModal.disable")
            : t("staff.statusModal.enable")}
        </p>

        {member ? (
          <p className="mt-1.5 text-[12px] text-faint">
            {member.full_name} · {member.staff_code}
          </p>
        ) : null}

        <div className="mt-4">
          <TextAreaField
            label={t("staff.statusModal.reason")}
            placeholder={t("staff.statusModal.reasonPlaceholder")}
            rows={3}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            maxLength={500}
            data-autofocus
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
