"use client";

/**
 * The stock adjustments page.
 *
 * **The adjustments are the server's.** The old page showed eight fake
 * adjustments with made-up quantities and dates, and its type filter
 * offered four types when the contract fixes **five** — it was missing
 * `restock` (defect #14). Every row here is a document the server
 * posted, and every figure on it is a figure the server computed.
 *
 * **The quantity on the row is signed, and that is the point.** An
 * `addition` of 20 is `+20.000` and a `damage` of 20 is `-20.000`, and
 * the page shows the sign — because the direction is the whole point
 * of the row. The client never sends a negative quantity; the server
 * decides the direction from the type.
 *
 * **The type filter is the server's** and offers all five types. The
 * reason code is shown on the row, because an adjustment without a
 * reason is a silent change to a stock figure.
 */

import { useMemo, useState } from "react";
import { Download, Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge } from "@/components/inventory/status-badge";
import { ResourceState } from "@/components/ui/resource-state";
import { NewAdjustmentModal } from "@/components/inventory/new-adjustment-modal";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  ADJUSTMENT_TYPES,
  listStockAdjustments,
  type StockAdjustmentSummary,
} from "@/lib/api/stock";
import { formatCurrency, formatDate, formatQuantity } from "@/lib/format";
import { cn } from "@/lib/utils";

export default function StockAdjustmentsPage() {
  const { t, locale } = useMessages();

  const [query, setQuery] = useState("");
  const [type, setType] = useState("all");
  const [modalOpen, setModalOpen] = useState(false);

  const adjustments = useResource<StockAdjustmentSummary[]>(
    () =>
      listStockAdjustments({
        adjustment_type: type === "all" ? undefined : type,
        page_size: 100,
      }),
    [type],
  );

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = adjustments.data ?? [];
    if (!term) return all;

    return all.filter(
      (row) =>
        row.adjustment_number.toLowerCase().includes(term) ||
        row.location_name?.toLowerCase().includes(term) ||
        row.reason_code.toLowerCase().includes(term),
    );
  }, [adjustments.data, query]);

  const typeOptions = useMemo(
    () => [
      { value: "all", label: t("inventory.stock.allStatus") },
      ...ADJUSTMENT_TYPES.map((value) => ({
        value,
        label: t(`inventory.stockDocuments.type.${value}`),
      })),
    ],
    [t],
  );

  const columns: TableColumn<StockAdjustmentSummary>[] = [
    {
      header: t("inventory.adjustments.adjustmentNo"),
      cell: (row) => (
        <span className="font-mono text-[11.5px] whitespace-nowrap text-body">
          {row.adjustment_number}
        </span>
      ),
    },
    {
      header: t("inventory.stockDocuments.type"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {t(`inventory.stockDocuments.type.${row.adjustment_type}`)}
        </span>
      ),
    },
    {
      header: t("inventory.stock.location"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {row.location_name ?? "—"}
        </span>
      ),
    },
    {
      header: t("inventory.stockDocuments.reason"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {t(`inventory.stockDocuments.reason.${row.reason_code}`)}
        </span>
      ),
    },
    {
      header: t("common.quantity"),
      align: "right",
      cell: (row) => (
        <span
          className={cn(
            "text-[13px] font-semibold whitespace-nowrap tabular-nums",
            Number(row.total_quantity) < 0 ? "text-negative" : "text-strong",
          )}
        >
          {formatQuantity(row.total_quantity, locale)}
        </span>
      ),
    },
    {
      header: t("common.total"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
          {formatCurrency(row.total_value, locale)}
        </span>
      ),
    },
    {
      header: t("common.date"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {formatDate(row.business_date, locale)}
        </span>
      ),
    },
    {
      header: t("common.status"),
      align: "center",
      cell: (row) => (
        <StatusBadge tone={row.status === "posted" ? "positive" : "neutral"}>
          {t(`inventory.stockDocuments.status.${row.status}`)}
        </StatusBadge>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.adjustments.title")}
        description={t("inventory.adjustments.subtitle")}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              {t("inventory.adjustments.export")}
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setModalOpen(true)}>
              <Plus className="size-4" strokeWidth={2} />
              {t("inventory.adjustments.new")}
            </ActionButton>
          </>
        }
      />

      <Toolbar className="flex flex-col gap-3 md:flex-row md:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("inventory.adjustments.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("inventory.stockDocuments.type")}
          options={typeOptions}
          value={type}
          onChange={setType}
          className="md:w-[180px]"
        />
      </Toolbar>

      <ResourceState
        loading={adjustments.loading && filtered.length === 0}
        error={adjustments.error}
        empty={filtered.length === 0}
        hasRows={filtered.length > 0}
        emptyMessage={t("inventory.adjustments.empty")}
        onRetry={adjustments.reload}
      >
        <DataTable
          columns={columns}
          rows={filtered}
          getRowKey={(row) => row.id}
          minWidth="min-w-[1040px]"
          emptyMessage={t("inventory.adjustments.empty")}
        />
      </ResourceState>

      <NewAdjustmentModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onSaved={adjustments.reload}
      />
    </div>
  );
}
