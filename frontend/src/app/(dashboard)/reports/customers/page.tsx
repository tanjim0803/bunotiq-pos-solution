"use client";

/**
 * The customers report.
 *
 * Every figure comes from `GET /reports/customers`.
 *
 * **Revenue and outstanding balance are separate figures.** Money
 * received and money owed are not the same thing, and a page that
 * added them together would report a number that means nothing.
 */

import { useState } from "react";
import { ChartColumnBig, DollarSign, UserPlus, Users } from "lucide-react";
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
  type CustomerGroupRow,
  type TopCustomerRow,
} from "@/lib/api/reports";
import { formatCurrency, formatNumber } from "@/lib/format";
import type { Locale } from "@/lib/i18n";

export default function CustomerReportsPage() {
  const { t, locale } = useMessages();

  const [window, setWindow] = useState({ from: "", to: "" });

  const report = useResource(
    () =>
      getReport("customers", {
        from: window.from || undefined,
        to: window.to || undefined,
      }),
    [window.from, window.to],
  );

  const data = report.data?.data;

  const columns: ReportColumn<TopCustomerRow>[] = [
    {
      header: t("reports.customers.customer"),
      cell: (customer) => (
        <div className="min-w-0">
          <p className="text-[13px] font-medium whitespace-nowrap text-strong">
            {customer.name}
          </p>
          <p className="mt-0.5 text-[11.5px] whitespace-nowrap text-faint">
            {customer.group}
          </p>
        </div>
      ),
    },
    {
      header: t("reports.customers.orderCount"),
      align: "right",
      cell: (customer) => (
        <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
          {formatNumber(customer.order_count, locale)}
        </span>
      ),
    },
    {
      header: t("reports.customers.totalRevenue"),
      align: "right",
      cell: (customer) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(customer.revenue, locale)}
        </span>
      ),
    },
    {
      header: t("reports.customers.totalOutstanding"),
      align: "right",
      cell: (customer) => (
        <span className="text-[13px] whitespace-nowrap text-warning tabular-nums">
          {formatCurrency(customer.outstanding_balance, locale)}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <ReportHeader
        title={t("reports.customers.title")}
        description={t("reports.customers.subtitle")}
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
                label={t("reports.customers.customerCount")}
                value={formatNumber(data.customer_count, locale)}
                icon={Users}
                tone="positive"
              />
              <ReportStat
                label={t("reports.customers.newThisPeriod")}
                value={formatNumber(
                  data.new_customers.reduce(
                    (sum, month) => sum + month.count,
                    0,
                  ),
                  locale,
                )}
                icon={UserPlus}
                tone="positive"
              />
              <ReportStat
                label={t("reports.customers.totalRevenue")}
                value={formatCurrency(data.total_revenue, locale)}
                icon={DollarSign}
                tone="info"
              />
              <ReportStat
                label={t("reports.customers.averageOrder")}
                value={formatCurrency(data.average_order_value, locale)}
                icon={ChartColumnBig}
                tone="positive"
              />
            </div>

            <ReportTrendChart
              title={t("reports.customers.newCustomers")}
              labels={data.trend.labels}
              values={data.trend.values}
            />

            <div className="grid gap-5 xl:grid-cols-2">
              <ReportTableCard
                title={t("reports.customers.topCustomers")}
                columns={columns}
                rows={data.top_customers}
                getRowKey={(customer) => customer.customer_id}
                minWidth="min-w-[460px]"
                emptyMessage={t("reports.noData")}
              />
              <ReportBreakdown
                title={t("reports.customers.byGroup")}
                items={breakdownItems(data.by_group, locale)}
              />
            </div>
          </>
        ) : null}
      </ResourceState>
    </div>
  );
}

/**
 * The group breakdown.
 *
 * The bars are scaled against the largest group, so the largest one
 * fills its bar — the reader is comparing groups, not reading
 * percentages.
 */
function breakdownItems(
  rows: CustomerGroupRow[],
  locale: Locale,
): { label: string; amount: string; bar: number }[] {
  const largest = Math.max(
    ...rows.map((row) => Math.abs(Number(row.revenue))),
    0,
  );

  return rows.map((row) => ({
    label: row.group,
    amount: formatCurrency(row.revenue, locale),
    bar: largest > 0 ? (Math.abs(Number(row.revenue)) / largest) * 100 : 0,
  }));
}
