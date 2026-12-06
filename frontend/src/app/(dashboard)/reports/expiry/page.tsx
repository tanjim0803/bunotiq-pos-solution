"use client";

/**
 * The expiry report.
 *
 * Every figure comes from `GET /reports/expiry`.
 *
 * **Expired and expiring-soon are two figures.** A batch that has
 * already expired is a loss; a batch that is about to expire is a
 * warning. The report keeps them apart, and so does this page.
 */

import { useState } from "react";
import { Ban, Info, TriangleAlert } from "lucide-react";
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
import { getReport, type ExpiryItemRow } from "@/lib/api/reports";
import { formatCurrency, formatNumber } from "@/lib/format";

export default function ExpiryReportsPage() {
  const { t, locale } = useMessages();

  const [window, setWindow] = useState({ from: "", to: "" });

  const report = useResource(
    () =>
      getReport("expiry", {
        from: window.from || undefined,
        to: window.to || undefined,
      }),
    [window.from, window.to],
  );

  const data = report.data?.data;

  const columns: ReportColumn<ExpiryItemRow>[] = [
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
      header: t("reports.expiry.expiryDate"),
      cell: (row) => (
        <span className="text-[13px] whitespace-nowrap text-body">
          {row.expiry_date}
        </span>
      ),
    },
    {
      header: t("reports.expiry.daysRemaining"),
      align: "right",
      cell: (row) => (
        <span
          className={
            row.days_remaining < 0
              ? "text-[13px] font-medium whitespace-nowrap text-negative tabular-nums"
              : "text-[13px] whitespace-nowrap text-body tabular-nums"
          }
        >
          {formatNumber(row.days_remaining, locale)}
        </span>
      ),
    },
    {
      header: t("common.quantity"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
          {formatNumber(row.quantity, locale)}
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
        title={t("reports.expiry.title")}
        description={t("reports.expiry.subtitle")}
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
                label={t("reports.expiry.expired")}
                value={formatNumber(data.expired_count, locale)}
                icon={Ban}
                tone="negative"
                valueTone="negative"
              />
              <ReportStat
                label={t("reports.expiry.expiringSoon")}
                value={formatNumber(data.expiring_soon_count, locale)}
                icon={TriangleAlert}
                tone="warning"
                valueTone="warning"
              />
              <ReportStat
                label={t("reports.expiry.expiringSoonDays", {
                  days: data.expiring_soon_days,
                })}
                value={formatNumber(data.expiring_soon_count, locale)}
                icon={TriangleAlert}
                tone="warning"
              />
              <ReportStat
                label={t("reports.expiry.valueAtRisk")}
                value={formatCurrency(data.value_at_risk, locale)}
                icon={Info}
                tone="info"
              />
            </div>

            <ReportTableCard
              title={t("reports.expiry.detail")}
              columns={columns}
              rows={[...data.expiring_soon, ...data.expired]}
              getRowKey={(row) => `${row.batch_number}-${row.expiry_date}`}
              minWidth="min-w-[900px]"
              emptyMessage={t("reports.noData")}
            />
          </>
        ) : null}
      </ResourceState>
    </div>
  );
}
