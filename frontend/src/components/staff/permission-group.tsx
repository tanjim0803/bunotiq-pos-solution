"use client";

import type { LucideIcon } from "lucide-react";
import { PermissionCheckbox } from "@/components/staff/permission-checkbox";

/**
 * One group of permissions, as the server's catalogue groups them.
 *
 * The **key** is the permission's own identifier — `sales.void`, not a
 * number the frontend made up. The checkbox is keyed on it because
 * that is the string the server is sent when a role's permissions are
 * replaced.
 */
export type PermissionGroup = {
  /** The group's key, from the permission's own prefix. */
  group_key: string;
  /** The label shown on the group. */
  label: string;
  /** The icon shown beside the group. */
  icon?: LucideIcon;
  permissions: {
    /** The permission key — `inventory.manage_batches`. */
    permission_key: string;
    label: string;
    description: string;
    is_sensitive: boolean;
  }[];
};

type PermissionGroupPanelProps = {
  group: PermissionGroup;
  /** Which permissions are checked, keyed by permission key. */
  checked: Record<string, boolean>;
  onToggle: (permissionKey: string, value: boolean) => void;
  onSelectAll: (value: boolean) => void;
};

export function PermissionGroupPanel({
  group,
  checked,
  onToggle,
  onSelectAll,
}: PermissionGroupPanelProps) {
  const Icon = group.icon;

  const allSelected =
    group.permissions.length > 0 &&
    group.permissions.every(
      (permission) => checked[permission.permission_key],
    );

  return (
    <section className="overflow-hidden rounded-lg border border-line bg-panel">
      <header className="flex items-center justify-between gap-3 border-b border-line px-5 py-3.5">
        <div className="flex items-center gap-2.5">
          {Icon ? (
            <Icon className="size-[17px] shrink-0 text-strong" strokeWidth={1.9} />
          ) : null}
          <h2 className="text-[14px] font-semibold text-strong">
            {group.label}
          </h2>
          <span className="text-[11.5px] text-faint">
            {group.permissions.length}
          </span>
        </div>
        <button
          type="button"
          onClick={() => onSelectAll(!allSelected)}
          className="rounded-md px-1.5 py-0.5 text-[11.5px] font-medium text-subtle transition-colors hover:text-brand-strong focus-visible:ring-2 focus-visible:ring-brand/40 focus-visible:outline-none"
        >
          {allSelected ? "Clear All" : "Select All"}
        </button>
      </header>

      <div className="grid grid-cols-1 gap-x-6 gap-y-3.5 px-5 py-4 sm:grid-cols-2 lg:grid-cols-3">
        {group.permissions.map((permission) => (
          <PermissionCheckbox
            key={permission.permission_key}
            label={permission.label}
            title={permission.description}
            sensitive={permission.is_sensitive}
            checked={Boolean(checked[permission.permission_key])}
            onChange={(value) => onToggle(permission.permission_key, value)}
          />
        ))}
      </div>
    </section>
  );
}
