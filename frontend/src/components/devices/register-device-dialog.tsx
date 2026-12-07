"use client";

/**
 * The dialog that registers a terminal.
 *
 * Registration mints a credential for the terminal, so it needs the same
 * right as approving one. The device is created `pending`: it cannot
 * operate until somebody with `devices.approve` approves it.
 */

import { useState } from "react";
import { MonitorSmartphone } from "lucide-react";
import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextField,
} from "@/components/inventory/modal-fields";

const deviceTypes = [
  { value: "pos", label: "Point of sale till" },
  { value: "tablet", label: "Tablet" },
  { value: "dispensing", label: "Dispensary station" },
];

export type RegisterDeviceInput = {
  device_name: string;
  device_type: string;
  serial_number: string | null;
};

type RegisterDeviceDialogProps = {
  open: boolean;
  onClose: () => void;
  /**
   * Perform the registration.
   *
   * Return **`false`** to keep the dialog open — a save that failed must
   * leave its error visible, or the operator sees nothing at all.
   *
   * The action is asynchronous, so it may return a promise of that
   * decision. The dialog waits for it before closing.
   */
  onSubmit: (input: RegisterDeviceInput) => boolean | void | Promise<boolean | void>;
  busy?: boolean;
  error?: string | null;
};

export function RegisterDeviceDialog({
  open,
  onClose,
  onSubmit,
  busy = false,
  error = null,
}: RegisterDeviceDialogProps) {
  const [deviceName, setDeviceName] = useState("");
  const [deviceType, setDeviceType] = useState("pos");
  const [serialNumber, setSerialNumber] = useState("");

  async function handleSubmit() {
    const name = deviceName.trim();
    if (!name) return false;

    const result = await onSubmit({
      device_name: name,
      device_type: deviceType,
      serial_number: serialNumber.trim() || null,
    });

    // The dialog closes only when the registration succeeded. On success
    // the fields are reset for the next terminal.
    if (result !== false) {
      setDeviceName("");
      setDeviceType("pos");
      setSerialNumber("");
    }
    return result;
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Register a device"
      titleIcon={<MonitorSmartphone className="size-[18px]" strokeWidth={2} />}
      onSubmit={handleSubmit}
      submitLabel={busy ? "Registering…" : "Register"}
      submitIcon={<MonitorSmartphone className="size-4" strokeWidth={2.1} />}
    >
      <TextField
        label="Device name"
        placeholder="Till 01 — Front Counter"
        value={deviceName}
        onChange={(event) => setDeviceName(event.target.value)}
        maxLength={120}
        required
        data-autofocus
      />

      <SelectField
        label="Device type"
        options={deviceTypes}
        defaultValue={deviceType}
        onChange={(event) => setDeviceType(event.target.value)}
      />

      <TextField
        label="Serial number"
        placeholder="Optional"
        value={serialNumber}
        onChange={(event) => setSerialNumber(event.target.value)}
        maxLength={80}
      />

      <p className="text-[12px] leading-relaxed text-muted-foreground">
        The terminal starts as <strong>pending</strong>. It cannot trade
        until it is approved, and the device key is shown once, right
        after it is registered.
      </p>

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
