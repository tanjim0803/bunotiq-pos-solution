"use client";

/**
 * The inventory report.
 *
 * Every figure comes from `GET /reports/inventory`.
 *
 * **On-hand, reserved and available are three distinct figures** and are
 * never collapsed into one. The available stock is what the till can
 * sell; the reserved stock is what a pending order has claimed; the
 * on-hand stock is what is on the shelf. A page that showed only the
 * on-hand figure would let the till promise stock it does not have.
 */

import { useState } from "react";
import { Ban, Boxes, ChartColumnBig, TriangleAlert } from "lucide-react";
import { ReportHeader } from "@/components/reports/report-header";
import { ReportFilters } from "@/components/reports/report-filters";
import { ReportStat } from "@/components/reports/report-stat";
import {
  ReportTableCard,
  type ReportColumn,
} from "@/components/reports/report-table";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { getReport, type StockRow } from "@/lib/api/reports";
import { formatCurrency, formatNumber } from "@/lib/format";

export default function InventoryReportsPage() {
  const { t, locale } = useMessages();

  const [window, setWindow] = useState({ from: "", to: "" });

  const report = useResource(
    () =>
      getReport("inventory", {
        from: window.from || undefined,
        to: window.to || undefined,
      }),
    [window.from, window.to],
  );

  const data = report.data?.data;

  const stockColumns: ReportColumn<StockRow>[] = [
    {
      header: t("reports.sales.topMedicines"),
      cell: (row) => (
        <div className="min-w-0">
          <p className="text-[13px] font-medium whitespace-nowrap text-strong">
            {row.name}
          </p>
          <p className="mt-0.5 text-[11.5px] whitespace-nowrap text-faint">
            {row.batch_number}
          </p>
        </div>
      ),
    },
    {
      header: t("reports.inventory.quantityOnHand"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-warning tabular-nums">
          {formatNumber(row.quantity_available, locale)}
        </span>
      ),
    },
    {
      header: t("reports.inventory.unitCost"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
          {formatCurrency(row.unit_cost, locale)}
        </span>
      ),
    },
    {
      header: t("reports.inventory.value"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(row.value, locale)}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <ReportHeader
        title={t("reports.inventory.title")}
        description={t("reports.inventory.subtitle")}
      />

      <ReportFilters
        from={window.from || report.data?.meta.from || ""}
        to={window.to || report.data?.meta.to || ""}
        onApply={(next) => setWindow(next)}
        busy={report.loading}
      />

      <ResourceState
        loading={report.loading}
        error={report.error}
        empty={!data}
        hasRows={Boolean(data)}
        emptyMessage={t("reports.noData")}
        onRetry={report.reload}
      >
        {data ? (
          <>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <ReportStat
                label={t("reports.inventory.quantityOnHand")}
                value={formatNumber(data.quantity_on_hand, locale)}
                icon={Boxes}
                tone="brand"
              />
              <ReportStat
                label={t("reports.inventory.totalValue")}
                value={formatCurrency(data.total_value, locale)}
                icon={ChartColumnBig}
                tone="positive"
              />
              <ReportStat
                label={t("reports.inventory.lowStock")}
                value={formatNumber(data.low_stock.length, locale)}
                icon={TriangleAlert}
                tone="warning"
                valueTone="warning"
              />
              <ReportStat
                label={t("reports.inventory.outOfStock")}
                value={formatNumber(data.out_of_stock.length, locale)}
                icon={Ban}
                tone="negative"
                valueTone="negative"
              />
            </div>

            <div className="grid gap-5 xl:grid-cols-2">
              <ReportTableCard
                title={t("reports.inventory.lowStockList")}
                columns={stockColumns}
                rows={data.low_stock}
                getRowKey={(row) => row.batch_number}
                minWidth="min-w-[480px]"
                emptyMessage={t("reports.noData")}
              />
              <ReportTableCard
                title={t("reports.inventory.outOfStock")}
                columns={stockColumns}
                rows={data.out_of_stock}
                getRowKey={(row) => row.batch_number}
                minWidth="min-w-[480px]"
                emptyMessage={t("reports.noData")}
              />
            </div>
          </>
        ) : null}
      </ResourceState>
    </div>
  );
}
