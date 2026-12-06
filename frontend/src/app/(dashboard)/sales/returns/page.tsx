"use client";

/**
 * The sales-returns page.
 *
 * **The status vocabulary is the shared one (defect #15).** A sale
 * return carries the same four codes as a purchase return — `pending`,
 * `approved`, `rejected`, `completed` — because the backend's
 * `sale_returns` table has the same `CHECK` constraint the purchase
 * returns do. The labels come from the **same** message keys the
 * purchase-returns page uses, so the two pages cannot drift.
 *
 * The list is the **audit trail**: a return is written against a sale,
 * and the row the server wrote is the record of it. The audit trail is
 * append-only, so what is shown here is what happened.
 */

import { useMemo, useState } from "react";
import { PageHeader } from "@/components/layout/page-header";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge } from "@/components/inventory/status-badge";
import { CustomerStat } from "@/components/customers/customer-stat";
import { purchaseReturnTones } from "@/components/purchases/status-tone";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { listAuditLogs, type AuditLog } from "@/lib/api/audit";
import { formatCurrency, formatDateTime } from "@/lib/format";

/** The four statuses, shared with the purchase-returns page. */
const STATUSES = ["pending", "approved", "rejected", "completed"] as const;

export default function SalesReturnsPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");

  const trail = useResource<AuditLog[]>(
    () => listAuditLogs({ action: "sale.returned", limit: 200 }),
    [],
  );

  const all = useMemo(() => trail.data ?? [], [trail.data]);

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();

    return all.filter((row) => {
      const after = row.after_data ?? {};
      const rowStatus = String(after.status ?? "pending");
      const matchesStatus = status === "all" || rowStatus === status;
      if (!matchesStatus) return false;
      if (!term) return true;

      const number = String(after.return_number ?? "");
      const sale = String(after.sale_number ?? "");

      return (
        number.toLowerCase().includes(term) ||
        sale.toLowerCase().includes(term) ||
        rowStatus.toLowerCase().includes(term)
      );
    });
  }, [all, query, status]);

  const totalRefunded = all.reduce(
    (sum, row) => sum + Number(row.after_data?.refund_amount ?? 0),
    0,
  );
  const pending = all.filter(
    (row) => String(row.after_data?.status ?? "") === "pending",
  ).length;

  const columns: TableColumn<AuditLog>[] = [
    {
      header: t("purchaseReturns.number"),
      cell: (row) => {
        const number = row.after_data?.return_number;
        return (
          <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
            {typeof number === "string" ? number : "—"}
          </span>
        );
      },
    },
    {
      header: t("common.reference"),
      cell: (row) => {
        const sale = row.after_data?.sale_number;
        return (
          <span className="text-[12.5px] whitespace-nowrap text-body">
            {typeof sale === "string" ? sale : "—"}
          </span>
        );
      },
    },
    {
      header: t("purchaseReturns.reason"),
      align: "center",
      cell: (row) => {
        const reason = row.after_data?.reason_code;
        const code = typeof reason === "string" ? reason : "";
        return (
          <StatusBadge tone={purchaseReturnTones[code] ?? "neutral"}>
            {code
              ? (t(`purchaseReturns.reason.${code}`) ?? code)
              : "—"}
          </StatusBadge>
        );
      },
    },
    {
      header: t("purchaseReturns.total"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(String(row.after_data?.refund_amount ?? "0"))}
        </span>
      ),
    },
    {
      // The **shared** vocabulary — the same four codes the
      // purchase-returns page uses, keyed by the same message keys.
      header: t("purchaseReturns.status"),
      align: "center",
      cell: (row) => {
        const code = String(row.after_data?.status ?? "pending");
        return (
          <StatusBadge tone={purchaseReturnTones[code] ?? "neutral"}>
            {t(`purchaseReturns.status.${code}`) || code}
          </StatusBadge>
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
      header: t("common.date"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDateTime(row.occurred_at)}
        </span>
      ),
    },
  ];

  const statusOptions = [
    { value: "all", label: t("common.all") },
    ...STATUSES.map((value) => ({
      value,
      label: t(`purchaseReturns.status.${value}`),
    })),
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("purchaseReturns.title")}
        description={t("purchaseReturns.subtitle")}
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <CustomerStat
          label={t("purchaseReturns.status.pending")}
          value={pending}
          tone="warning"
        />
        <CustomerStat
          label={t("purchaseReturns.total")}
          value={formatCurrency(totalRefunded)}
          tone="brand"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("purchaseReturns.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("purchaseReturns.status")}
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="sm:w-[170px]"
        />
      </Toolbar>

      <ResourceState
        loading={trail.loading}
        error={trail.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("purchaseReturns.empty")}
        onRetry={trail.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(row) => row.id}
          minWidth="min-w-[960px]"
          emptyMessage={t("purchaseReturns.empty")}
        />
      </ResourceState>
    </div>
  );
}
