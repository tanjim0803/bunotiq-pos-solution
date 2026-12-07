"use client";

/**
 * The devices screen.
 *
 * The shop's terminals, and what each of them may do. A terminal that is
 * registered but **not approved** is inert: it can be seen, it cannot
 * sync and it cannot sell. A terminal that is **revoked** is denied at the
 * door and its staff sessions are killed with it.
 *
 * **The device key is shown once.** It appears here, at registration and
 * at key rotation, and nowhere else — the server keeps only a hash. The
 * dialog that shows it does not let the operator close it until they have
 * said they have recorded it.
 */

import { useMemo, useState } from "react";
import {
  CheckCircle2,
  KeyRound,
  MonitorSmartphone,
  Plus,
  RefreshCw,
  ShieldCheck,
  ShieldOff,
  Wifi,
  WifiOff,
} from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { ResourceState } from "@/components/ui/resource-state";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import { DeviceKeyDialog } from "@/components/devices/device-key-dialog";
import {
  RegisterDeviceDialog,
  type RegisterDeviceInput,
} from "@/components/devices/register-device-dialog";
import { RevokeDeviceDialog } from "@/components/devices/revoke-device-dialog";
import { useAction, useList } from "@/hooks/use-resource";
import {
  approveDevice,
  listDevices,
  registerDevice,
  revokeDevice,
  rotateDeviceKey,
  setDeviceOffline,
  type Device,
  type DeviceStatus,
} from "@/lib/api/devices";

const statusTones: Record<DeviceStatus, StatusTone> = {
  active: "positive",
  pending: "warning",
  revoked: "negative",
};

const statusLabels: Record<DeviceStatus, string> = {
  active: "Active",
  pending: "Pending approval",
  revoked: "Revoked",
};

const statusOptions = [
  { value: "all", label: "All statuses" },
  { value: "active", label: "Active" },
  { value: "pending", label: "Pending approval" },
  { value: "revoked", label: "Revoked" },
];

/** How the moment is written on the screen. */
function formatMoment(value: string | null): string {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "—";
  return parsed.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export default function DevicesPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");

  const [registerOpen, setRegisterOpen] = useState(false);
  const [revokeTarget, setRevokeTarget] = useState<Device | null>(null);
  const [revealedKey, setRevealedKey] = useState<{
    deviceName: string;
    deviceKey: string;
  } | null>(null);

  const devices = useList<Device[]>(() => listDevices(), []);
  const action = useAction();

  const rows = useMemo(() => {
    const all = devices.data ?? [];
    const term = query.trim().toLowerCase();

    return all.filter((device) => {
      const matchesStatus =
        status === "all" || device.status === (status as DeviceStatus);
      const matchesQuery =
        term.length === 0 ||
        device.device_name.toLowerCase().includes(term) ||
        device.device_type.toLowerCase().includes(term) ||
        (device.serial_number ?? "").toLowerCase().includes(term);

      return matchesStatus && matchesQuery;
    });
  }, [devices.data, query, status]);

  async function handleRegister(input: RegisterDeviceInput) {
    // The registration response carries the raw key. It is captured here
    // rather than discarded, because this is the **only** time it is
    // available: the server keeps only its hash.
    const created = await action.runForResult(() => registerDevice(input));
    if (!created) return false;

    setRevealedKey({
      deviceName: created.device_name,
      deviceKey: created.device_key,
    });
    devices.reload();
    return true;
  }

  async function handleApprove(device: Device) {
    await action.run(() => approveDevice(device.id));
    devices.reload();
  }

  async function handleRevoke(reason: string) {
    if (!revokeTarget) return true;
    const failure = await action.run(() =>
      revokeDevice(revokeTarget.id, reason || null)
    );
    if (failure) return false;
    setRevokeTarget(null);
    devices.reload();
    return true;
  }

  async function handleRotateKey(device: Device) {
    // The rotation response carries the new key, and the old key is dead
    // the moment the response is written. It is shown once, exactly as at
    // registration.
    const rotated = await action.runForResult(() => rotateDeviceKey(device.id));
    if (!rotated) return;

    setRevealedKey({
      deviceName: rotated.device_name,
      deviceKey: rotated.device_key,
    });
    devices.reload();
  }

  async function handleOfflineToggle(device: Device) {
    await action.run(() =>
      setDeviceOffline(device.id, !device.is_offline_enabled)
    );
    devices.reload();
  }

  const columns: TableColumn<Device>[] = [
    {
      header: "Device",
      cell: (device) => (
        <div className="flex items-center gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-md bg-brand/10 text-brand-strong ring-1 ring-brand/15">
            <MonitorSmartphone className="size-4" strokeWidth={1.9} />
          </span>
          <span className="min-w-0">
            <span className="block text-[13px] leading-snug font-medium whitespace-nowrap text-strong">
              {device.device_name}
            </span>
            <span className="mt-0.5 block text-[11.5px] whitespace-nowrap text-faint">
              {device.device_type}
              {device.serial_number ? ` · ${device.serial_number}` : ""}
            </span>
          </span>
        </div>
      ),
    },
    {
      header: "Status",
      cell: (device) => (
        <StatusBadge tone={statusTones[device.status]}>
          {statusLabels[device.status]}
        </StatusBadge>
      ),
    },
    {
      header: "Offline",
      cell: (device) =>
        device.status === "revoked" ? (
          <span className="text-[12.5px] text-faint">—</span>
        ) : (
          <span className="inline-flex items-center gap-1.5 text-[12.5px] whitespace-nowrap text-body">
            {device.is_offline_enabled ? (
              <>
                <Wifi className="size-3.5" strokeWidth={2} aria-hidden="true" />
                Allowed
              </>
            ) : (
              <>
                <WifiOff className="size-3.5" strokeWidth={2} aria-hidden="true" />
                Not allowed
              </>
            )}
          </span>
        ),
    },
    {
      header: "Last seen",
      cell: (device) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {formatMoment(device.last_seen_at)}
        </span>
      ),
    },
    {
      header: "Approved",
      cell: (device) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {formatMoment(device.approved_at)}
        </span>
      ),
    },
    {
      header: "Actions",
      align: "right",
      cell: (device) => (
        <div className="flex items-center justify-end gap-1.5">
          {device.status === "pending" ? (
            <ActionButton
              variant="soft"
              size="sm"
              onClick={() => void handleApprove(device)}
              disabled={action.busy}
            >
              <CheckCircle2 className="size-3.5" strokeWidth={2.1} />
              Approve
            </ActionButton>
          ) : null}

          {device.status === "active" ? (
            <>
              <ActionButton
                variant="outline"
                size="sm"
                onClick={() => void handleOfflineToggle(device)}
                disabled={action.busy}
                title={
                  device.is_offline_enabled
                    ? "Stop this terminal trading while the network is down"
                    : "Let this terminal trade while the network is down"
                }
              >
                {device.is_offline_enabled ? (
                  <WifiOff className="size-3.5" strokeWidth={2} />
                ) : (
                  <Wifi className="size-3.5" strokeWidth={2} />
                )}
                {device.is_offline_enabled ? "Stop offline" : "Allow offline"}
              </ActionButton>

              <ActionButton
                variant="outline"
                size="sm"
                onClick={() => void handleRotateKey(device)}
                disabled={action.busy}
                title="Issue a new key for this terminal"
              >
                <KeyRound className="size-3.5" strokeWidth={2} />
                Rotate key
              </ActionButton>
            </>
          ) : null}

          {device.status !== "revoked" ? (
            <ActionButton
              variant="outline"
              size="sm"
              onClick={() => setRevokeTarget(device)}
              disabled={action.busy}
              title="Revoke this terminal and end its sessions"
            >
              <ShieldOff className="size-3.5" strokeWidth={2} />
              Revoke
            </ActionButton>
          ) : null}
        </div>
      ),
    },
  ];

  const counts = useMemo(() => {
    const all = devices.data ?? [];
    return {
      total: all.length,
      active: all.filter((device) => device.status === "active").length,
      pending: all.filter((device) => device.status === "pending").length,
    };
  }, [devices.data]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Devices"
        description="The shop's terminals. A registered device cannot trade until it is approved, and a revoked device is denied at the door."
        actions={
          <>
            <ActionButton
              variant="outline"
              onClick={devices.reload}
              disabled={devices.loading}
            >
              <RefreshCw className="size-4" strokeWidth={1.9} />
              Refresh
            </ActionButton>
            <ActionButton
              variant="primary"
              onClick={() => setRegisterOpen(true)}
            >
              <Plus className="size-4" strokeWidth={2.2} />
              Register device
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <SummaryTile
          label="Registered"
          value={counts.total}
          icon={MonitorSmartphone}
          tone="brand"
        />
        <SummaryTile
          label="Active"
          value={counts.active}
          icon={ShieldCheck}
          tone="positive"
        />
        <SummaryTile
          label="Awaiting approval"
          value={counts.pending}
          icon={KeyRound}
          tone="warning"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search devices..."
          value={query}
          onChange={setQuery}
        />
        <Select
          ariaLabel="Filter devices by status"
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="sm:w-[180px]"
        />
      </Toolbar>

      <ResourceState
        loading={devices.loading}
        error={devices.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={
          devices.data && devices.data.length > 0
            ? "No devices match your search."
            : "No devices are registered yet."
        }
        onRetry={devices.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(device) => device.id}
          minWidth="min-w-[980px]"
          emptyMessage="No devices match your search."
        />
      </ResourceState>

      {action.error ? (
        <p
          role="alert"
          className="rounded-md border border-negative/25 bg-negative/[0.05] px-3 py-2 text-[12.5px] text-negative"
        >
          {action.error.message}
        </p>
      ) : null}

      <RegisterDeviceDialog
        open={registerOpen}
        onClose={() => setRegisterOpen(false)}
        onSubmit={handleRegister}
        busy={action.busy}
        error={action.error?.message ?? null}
      />

      <RevokeDeviceDialog
        open={revokeTarget !== null}
        deviceName={revokeTarget?.device_name ?? ""}
        onClose={() => setRevokeTarget(null)}
        onSubmit={handleRevoke}
        busy={action.busy}
        error={action.error?.message ?? null}
      />

      <DeviceKeyDialog
        open={revealedKey !== null}
        deviceName={revealedKey?.deviceName ?? ""}
        deviceKey={revealedKey?.deviceKey ?? ""}
        onClose={() => setRevealedKey(null)}
      />
    </div>
  );
}

/** A small count tile, in the shape the other screens use. */
function SummaryTile({
  label,
  value,
  icon: Icon,
  tone,
}: {
  label: string;
  value: number;
  icon: typeof MonitorSmartphone;
  tone: "brand" | "positive" | "warning";
}) {
  const tones = {
    brand: "bg-brand/10 text-brand-strong ring-brand/15",
    positive: "bg-positive/10 text-positive ring-positive/20",
    warning: "bg-warning/10 text-warning ring-warning/20",
  };

  return (
    <div className="flex items-center gap-3 rounded-lg border border-line bg-panel px-4 py-3.5">
      <span
        className={`grid size-9 shrink-0 place-items-center rounded-md ring-1 ${tones[tone]}`}
      >
        <Icon className="size-4" strokeWidth={1.9} aria-hidden="true" />
      </span>
      <span className="min-w-0">
        <span className="block text-[19px] leading-tight font-medium text-strong">
          {value}
        </span>
        <span className="block text-[11.5px] whitespace-nowrap text-faint">
          {label}
        </span>
      </span>
    </div>
  );
}
