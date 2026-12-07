/**
 * The registered terminals.
 *
 * A device is a tablet or a till that the shop has registered. It is what
 * lets the terminal trade while the network is down, and it is what makes
 * a lost terminal **revocable**.
 *
 * **The raw device key is returned once.** It appears in the registration
 * response and in the key-rotation response, and nowhere else. The server
 * stores only its hash, so there is no second chance to read it: a
 * screen that does not show it at the moment it arrives has lost it.
 */

import { get, post } from "@/lib/offline/api";
import type { IsoDateTime } from "@/lib/api/types";

/** How a device stands. */
export type DeviceStatus = "pending" | "active" | "revoked";

/** One registered terminal. */
export type Device = {
  id: string;
  device_name: string;
  device_type: string;
  serial_number: string | null;
  status: DeviceStatus;
  is_offline_enabled: boolean;
  registered_by: string;
  approved_by: string | null;
  approved_at: IsoDateTime | null;
  revoked_at: IsoDateTime | null;
  revocation_reason: string | null;
  last_seen_at: IsoDateTime | null;
  created_at: IsoDateTime;
};

/**
 * A device **with its key**.
 *
 * The key is present on exactly two responses — registration and rotation
 * — and this type exists so that the code holding it is obvious at the
 * call site.
 */
export type DeviceWithKey = Device & { device_key: string };

/** What a bulk revocation did. */
export type BulkRevocationResult = {
  revoked_count: number;
  sessions_revoked: number;
  devices: Device[];
};

/**
 * Every registered terminal.
 *
 * The list needs `devices.view`. The **register** and **approve**
 * actions need `devices.approve`, and **revoke** and **rotate** need
 * `devices.revoke`.
 */
export function listDevices(status?: DeviceStatus): Promise<Device[]> {
  return get<Device[]>(
    "/devices",
    status ? { status } : undefined
  );
}

/**
 * Register a terminal.
 *
 * The device is created `pending` and cannot operate until it is
 * approved. The returned `device_key` is the **only** time it is
 * available.
 */
export function registerDevice(input: {
  device_name: string;
  device_type?: string;
  serial_number?: string | null;
}): Promise<DeviceWithKey> {
  return post<DeviceWithKey>("/devices", {
    device_name: input.device_name,
    device_type: input.device_type ?? "pos",
    serial_number: input.serial_number ?? null,
  });
}

/** Approve a pending terminal, so that it may operate. */
export function approveDevice(
  deviceId: string,
  note?: string | null
): Promise<Device> {
  return post<Device>(`/devices/${deviceId}/approve`, {
    approved_by_note: note ?? null,
  });
}

/**
 * Revoke a terminal.
 *
 * This kills the sessions bound to it and turns its offline permission
 * off. It cannot be undone — the terminal has to be registered again, so
 * that the revocation stays on the record.
 */
export function revokeDevice(
  deviceId: string,
  reason?: string | null
): Promise<Device> {
  return post<Device>(`/devices/${deviceId}/revoke`, {
    reason: reason ?? null,
  });
}

/** Revoke several terminals in one operation. The reason is required. */
export function revokeDevicesBulk(
  deviceIds: string[],
  reason: string
): Promise<BulkRevocationResult> {
  return post<BulkRevocationResult>("/devices/revoke-bulk", {
    device_ids: deviceIds,
    reason,
  });
}

/**
 * Issue a new credential for a terminal.
 *
 * This is for a **key** that was exposed, not for a lost terminal. The
 * terminal keeps its identity and its approval; only the credential
 * changes. The old key is dead the moment the response is written.
 */
export function rotateDeviceKey(deviceId: string): Promise<DeviceWithKey> {
  return post<DeviceWithKey>(`/devices/${deviceId}/rotate-key`, {});
}

/**
 * Turn offline operation on or off for a terminal.
 *
 * Turning it **off** never revokes the device: the terminal stays online
 * and usable, it just cannot trade while the connection is down. That is
 * the difference between "this till should not take money offline" and
 * "this till is gone".
 */
export function setDeviceOffline(
  deviceId: string,
  isOfflineEnabled: boolean,
  reason?: string | null
): Promise<Device> {
  return post<Device>(`/devices/${deviceId}/offline`, {
    is_offline_enabled: isOfflineEnabled,
    reason: reason ?? null,
  });
}
