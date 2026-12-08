"use client";

/**
 * The staff list.
 *
 * **The list is the server's.** It comes from `GET /staff`, which
 * answers with a bare array of `StaffSummary`. The server supports one
 * filter — `status` — and no pagination, so the search is done here,
 * on the rows the server sent.
 *
 * **A staff row has no role on it.** The summary carries thirteen
 * fields and none of them is a role: a member's roles are on the
 * **detail** route, which needs `settings.manage_staff`. So the role
 * column is gone, and with it the role filter — a filter that could
 * only ever match the roles typed into the frontend would be a filter
 * that silently returns the wrong rows.
 *
 * The old page showed seven invented members with invented roles,
 * departments and join dates, and its row menu had no actions at all.
 */

import { useMemo, useState } from "react";
import { Download, Plus, Shield, UserCheck, UserX } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { StaffStat } from "@/components/staff/staff-stat";
import {
  StaffAvatar,
  type StaffAvatarTone,
} from "@/components/staff/staff-avatar";
import { AddMemberModal } from "@/components/staff/add-member-modal";
import { StaffStatusModal } from "@/components/staff/staff-status-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { listStaff, type StaffMember } from "@/lib/api/staff";
import { formatDate } from "@/lib/format";

/** The badge a member's status wears. */
const statusTones: Record<string, "positive" | "neutral" | "negative"> = {
  active: "positive",
  inactive: "neutral",
  disabled: "negative",
};

/**
 * The avatar's colour, derived from the member's own code.
 *
 * The tone is a **stable** function of the member's id, so the same
 * person is the same colour on every screen and after every reload.
 */
function toneFor(id: string): StaffAvatarTone {
  const tones: StaffAvatarTone[] = [
    "green",
    "blue",
    "amber",
    "violet",
    "rose",
    "cyan",
  ];

  let hash = 0;
  for (let index = 0; index < id.length; index += 1) {
    hash = (hash * 31 + id.charCodeAt(index)) >>> 0;
  }

  return tones[hash % tones.length];
}

export default function StaffMembersPage() {
  const { t, locale } = useMessages();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [addOpen, setAddOpen] = useState(false);
  const [pendingStatus, setPendingStatus] = useState<StaffMember | null>(null);

  const staff = useResource<StaffMember[]>(
    () => listStaff(status === "all" ? undefined : { status: status as "active" }),
    [status],
  );

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = staff.data ?? [];
    if (!term) return all;

    return all.filter((member) =>
      [
        member.full_name,
        member.email,
        member.staff_code,
        member.username ?? "",
        member.phone ?? "",
      ].some((value) => value.toLowerCase().includes(term)),
    );
  }, [staff.data, query]);

  const statusOptions = [
    { value: "all", label: t("common.all") },
    { value: "active", label: t("common.active") },
    { value: "inactive", label: t("common.inactive") },
    { value: "disabled", label: t("staff.status.disabled") },
  ];

  const columns: TableColumn<StaffMember>[] = [
    {
      header: t("staff.member"),
      cell: (member) => (
        <div className="flex items-center gap-3">
          <StaffAvatar name={member.full_name} tone={toneFor(member.id)} />
          <span className="min-w-0">
            <span className="block text-[13px] leading-snug font-medium whitespace-nowrap text-strong">
              {member.full_name}
            </span>
            <span className="mt-0.5 block text-[11.5px] whitespace-nowrap text-faint">
              {member.email}
            </span>
          </span>
        </div>
      ),
    },
    {
      header: t("staff.code"),
      cell: (member) => (
        <span className="font-mono text-[11.5px] whitespace-nowrap text-body">
          {member.staff_code}
        </span>
      ),
    },
    {
      header: t("common.phone"),
      cell: (member) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {member.phone ?? "—"}
        </span>
      ),
    },
    {
      header: t("common.status"),
      align: "center",
      cell: (member) => (
        <StatusBadge tone={statusTones[member.status] ?? "neutral"}>
          {t(`staff.status.${member.status}`)}
        </StatusBadge>
      ),
    },
    {
      header: t("staff.joined"),
      cell: (member) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {formatDate(member.created_at, locale)}
        </span>
      ),
    },
    {
      header: t("common.actions"),
      align: "right",
      cell: (member) => (
        <RowMenu
          label={member.full_name}
          actions={[
            {
              label: t("staff.changeStatus"),
              onSelect: () => setPendingStatus(member),
            },
          ]}
        />
      ),
    },
  ];

  const activeCount = (staff.data ?? []).filter(
    (member) => member.status === "active",
  ).length;
  const inactiveCount = (staff.data ?? []).filter(
    (member) => member.status === "inactive",
  ).length;
  const ownerCount = (staff.data ?? []).filter(
    (member) => member.is_owner,
  ).length;

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("staff.title")}
        description={t("staff.subtitle")}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              {t("reports.export")}
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              {t("staff.addMember.button")}
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StaffStat
          label={t("common.active")}
          value={activeCount}
          icon={UserCheck}
          tone="positive"
        />
        <StaffStat
          label={t("common.inactive")}
          value={inactiveCount}
          icon={UserX}
          tone="negative"
        />
        <StaffStat
          label={t("staff.owners")}
          value={ownerCount}
          icon={Shield}
          tone="brand"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("staff.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("common.status")}
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="sm:w-[160px]"
        />
      </Toolbar>

      <ResourceState
        loading={staff.loading && rows.length === 0}
        error={staff.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("staff.empty")}
        onRetry={staff.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(member) => member.id}
          minWidth="min-w-[900px]"
          emptyMessage={t("staff.empty")}
        />
      </ResourceState>

      <AddMemberModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={staff.reload}
      />

      <StaffStatusModal
        open={pendingStatus !== null}
        onClose={() => setPendingStatus(null)}
        member={pendingStatus}
        onSaved={staff.reload}
      />
    </div>
  );
}
