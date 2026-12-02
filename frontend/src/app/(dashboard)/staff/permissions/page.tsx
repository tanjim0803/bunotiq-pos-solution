"use client";

import { useState } from "react";
import { Save } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { cn } from "@/lib/utils";
import {
  permissionGroups,
  permissionRoles,
  rolePermissionDefaults,
  type PermissionGroup,
} from "@/components/staff/permission-data";
import { PermissionGroupPanel } from "@/components/staff/permission-group";

const allPermissionIds = permissionGroups.flatMap((group) =>
  group.permissions.map((permission) => permission.id)
);

type PermissionState = Record<string, Record<string, boolean>>;

function buildInitialState(): PermissionState {
  return Object.fromEntries(
    permissionRoles.map((role) => {
      const enabled = new Set(rolePermissionDefaults[role.id] ?? []);
      return [
        role.id,
        Object.fromEntries(
          allPermissionIds.map((id) => [id, enabled.has(id)])
        ),
      ];
    })
  );
}

export default function PermissionsPage() {
  const [activeRole, setActiveRole] = useState(permissionRoles[0].id);
  const [state, setState] = useState<PermissionState>(buildInitialState);

  const current = state[activeRole];

  function togglePermission(id: string, value: boolean) {
    setState((prev) => ({
      ...prev,
      [activeRole]: { ...prev[activeRole], [id]: value },
    }));
  }

  function selectGroup(group: PermissionGroup, value: boolean) {
    setState((prev) => ({
      ...prev,
      [activeRole]: {
        ...prev[activeRole],
        ...Object.fromEntries(
          group.permissions.map((permission) => [permission.id, value])
        ),
      },
    }));
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Permissions"
        description="Configure role-based access control"
        actions={
          <ActionButton variant="primary">
            <Save className="size-4" strokeWidth={2} />
            Save Changes
          </ActionButton>
        }
      />

      <div className="dash-in rounded-xl border border-line bg-panel p-5">
        <p className="text-[12.5px] font-medium text-subtle">Select Role</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {permissionRoles.map((role) => {
            const active = role.id === activeRole;
            return (
              <button
                key={role.id}
                type="button"
                aria-pressed={active}
                onClick={() => setActiveRole(role.id)}
                className={cn(
                  "inline-flex h-9 items-center rounded-lg border px-4 text-[12.5px] font-medium whitespace-nowrap transition-colors outline-none focus-visible:ring-2 focus-visible:ring-brand/40",
                  active
                    ? "border-brand bg-brand text-brand-ink"
                    : "border-line bg-panel-raised text-body hover:border-line-strong hover:bg-surface-hover hover:text-foreground"
                )}
              >
                {role.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="space-y-4">
        {permissionGroups.map((group) => (
          <PermissionGroupPanel
            key={group.id}
            group={group}
            checked={current}
            onToggle={togglePermission}
            onSelectAll={(value) => selectGroup(group, value)}
          />
        ))}
      </div>
    </div>
  );
}
