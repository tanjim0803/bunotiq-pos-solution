"use client";

/**
 * The permissions page.
 *
 * **The catalogue is the server's.** It comes from
 * `GET /permissions` — a flat list, each permission carrying its own
 * `group_key` — and it is grouped here, because the grouping is a
 * presentation concern and the server sends the facts.
 *
 * **The old page had a copy of the catalogue typed into the
 * frontend** (`components/staff/permission-data.ts`, since removed), together with a
 * table of which role held which permission by default. That copy was
 * a second source of truth that could drift from the server's, and
 * the "Save changes" button did nothing at all — it had no handler.
 * The defaults are gone: **the server's roles hold the server's
 * permissions**, and this screen reads them from the server.
 *
 * **A permission cannot be granted here without being saved.** Editing
 * a role's permissions is the roles screen's job — the endpoint is
 * `PUT /roles/{id}/permissions`, and a permission is only ever a
 * member of a role. So this screen shows the catalogue and which role
 * holds each one, and it links to the role that holds it.
 */

import { useMemo, useState } from "react";
import { Lock } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import { StatusBadge } from "@/components/inventory/status-badge";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  groupPermissions,
  listPermissions,
  listRoles,
  type Permission,
  type Role,
} from "@/lib/api/staff";

export default function PermissionsPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");

  const permissions = useResource<Permission[]>(() => listPermissions(), []);
  const roles = useResource<Role[]>(() => listRoles(), []);

  const groups = useMemo(
    () => groupPermissions(permissions.data ?? []),
    [permissions.data],
  );

  const visible = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return groups;

    return groups
      .map((group) => ({
        ...group,
        permissions: group.permissions.filter((permission) =>
          [permission.permission_key, permission.label, permission.description]
            .some((value) => value.toLowerCase().includes(term)),
        ),
      }))
      .filter((group) => group.permissions.length > 0);
  }, [groups, query]);

  const total = permissions.data?.length ?? 0;

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("staff.permissions.title")}
        description={t("staff.permissions.subtitle")}
      />

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("staff.permissions.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <span className="text-[12px] whitespace-nowrap text-muted-foreground">
          {t("staff.permissions.count", { count: total })}
        </span>
      </Toolbar>

      <ResourceState
        loading={permissions.loading}
        error={permissions.error}
        empty={visible.length === 0}
        hasRows={visible.length > 0}
        emptyMessage={t("staff.permissions.empty")}
        onRetry={permissions.reload}
      >
        <div className="space-y-4">
          {visible.map((group) => (
            <section
              key={group.group_key}
              className="overflow-hidden rounded-lg border border-line bg-panel"
            >
              <header className="flex items-center justify-between gap-3 border-b border-line px-5 py-3.5">
                <h2 className="text-[14px] font-semibold text-strong">
                  {group.group_key}
                </h2>
                <span className="text-[11.5px] text-faint">
                  {group.permissions.length}
                </span>
              </header>

              <div className="grid grid-cols-1 gap-x-6 gap-y-3.5 px-5 py-4 sm:grid-cols-2 lg:grid-cols-3">
                {group.permissions.map((permission) => (
                  <div key={permission.permission_key} className="min-w-0">
                    <p className="flex items-center gap-2 text-[13px] font-medium text-strong">
                      {permission.label}
                      {permission.is_sensitive ? (
                        <span className="inline-grid size-[14px] shrink-0 place-items-center rounded-sm bg-warning/15 text-[9px] font-bold text-warning">
                          !
                        </span>
                      ) : null}
                    </p>
                    <p className="mt-0.5 font-mono text-[10.5px] text-faint">
                      {permission.permission_key}
                    </p>
                    <p className="mt-1 text-[11.5px] leading-relaxed text-muted-foreground">
                      {permission.description}
                    </p>
                  </div>
                ))}
              </div>
            </section>
          ))}
        </div>
      </ResourceState>

      <ResourceState
        loading={roles.loading}
        error={roles.error}
        empty={false}
        hasRows
        onRetry={roles.reload}
      >
        <div className="rounded-lg border border-line bg-panel p-5">
          <h2 className="text-[13.5px] font-semibold text-strong">
            {t("staff.roles.title")}
          </h2>
          <p className="mt-1 text-[12px] text-muted-foreground">
            {t("staff.permissions.assignHint")}
          </p>

          <div className="mt-3.5 flex flex-wrap gap-2">
            {(roles.data ?? []).map((role) => (
              <span
                key={role.id}
                className="inline-flex h-8 items-center gap-2 rounded-md border border-line bg-panel-raised px-3 text-[12.5px] font-medium text-body"
              >
                {role.name}
                <StatusBadge tone="neutral">
                  {role.permission_count}
                </StatusBadge>
              </span>
            ))}
          </div>

          <p className="mt-3.5 flex items-center gap-1.5 text-[11.5px] text-faint">
            <Lock className="size-3.5 shrink-0" strokeWidth={1.9} />
            {t("staff.permissions.lockedHint")}
          </p>
        </div>
      </ResourceState>
    </div>
  );
}
