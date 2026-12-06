"use client";

/**
 * The sales report.
 *
 * Every figure on this page comes from `GET /reports/sales`. The server
 * computes the gross, the returns, the net, the order count and the
 * average — the page renders them and **never adds them up itself**.
 *
 * **The window is the report's own.** The dates in the filter are
 * business dates — the Asia/Dhaka calendar day — and the server does
 * the day-boundary shift. A report with no dates is a report about the
 * last thirty business days, which is a stated window rather than an
 * open-ended query over all history.
 */

import { useState } from "react";
import {
  ChartColumnBig,
  DollarSign,
  ShoppingCart,
} from "lucide-react";
import { ReportHeader } from "@/components/reports/report-header";
import { ReportFilters } from "@/components/reports/report-filters";
import { ReportStat } from "@/components/reports/report-stat";
import { ReportTrendChart } from "@/components/reports/report-trend-chart";
import {
  ReportTableCard,
  type ReportColumn,
} from "@/components/reports/report-table";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { getReport, type CashierRow, type TopMedicineRow } from "@/lib/api/reports";
import { formatCurrency, formatNumber } from "@/lib/format";

export default function SalesReportsPage() {
  const { t, locale } = useMessages();

  const [window, setWindow] = useState({ from: "", to: "" });

  const report = useResource(
    () =>
      getReport("sales", {
        from: window.from || undefined,
        to: window.to || undefined,
      }),
    [window.from, window.to],
  );

  const data = report.data?.data;

  const medicineColumns: ReportColumn<TopMedicineRow>[] = [
    {
      header: "#",
      headerClassName: "w-[56px]",
      cell: (medicine) => (
        <span className="text-[12px] text-faint tabular-nums">
          {medicine.rank}
        </span>
      ),
    },
    {
      header: t("reports.sales.topMedicines"),
      cell: (medicine) => (
        <span className="text-[13px] font-medium whitespace-nowrap text-strong">
          {medicine.name}
        </span>
      ),
    },
    {
      header: t("reports.sales.units"),
      align: "right",
      cell: (medicine) => (
        <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
          {formatNumber(medicine.quantity, locale)}
        </span>
      ),
    },
    {
      header: t("reports.sales.revenue"),
      align: "right",
      cell: (medicine) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(medicine.revenue, locale)}
        </span>
      ),
    },
  ];

  const cashierColumns: ReportColumn<CashierRow>[] = [
    {
      header: t("reports.sales.cashier"),
      cell: (cashier) => (
        <span className="text-[13px] font-medium whitespace-nowrap text-strong">
          {cashier.name}
        </span>
      ),
    },
    {
      header: t("reports.sales.saleCount"),
      align: "right",
      cell: (cashier) => (
        <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
          {formatNumber(cashier.sale_count, locale)}
        </span>
      ),
    },
    {
      header: t("reports.sales.revenue"),
      align: "right",
      cell: (cashier) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(cashier.net_amount, locale)}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <ReportHeader
        title={t("reports.sales.title")}
        description={t("reports.sales.subtitle")}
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
                label={t("reports.sales.netSales")}
                value={formatCurrency(data.net_sales, locale)}
                icon={DollarSign}
                tone="brand"
              />
              <ReportStat
                label={t("reports.sales.totalOrders")}
                value={formatNumber(data.total_orders, locale)}
                icon={ShoppingCart}
                tone="info"
              />
              <ReportStat
                label={t("reports.sales.averageOrder")}
                value={formatCurrency(data.average_order_value, locale)}
                icon={ChartColumnBig}
                tone="positive"
              />
              <ReportStat
                label={t("reports.sales.returnsTotal")}
                value={formatCurrency(data.returns_total, locale)}
                icon={ShoppingCart}
                tone="negative"
                valueTone="negative"
              />
            </div>

            <ReportTrendChart
              title={t("reports.sales.trend")}
              labels={data.trend.labels}
              values={data.trend.values}
              format="currency"
            />

            <div className="grid gap-5 xl:grid-cols-2">
              <ReportTableCard
                title={t("reports.sales.topMedicines")}
                columns={medicineColumns}
                rows={data.top_medicines}
                getRowKey={(medicine) => medicine.medicine_id}
                minWidth="min-w-[480px]"
                emptyMessage={t("reports.noData")}
              />
              <ReportTableCard
                title={t("reports.sales.byCashier")}
                columns={cashierColumns}
                rows={data.by_cashier}
                getRowKey={(cashier) => cashier.staff_id}
                minWidth="min-w-[420px]"
                emptyMessage={t("reports.noData")}
              />
            </div>
          </>
        ) : null}
      </ResourceState>
    </div>
  );
}
