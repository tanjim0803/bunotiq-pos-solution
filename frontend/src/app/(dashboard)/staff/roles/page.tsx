"use client";

/**
 * The roles page.
 *
 * **The roles are the server's.** They come from `GET /roles`, which
 * answers with a bare array of `RoleSummary`. The summary carries the
 * role's **key**, its name, whether it is a system role, whether it is
 * active, and how many permissions it holds — but not the permissions
 * themselves. Those are on the detail route, and the editor reads them
 * when it opens.
 *
 * **The member count is the count this screen can know.** A role does
 * not carry its member count, and the staff list does not carry a
 * role. So the number shown is **the number of roles**, not a made-up
 * headcount.
 *
 * The old page showed five invented roles with invented member counts
 * and invented permission tags, and its cards' row menus had no
 * actions.
 */

import { useMemo, useState } from "react";
import { Plus, ShieldCheck, Users } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import { RowMenu } from "@/components/inventory/row-menu";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { ResourceState } from "@/components/ui/resource-state";
import { AddRoleModal } from "@/components/staff/add-role-modal";
import { RolePermissionsModal } from "@/components/staff/role-permissions-modal";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { deleteRole, listRoles, type Role } from "@/lib/api/staff";

export default function RolesPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [editing, setEditing] = useState<Role | null>(null);
  const [pendingDelete, setPendingDelete] = useState<Role | null>(null);

  const roles = useResource<Role[]>(() => listRoles(), []);

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = roles.data ?? [];
    if (!term) return all;

    return all.filter((role) =>
      [role.name, role.role_key, role.description ?? ""].some((value) =>
        value.toLowerCase().includes(term),
      ),
    );
  }, [roles.data, query]);

  async function remove(role: Role) {
    await deleteRole(role.id);
    roles.reload();
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("staff.roles.title")}
        description={t("staff.roles.subtitle")}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            {t("staff.roles.addRole.button")}
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder={t("staff.roles.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
      </Toolbar>

      <ResourceState
        loading={roles.loading && rows.length === 0}
        error={roles.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("staff.roles.empty")}
        onRetry={roles.reload}
      >
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {rows.map((role) => (
            <article
              key={role.id}
              className="flex flex-col rounded-lg border border-line bg-panel p-5 transition-colors duration-200 hover:border-line-strong hover:bg-panel-raised"
            >
              <div className="flex items-start gap-3">
                <span className="grid size-11 shrink-0 place-items-center rounded-md bg-brand/12 text-brand-strong">
                  <ShieldCheck className="size-[19px]" strokeWidth={1.9} />
                </span>
                <div className="min-w-0 flex-1 pt-0.5">
                  <h2 className="truncate text-[15px] leading-snug font-semibold text-strong">
                    {role.name}
                  </h2>
                  <p className="mt-0.5 font-mono text-[11px] text-faint">
                    {role.role_key}
                  </p>
                </div>
                <RowMenu
                  label={role.name}
                  actions={[
                    {
                      label: t("staff.roles.editPermissions"),
                      onSelect: () => setEditing(role),
                    },
                    // A **system role** cannot be deleted — the server
                    // refuses it — so the action is not offered rather
                    // than offered and then refused.
                    ...(role.is_system
                      ? []
                      : [
                          {
                            label: t("inventory.delete"),
                            destructive: true,
                            onSelect: () => setPendingDelete(role),
                          },
                        ]),
                  ]}
                />
              </div>

              <p className="mt-4 text-[13px] leading-relaxed text-body">
                {role.description ?? "—"}
              </p>

              <div className="mt-auto flex flex-wrap gap-2 pt-5">
                <span className="inline-flex h-6 items-center gap-1.5 rounded-sm border border-line bg-surface-soft px-2 text-[11px] font-medium text-subtle">
                  <Users className="size-3" strokeWidth={1.9} />
                  {role.permission_count} {t("staff.roles.permissions.count")}
                </span>

                {role.is_system ? (
                  <span className="inline-flex h-6 items-center rounded-sm border border-brand/35 bg-brand/10 px-2 text-[11px] font-medium text-brand-strong">
                    {t("staff.roles.system")}
                  </span>
                ) : null}

                {role.is_active ? null : (
                  <span className="inline-flex h-6 items-center rounded-sm border border-line-strong/70 bg-surface-hover px-2 text-[11px] font-medium text-muted-foreground">
                    {t("common.inactive")}
                  </span>
                )}
              </div>
            </article>
          ))}
        </div>
      </ResourceState>

      <AddRoleModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={roles.reload}
      />

      <RolePermissionsModal
        open={editing !== null}
        onClose={() => setEditing(null)}
        role={editing}
        onSaved={roles.reload}
      />

      <ConfirmDialog
        open={pendingDelete !== null}
        onClose={() => setPendingDelete(null)}
        name={pendingDelete?.name ?? ""}
        onConfirm={async () => {
          if (!pendingDelete) return;
          await remove(pendingDelete);
        }}
      />
    </div>
  );
}
