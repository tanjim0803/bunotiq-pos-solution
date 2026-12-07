"use client";

/**
 * The dialog that revokes a terminal.
 *
 * Revocation is not a status change. It revokes the device, turns its
 * offline permission off, **and revokes every live staff session bound to
 * it** — so a terminal that was lost or stolen cannot be used by whoever
 * is holding it.
 *
 * It cannot be undone. The terminal has to be registered again, so that
 * the revocation stays on the record. The dialog says so, because a
 * button that says "Revoke" does not say what it costs.
 */

import { useState } from "react";
import { ShieldOff } from "lucide-react";
import { Modal } from "@/components/inventory/modal";
import { TextAreaField } from "@/components/inventory/modal-fields";

type RevokeDeviceDialogProps = {
  open: boolean;
  /** The device being revoked. */
  deviceName: string;
  onClose: () => void;
  /**
   * Perform the revocation.
   *
   * Return **`false`** to keep the dialog open, so that the failure
   * stays visible.
   *
   * The action is asynchronous, so it may return a promise of that
   * decision. The dialog waits for it before closing.
   */
  onSubmit: (reason: string) => boolean | void | Promise<boolean | void>;
  busy?: boolean;
  error?: string | null;
};

export function RevokeDeviceDialog({
  open,
  deviceName,
  onClose,
  onSubmit,
  busy = false,
  error = null,
}: RevokeDeviceDialogProps) {
  const [reason, setReason] = useState("");

  async function handleSubmit() {
    const result = await onSubmit(reason.trim());
    if (result !== false) setReason("");
    return result;
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Revoke this device"
      titleIcon={<ShieldOff className="size-[18px]" strokeWidth={2} />}
      onSubmit={handleSubmit}
      submitLabel={busy ? "Revoking…" : "Revoke device"}
      submitIcon={<ShieldOff className="size-4" strokeWidth={2.1} />}
      size="md"
    >
      <p className="text-[13px] leading-relaxed text-body">
        Revoking <strong>{deviceName}</strong>:
      </p>

      <ul className="space-y-1.5 text-[12.5px] leading-relaxed text-muted-foreground">
        <li>· The device is denied at the door — it can no longer sync.</li>
        <li>· Its offline permission is turned off.</li>
        <li>
          · Every staff session signed in on it is revoked, so whoever holds
          the terminal cannot keep selling with a session that is still
          valid.
        </li>
      </ul>

      <p className="text-[12.5px] leading-relaxed text-muted-foreground">
        This cannot be undone. The terminal has to be registered again, so
        that the revocation stays on the record.
      </p>

      <TextAreaField
        label="Reason (optional)"
        placeholder="Till 01 was taken for repair on 7 December"
        value={reason}
        onChange={(event) => setReason(event.target.value)}
        maxLength={500}
        rows={3}
      />

      {error ? (
        <p
          role="alert"
          className="rounded-md border border-negative/25 bg-negative/[0.05] px-3 py-2 text-[12.5px] text-negative"
        >
          {error}
        </p>
      ) : null}
    </Modal>
  );
}
