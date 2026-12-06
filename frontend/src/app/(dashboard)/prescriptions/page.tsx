"use client";

/**
 * The prescriptions page.
 *
 * **The list carries no PHI (DEC-9).** The server's
 * `PrescriptionListItem` has no `patient_age`, no `patient_gender`, no
 * `clinical_notes` and no `diagnosed_condition` attribute at all, so
 * the list cannot show them — not even as an em dash, because an em
 * dash would say "there is no note" to a reader who may not know there
 * is one. The patient **name** is not PHI and is shown.
 *
 * The status vocabulary is the server's: `draft`, `received`,
 * `partially_dispensed`, `dispensed`, `cancelled`, `expired`.
 */

import { useMemo, useState } from "react";
import { Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { CustomerStat } from "@/components/customers/customer-stat";
import { AddPrescriptionModal } from "@/components/prescriptions/add-prescription-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  listPrescriptions,
  type PrescriptionListItem,
} from "@/lib/api/prescriptions";
import { formatDate } from "@/lib/format";

/** The tone a prescription status wears. */
function toneForStatus(status: string): StatusTone {
  switch (status) {
    case "received":
      return "info";
    case "partially_dispensed":
      return "warning";
    case "dispensed":
      return "positive";
    case "cancelled":
      return "negative";
    case "expired":
      return "neutral";
    default:
      return "neutral";
  }
}

/** The tone a priority wears. */
function toneForPriority(priority: string): StatusTone {
  switch (priority) {
    case "urgent":
      return "warning";
    case "critical":
      return "negative";
    default:
      return "neutral";
  }
}

export default function PrescriptionsPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [addOpen, setAddOpen] = useState(false);

  const prescriptions = useResource<PrescriptionListItem[]>(
    () => listPrescriptions({ page_size: 100 }),
    [],
  );

  const all = useMemo(() => prescriptions.data ?? [], [prescriptions.data]);

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();

    return all.filter((prescription) => {
      const matchesStatus =
        status === "all" || prescription.status === status;
      if (!matchesStatus) return false;
      if (!term) return true;

      return (
        prescription.prescription_number.toLowerCase().includes(term) ||
        prescription.patient_name.toLowerCase().includes(term) ||
        (prescription.doctor_name ?? "").toLowerCase().includes(term)
      );
    });
  }, [all, query, status]);

  const pending = all.filter(
    (prescription) =>
      prescription.status === "received" ||
      prescription.status === "partially_dispensed",
  );
  const dispensed = all.filter(
    (prescription) => prescription.status === "dispensed",
  );
  const expired = all.filter(
    (prescription) => prescription.status === "expired",
  );

  const columns: TableColumn<PrescriptionListItem>[] = [
    {
      header: t("prescriptions.number"),
      cell: (prescription) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
          {prescription.prescription_number}
        </span>
      ),
    },
    {
      header: t("prescriptions.patient"),
      cell: (prescription) => (
        <span className="text-[13px] whitespace-nowrap text-body">
          {prescription.patient_name}
        </span>
      ),
    },
    {
      header: t("prescriptions.doctor"),
      cell: (prescription) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {prescription.doctor_name ?? "—"}
        </span>
      ),
    },
    {
      header: t("prescriptions.itemCount"),
      align: "center",
      cell: (prescription) => (
        <span className="text-[13px] whitespace-nowrap tabular-nums">
          <span className="font-semibold text-strong">
            {prescription.dispensed_item_count}
          </span>
          <span className="text-subtle"> / {prescription.item_count}</span>
        </span>
      ),
    },
    {
      header: t("prescriptions.priority"),
      align: "center",
      cell: (prescription) => (
        <StatusBadge tone={toneForPriority(prescription.priority)}>
          {t(`prescriptions.priority.${prescription.priority}`) ||
            prescription.priority}
        </StatusBadge>
      ),
    },
    {
      header: t("prescriptions.issueDate"),
      cell: (prescription) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDate(prescription.issue_date)}
        </span>
      ),
    },
    {
      header: t("prescriptions.validUntil"),
      cell: (prescription) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDate(prescription.valid_until)}
        </span>
      ),
    },
    {
      header: t("prescriptions.status"),
      align: "center",
      cell: (prescription) => (
        <StatusBadge tone={toneForStatus(prescription.status)}>
          {t(`prescriptions.status.${prescription.status}`) ||
            prescription.status}
        </StatusBadge>
      ),
    },
  ];

  const statusOptions = [
    { value: "all", label: t("common.all") },
    { value: "draft", label: t("prescriptions.status.draft") },
    { value: "received", label: t("prescriptions.status.received") },
    {
      value: "partially_dispensed",
      label: t("prescriptions.status.partially_dispensed"),
    },
    { value: "dispensed", label: t("prescriptions.status.dispensed") },
    { value: "cancelled", label: t("prescriptions.status.cancelled") },
    { value: "expired", label: t("prescriptions.status.expired") },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("prescriptions.title")}
        description={t("prescriptions.subtitle")}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            {t("prescriptions.add")}
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <CustomerStat
          label={t("prescriptions.status.received")}
          value={pending.length}
          tone="warning"
        />
        <CustomerStat
          label={t("prescriptions.status.dispensed")}
          value={dispensed.length}
          tone="positive"
        />
        <CustomerStat
          label={t("prescriptions.status.expired")}
          value={expired.length}
          tone="neutral"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("prescriptions.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("prescriptions.status")}
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="sm:w-[190px]"
        />
      </Toolbar>

      <ResourceState
        loading={prescriptions.loading}
        error={prescriptions.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("prescriptions.empty")}
        onRetry={prescriptions.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(prescription) => prescription.id}
          minWidth="min-w-[1080px]"
          emptyMessage={t("prescriptions.empty")}
        />
      </ResourceState>

      <AddPrescriptionModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={prescriptions.reload}
      />
    </div>
  );
}
