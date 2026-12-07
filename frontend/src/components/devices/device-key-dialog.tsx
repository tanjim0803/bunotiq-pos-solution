"use client";

/**
 * The dialog that shows a device's key.
 *
 * The raw key is available **once** — at registration, and again when it
 * is rotated. The server stores only its hash, so there is no second
 * chance to read it: a screen that does not show it at the moment it
 * arrives has lost it, and the terminal has to be registered again.
 *
 * That is why this dialog is not dismissible into nothing. It asks the
 * operator to acknowledge that they have recorded the key, and the
 * "I have recorded it" button stays disabled until they have.
 */

import { useState } from "react";
import { KeyRound, TriangleAlert } from "lucide-react";
import { Modal } from "@/components/inventory/modal";
import { ActionButton } from "@/components/ui/action-button";

type DeviceKeyDialogProps = {
  open: boolean;
  /** The device's name, so the operator knows which terminal it is for. */
  deviceName: string;
  /** The raw key. Shown once. */
  deviceKey: string;
  onClose: () => void;
};

export function DeviceKeyDialog({
  open,
  deviceName,
  deviceKey,
  onClose,
}: DeviceKeyDialogProps) {
  const [acknowledged, setAcknowledged] = useState(false);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Record this device key"
      titleIcon={<KeyRound className="size-[18px]" strokeWidth={2} />}
      showSubmit={false}
      size="md"
      className="max-w-[560px]"
    >
      <div className="rounded-md border border-warning/25 bg-warning/[0.06] p-3.5">
        <p className="flex items-start gap-2 text-[12.5px] leading-relaxed text-body">
          <TriangleAlert
            className="mt-0.5 size-4 shrink-0 text-warning"
            strokeWidth={2}
            aria-hidden="true"
          />
          <span>
            This key is shown <strong>once</strong>. The server keeps only a
            hash of it, so it cannot be shown again. Write it down and
            enter it on the terminal before closing this dialog.
          </span>
        </p>
      </div>

      <div>
        <p className="mb-1.5 block text-[11.5px] font-medium text-body">
          Device key for {deviceName}
        </p>
        <code
          className="block select-all break-all rounded-md border border-line bg-surface-input px-3 py-2.5 font-mono text-[12px] text-foreground"
          data-testid="device-key"
        >
          {deviceKey}
        </code>
      </div>

      <label className="flex cursor-pointer items-start gap-2.5 text-[12.5px] leading-relaxed text-body">
        <input
          type="checkbox"
          checked={acknowledged}
          onChange={(event) => setAcknowledged(event.target.checked)}
          className="mt-0.5 size-4 cursor-pointer rounded-sm border border-line-strong bg-panel accent-brand-strong"
        />
        <span>
          I have written this key down. If it is lost, the terminal has to
          be registered again.
        </span>
      </label>

      <div className="flex justify-end">
        <ActionButton
          variant="primary"
          disabled={!acknowledged}
          onClick={onClose}
        >
          I have recorded it
        </ActionButton>
      </div>
    </Modal>
  );
}
