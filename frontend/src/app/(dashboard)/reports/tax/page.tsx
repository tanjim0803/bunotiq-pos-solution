"use client";

/**
 * The tax report.
 *
 * Every figure comes from `GET /reports/tax`.
 *
 * **The report reads the documents' own tax snapshots.** A sale's tax
 * was computed from the tax rule in force when the sale was posted; the
 * report reads what was recorded, not what the rule says today. A rule
 * changed last week does not rewrite last month's return.
 */

import { useState } from "react";
import { DollarSign, FileText, ReceiptText } from "lucide-react";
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
import { getReport, type TaxRateRow } from "@/lib/api/reports";
import { formatCurrency, formatPercent } from "@/lib/format";

export default function TaxReportsPage() {
  const { t, locale } = useMessages();

  const [window, setWindow] = useState({ from: "", to: "" });

  const report = useResource(
    () =>
      getReport("tax", {
        from: window.from || undefined,
        to: window.to || undefined,
      }),
    [window.from, window.to],
  );

  const data = report.data?.data;

  const columns: ReportColumn<TaxRateRow>[] = [
    {
      header: t("reports.tax.rate"),
      cell: (row) => (
        <span className="text-[13px] font-medium whitespace-nowrap text-strong">
          {formatPercent(row.rate, locale)}
        </span>
      ),
    },
    {
      header: t("reports.tax.taxableAmount"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
          {formatCurrency(row.taxable_amount, locale)}
        </span>
      ),
    },
    {
      header: t("reports.tax.taxAmount"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-positive tabular-nums">
          {formatCurrency(row.tax_amount, locale)}
        </span>
      ),
    },
    {
      header: t("reports.purchases.paidTotal"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] whitespace-nowrap text-negative tabular-nums">
          {formatCurrency(row.purchase_tax_amount, locale)}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <ReportHeader
        title={t("reports.tax.title")}
        description={t("reports.tax.subtitle")}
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
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <ReportStat
                label={t("reports.tax.salesTaxCollected")}
                value={formatCurrency(data.sales_tax_collected, locale)}
                icon={DollarSign}
                tone="positive"
                valueTone="positive"
              />
              <ReportStat
                label={t("reports.tax.purchaseTaxPaid")}
                value={formatCurrency(data.purchase_tax_paid, locale)}
                icon={ReceiptText}
                tone="negative"
                valueTone="negative"
              />
              <ReportStat
                label={t("reports.tax.netLiability")}
                value={formatCurrency(data.net_liability, locale)}
                icon={FileText}
                tone="brand"
              />
            </div>

            <ReportTableCard
              title={t("reports.tax.byRate")}
              columns={columns}
              rows={data.by_rate}
              getRowKey={(row) => row.rate}
              minWidth="min-w-[680px]"
              emptyMessage={t("reports.noData")}
            />
          </>
        ) : null}
      </ResourceState>
    </div>
  );
}
