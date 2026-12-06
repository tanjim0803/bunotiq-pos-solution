"use client";

/**
 * The prescription history.
 *
 * The history is the **audit trail** for the prescribing group — the
 * rows the server wrote when a prescription was created, updated,
 * dispensed or expired. It is the honest source for "what happened":
 * a hand-written mock of events is a claim about the past that the
 * database may contradict.
 *
 * The trail is **append-only**. A row cannot be edited or removed, so
 * what is shown here is what happened.
 *
 * The filter is by **action**, using the server's own action codes
 * (`prescription.created`, `prescription.updated`,
 * `dispensing.completed`, `prescription.expired`).
 */

import { useMemo, useState } from "react";
import { PageHeader } from "@/components/layout/page-header";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { listAuditLogs, type AuditLog } from "@/lib/api/audit";
import { formatDateTime } from "@/lib/format";

/** The tone an action wears. */
function toneForAction(action: string): StatusTone {
  if (action === "dispensing.completed") return "positive";
  if (action === "prescription.expired") return "neutral";
  if (action === "prescription.created") return "info";
  if (action === "prescription.updated") return "warning";
  return "neutral";
}

/** The four prescription actions the trail records. */
const ACTIONS = [
  "prescription.created",
  "prescription.updated",
  "dispensing.completed",
  "prescription.expired",
] as const;

export default function PrescriptionHistoryPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");
  const [action, setAction] = useState("all");

  const trail = useResource<AuditLog[]>(
    () => listAuditLogs({ limit: 200 }),
    [],
  );

  const all = useMemo(() => trail.data ?? [], [trail.data]);

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();

    return all.filter((row) => {
      const matchesAction = action === "all" || row.action === action;
      if (!matchesAction) return false;
      if (!term) return true;

      const after = row.after_data ?? {};
      const number = String(after.prescription_number ?? "");
      const patient = String(after.patient_name ?? "");

      return (
        number.toLowerCase().includes(term) ||
        patient.toLowerCase().includes(term) ||
        row.action.toLowerCase().includes(term)
      );
    });
  }, [all, query, action]);

  const columns: TableColumn<AuditLog>[] = [
    {
      header: t("prescriptions.history.action"),
      cell: (row) => (
        <StatusBadge tone={toneForAction(row.action)}>
          {t(`prescriptions.history.action.${row.action}`) || row.action}
        </StatusBadge>
      ),
    },
    {
      header: t("prescriptions.number"),
      cell: (row) => {
        const number = row.after_data?.prescription_number;
        return (
          <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
            {typeof number === "string" ? number : "—"}
          </span>
        );
      },
    },
    {
      header: t("prescriptions.patient"),
      cell: (row) => {
        const patient = row.after_data?.patient_name;
        return (
          <span className="text-[13px] whitespace-nowrap text-body">
            {typeof patient === "string" ? patient : "—"}
          </span>
        );
      },
    },
    {
      header: t("prescriptions.history.actor"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {row.actor_role ?? "—"}
        </span>
      ),
    },
    {
      header: t("prescriptions.history.reason"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-muted-foreground">
          {row.reason ?? "—"}
        </span>
      ),
    },
    {
      header: t("prescriptions.issueDate"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDateTime(row.occurred_at)}
        </span>
      ),
    },
  ];

  const actionOptions = [
    { value: "all", label: t("common.all") },
    ...ACTIONS.map((value) => ({
      value,
      label: t(`prescriptions.history.action.${value}`) || value,
    })),
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("prescriptions.history.title")}
        description={t("prescriptions.history.subtitle")}
      />

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("prescriptions.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("prescriptions.history.action")}
          options={actionOptions}
          value={action}
          onChange={setAction}
          className="sm:w-[220px]"
        />
      </Toolbar>

      <ResourceState
        loading={trail.loading}
        error={trail.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("prescriptions.history.empty")}
        onRetry={trail.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(row) => row.id}
          minWidth="min-w-[960px]"
          emptyMessage={t("prescriptions.history.empty")}
        />
      </ResourceState>
    </div>
  );
}
