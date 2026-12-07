/**
 * The devices screen (Phase 8).
 *
 * The screen exists so that the shop's terminals can be registered,
 * approved and revoked. Three things are worth proving:
 *
 * - A device that is registered but **not approved** is shown as
 *   pending, and the approve action is offered.
 * - A **revoked** device offers no approve and no offline toggle — the
 *   revocation is not a status the operator can undo from the screen.
 * - The raw device key is shown **once**, and the dialog that shows it
 *   will not let the operator close it until they have said they have
 *   recorded it.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import type { Device } from "@/lib/api/devices";

const RAW_KEY = "bunotiq-device-key-abcdef0123456789";

function device(overrides: Partial<Device> = {}): Device {
  return {
    id: "11111111-1111-1111-1111-111111111111",
    device_name: "Till 01 — Front Counter",
    device_type: "pos",
    serial_number: "SN-001",
    status: "pending",
    is_offline_enabled: false,
    registered_by: "22222222-2222-2222-2222-222222222222",
    approved_by: null,
    approved_at: null,
    revoked_at: null,
    revocation_reason: null,
    last_seen_at: null,
    created_at: "2026-12-07T09:00:00Z",
    ...overrides,
  };
}

const pending = device();
const active = device({
  id: "33333333-3333-3333-3333-333333333333",
  device_name: "Till 02 — Dispensary",
  status: "active",
  is_offline_enabled: true,
  approved_at: "2026-12-07T10:00:00Z",
});
const revoked = device({
  id: "44444444-4444-4444-4444-444444444444",
  device_name: "Till 03 — Spare",
  status: "revoked",
  revoked_at: "2026-12-07T11:00:00Z",
  revocation_reason: "taken for repair",
});

/**
 * Stub the API.
 *
 * The devices module is mocked wholesale, so the screen talks to the
 * stub rather than to the network — and the assertions are about what
 * the screen does with the answers.
 */
async function stubApi(devices: Device[]) {
  vi.doMock("@/lib/api/devices", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/devices")>(
      "@/lib/api/devices"
    );
    return {
      ...actual,
      listDevices: vi.fn(async () => devices),
      registerDevice: vi.fn(async () => ({ ...pending, device_key: RAW_KEY })),
      approveDevice: vi.fn(async (id: string) =>
        devices.find((item) => item.id === id) ?? active
      ),
      revokeDevice: vi.fn(async (id: string) =>
        devices.find((item) => item.id === id) ?? revoked
      ),
      rotateDeviceKey: vi.fn(async (id: string) => ({
        ...(devices.find((item) => item.id === id) ?? active),
        device_key: RAW_KEY,
      })),
      setDeviceOffline: vi.fn(async (id: string) =>
        devices.find((item) => item.id === id) ?? active
      ),
    };
  });
}

beforeEach(async () => {
  vi.resetModules();
});

afterEach(() => {
  cleanup();
  vi.doUnmock("@/lib/api/devices");
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the devices screen", () => {
  it("lists the terminals and marks the pending one as awaiting approval", async () => {
    await stubApi([pending, active, revoked]);
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/devices/page"
    );
    render(<Page />);

    await waitFor(() => {
      expect(screen.getByText("Till 01 — Front Counter")).toBeTruthy();
    });

    expect(screen.getByText("Till 02 — Dispensary")).toBeTruthy();
    expect(screen.getByText("Till 03 — Spare")).toBeTruthy();

    // The pending device says so, in words rather than in a colour.
    //
    // The assertion is scoped to the table: the filter dropdown carries
    // the same words as its options, so an unscoped query would find
    // two of them.
    const table = screen.getByRole("table");
    expect(within(table).getByText("Pending approval")).toBeTruthy();
    expect(within(table).getByText("Revoked")).toBeTruthy();
    expect(within(table).getByText("Active")).toBeTruthy();
  });

  it("offers approve for a pending device and revoke for a live one", async () => {
    await stubApi([pending, active]);
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/devices/page"
    );
    render(<Page />);

    await waitFor(() => {
      expect(screen.getByText("Till 01 — Front Counter")).toBeTruthy();
    });

    expect(screen.getByRole("button", { name: /approve/i })).toBeTruthy();
    // Two live devices can be revoked: the pending one and the active
    // one.
    expect(screen.getAllByRole("button", { name: /revoke/i })).toHaveLength(2);
  });

  it("offers no approve and no offline toggle for a revoked device", async () => {
    await stubApi([revoked]);
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/devices/page"
    );
    render(<Page />);

    await waitFor(() => {
      expect(screen.getByText("Till 03 — Spare")).toBeTruthy();
    });

    // A revoked device cannot be approved from the screen, and its
    // offline permission cannot be turned back on.
    expect(screen.queryByRole("button", { name: /^approve/i })).toBeNull();
    expect(
      screen.queryByRole("button", { name: /allow offline|stop offline/i })
    ).toBeNull();
    // And it cannot be revoked twice.
    expect(screen.queryByRole("button", { name: /revoke/i })).toBeNull();
  });

  it("shows the device key once and will not let it be dismissed unrecorded", async () => {
    await stubApi([pending]);
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/devices/page"
    );
    render(<Page />);

    await waitFor(() => {
      expect(screen.getByText("Till 01 — Front Counter")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /register device/i }));

    const nameField = screen.getByLabelText(/device name/i);
    fireEvent.change(nameField, {
      target: { value: "Till 04 — New Counter" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^register$/i }));

    // The key is on the screen.
    await waitFor(() => {
      expect(screen.getByTestId("device-key").textContent).toBe(RAW_KEY);
    });

    // And the button that dismisses it is disabled until the operator
    // says they have recorded it.
    const acknowledge = screen.getByRole("button", {
      name: /i have recorded it/i,
    });
    expect(acknowledge).toHaveProperty("disabled", true);

    fireEvent.click(screen.getByRole("checkbox"));
    expect(acknowledge).toHaveProperty("disabled", false);
  });
});
