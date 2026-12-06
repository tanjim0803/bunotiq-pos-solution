"use client";

/**
 * The profit & loss report.
 *
 * Every figure comes from `GET /reports/profit-loss`.
 *
 * **The cost of goods is the snapshot.** `cogs` is the cost the stock
 * had at the time of the sale, never today's purchase price — a batch
 * repriced yesterday does not rewrite yesterday's profit. The server
 * reads it from the sale's own lines.
 */

import { useState } from "react";
import { ChartColumnBig, DollarSign, Package, Percent } from "lucide-react";
import { ReportHeader } from "@/components/reports/report-header";
import { ReportFilters } from "@/components/reports/report-filters";
import { ReportStat } from "@/components/reports/report-stat";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { getReport } from "@/lib/api/reports";
import { formatCurrency, formatNumber, formatPercent } from "@/lib/format";

export default function ProfitLossReportPage() {
  const { t, locale } = useMessages();

  const [window, setWindow] = useState({ from: "", to: "" });

  const report = useResource(
    () =>
      getReport("profit-loss", {
        from: window.from || undefined,
        to: window.to || undefined,
      }),
    [window.from, window.to],
  );

  const data = report.data?.data;

  return (
    <div className="space-y-5">
      <ReportHeader
        title={t("reports.profitLoss.title")}
        description={t("reports.profitLoss.subtitle")}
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
                label={t("reports.profitLoss.revenue")}
                value={formatCurrency(data.revenue, locale)}
                icon={DollarSign}
                tone="positive"
                valueTone="positive"
              />
              <ReportStat
                label={t("reports.profitLoss.cogs")}
                value={formatCurrency(data.cogs, locale)}
                icon={Package}
                tone="warning"
                valueTone="warning"
              />
              <ReportStat
                label={t("reports.profitLoss.grossProfit")}
                value={formatCurrency(data.gross_profit, locale)}
                icon={ChartColumnBig}
                tone="positive"
                valueTone="positive"
              />
              <ReportStat
                label={t("reports.profitLoss.netProfit")}
                value={formatCurrency(data.net_profit, locale)}
                icon={Percent}
                tone="positive"
                valueTone={Number(data.net_profit) >= 0 ? "positive" : "negative"}
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <ReportStat
                label={t("reports.profitLoss.expensesTotal")}
                value={formatCurrency(data.expenses_total, locale)}
                icon={Package}
                tone="negative"
                valueTone="negative"
              />
              <ReportStat
                label={t("reports.profitLoss.incomeTotal")}
                value={formatCurrency(data.income_total, locale)}
                icon={DollarSign}
                tone="info"
              />
              <ReportStat
                label={t("reports.profitLoss.grossMargin")}
                value={formatPercent(data.gross_margin_percent, locale)}
                icon={Percent}
                tone="brand"
              />
              <ReportStat
                label={t("reports.sales.saleCount")}
                value={formatNumber(data.sale_count, locale)}
                icon={ChartColumnBig}
                tone="neutral"
              />
            </div>
          </>
        ) : null}
      </ResourceState>
    </div>
  );
}
