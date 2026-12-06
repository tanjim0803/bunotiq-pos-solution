"use client";

/**
 * The purchases report.
 *
 * Every figure comes from `GET /reports/purchases`.
 *
 * **Ordered and received are two figures.** An order the supplier has
 * not yet delivered is not stock; the report keeps them apart, and so
 * does this page.
 */

import { useState } from "react";
import { ChartColumnBig, DollarSign, Package } from "lucide-react";
import { ReportHeader } from "@/components/reports/report-header";
import { ReportFilters } from "@/components/reports/report-filters";
import { ReportStat } from "@/components/reports/report-stat";
import { ReportTrendChart } from "@/components/reports/report-trend-chart";
import { ReportBreakdown } from "@/components/reports/report-breakdown";
import {
  ReportTableCard,
  type ReportColumn,
} from "@/components/reports/report-table";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  getReport,
  type PurchaseCategoryRow,
  type TopSupplierRow,
} from "@/lib/api/reports";
import { formatCurrency, formatNumber } from "@/lib/format";
import type { Locale } from "@/lib/i18n";

export default function PurchaseReportsPage() {
  const { t, locale } = useMessages();

  const [window, setWindow] = useState({ from: "", to: "" });

  const report = useResource(
    () =>
      getReport("purchases", {
        from: window.from || undefined,
        to: window.to || undefined,
      }),
    [window.from, window.to],
  );

  const data = report.data?.data;

  const supplierColumns: ReportColumn<TopSupplierRow>[] = [
    {
      header: t("reports.purchases.supplier"),
      cell: (supplier) => (
        <span className="text-[13px] font-medium whitespace-nowrap text-strong">
          {supplier.name}
        </span>
      ),
    },
    {
      header: t("reports.purchases.orders"),
      align: "right",
      cell: (supplier) => (
        <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
          {formatNumber(supplier.purchase_count, locale)}
        </span>
      ),
    },
    {
      header: t("reports.purchases.amount"),
      align: "right",
      cell: (supplier) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(supplier.amount, locale)}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <ReportHeader
        title={t("reports.purchases.title")}
        description={t("reports.purchases.subtitle")}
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
                label={t("reports.purchases.orderedTotal")}
                value={formatCurrency(data.ordered_total, locale)}
                icon={DollarSign}
                tone="info"
              />
              <ReportStat
                label={t("reports.purchases.receivedTotal")}
                value={formatCurrency(data.received_total, locale)}
                icon={Package}
                tone="positive"
                valueTone="positive"
              />
              <ReportStat
                label={t("reports.purchases.paidTotal")}
                value={formatCurrency(data.paid_total, locale)}
                icon={DollarSign}
                tone="brand"
              />
              <ReportStat
                label={t("reports.purchases.outstandingTotal")}
                value={formatCurrency(data.outstanding_total, locale)}
                icon={ChartColumnBig}
                tone="warning"
                valueTone="warning"
              />
            </div>

            <ReportTrendChart
              title={t("reports.purchases.trend")}
              labels={data.trend.labels}
              values={data.trend.values}
              format="currency"
            />

            <div className="grid gap-5 xl:grid-cols-2">
              <ReportTableCard
                title={t("reports.purchases.topSuppliers")}
                columns={supplierColumns}
                rows={data.top_suppliers}
                getRowKey={(supplier) => supplier.supplier_id}
                minWidth="min-w-[520px]"
                emptyMessage={t("reports.noData")}
              />
              <ReportBreakdown
                title={t("reports.purchases.byCategory")}
                items={breakdownItems(data.by_category, locale)}
              />
            </div>
          </>
        ) : null}
      </ResourceState>
    </div>
  );
}

/**
 * The category breakdown.
 *
 * The bars are scaled against the largest category, so the largest one
 * fills its bar — the reader is comparing categories, not reading
 * percentages.
 */
function breakdownItems(
  rows: PurchaseCategoryRow[],
  locale: Locale,
): { label: string; amount: string; bar: number }[] {
  const largest = Math.max(
    ...rows.map((row) => Math.abs(Number(row.amount))),
    0,
  );

  return rows.map((row) => ({
    label: row.category,
    amount: formatCurrency(row.amount, locale),
    bar: largest > 0 ? (Math.abs(Number(row.amount)) / largest) * 100 : 0,
  }));
}
