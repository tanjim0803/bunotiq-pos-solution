"use client";

import type { PermissionGroup } from "@/components/staff/permission-data";
import { PermissionCheckbox } from "@/components/staff/permission-checkbox";

type PermissionGroupPanelProps = {
  group: PermissionGroup;
  checked: Record<string, boolean>;
  onToggle: (id: string, value: boolean) => void;
  onSelectAll: (value: boolean) => void;
};

export function PermissionGroupPanel({
  group,
  checked,
  onToggle,
  onSelectAll,
}: PermissionGroupPanelProps) {
  const Icon = group.icon;
  const allSelected = group.permissions.every(
    (permission) => checked[permission.id]
  );

  return (
    <section className="dash-in overflow-hidden rounded-xl border border-line bg-panel">
      <header className="flex items-center justify-between gap-3 border-b border-line px-5 py-3.5">
        <div className="flex items-center gap-2.5">
          <Icon className="size-[17px] shrink-0 text-strong" strokeWidth={1.9} />
          <h2 className="text-[14px] font-semibold text-strong">
            {group.label}
          </h2>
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
            key={permission.id}
            label={permission.label}
            checked={Boolean(checked[permission.id])}
            onChange={(value) => onToggle(permission.id, value)}
          />
        ))}
      </div>
    </section>
  );
}
