import type { Metadata } from "next";
import { DollarSign, FileText, ReceiptText } from "lucide-react";
import { ReportHeader } from "@/components/reports/report-header";
import { ReportFilters } from "@/components/reports/report-filters";
import { ReportStat } from "@/components/reports/report-stat";
import {
  ReportTableCard,
  type ReportColumn,
} from "@/components/reports/report-table";
import { formatCurrency } from "@/lib/format";

export const metadata: Metadata = {
  title: "Tax Reports — BunotiQ",
};

type TaxRow = {
  month: string;
  salesTax: number;
  purchaseTax: number;
  netTax: number;
};

const rows: TaxRow[] = [
  { month: "Jul 2024", salesTax: 2670, purchaseTax: 1560, netTax: 1110 },
  { month: "Aug 2024", salesTax: 3120, purchaseTax: 1820, netTax: 1300 },
  { month: "Sep 2024", salesTax: 2980, purchaseTax: 1740, netTax: 1240 },
  { month: "Oct 2024", salesTax: 3350, purchaseTax: 1950, netTax: 1400 },
  { month: "Nov 2024", salesTax: 3520, purchaseTax: 2040, netTax: 1480 },
  { month: "Dec 2024", salesTax: 3810, purchaseTax: 2210, netTax: 1600 },
];

const totals: TaxRow = {
  month: "Total",
  salesTax: 19450,
  purchaseTax: 11320,
  netTax: 8130,
};

const columns: ReportColumn<TaxRow>[] = [
  {
    header: "Month",
    cell: (row) => (
      <span className="text-[13px] font-medium whitespace-nowrap text-strong">
        {row.month}
      </span>
    ),
  },
  {
    header: "Sales Tax",
    align: "right",
    cell: (row) => (
      <span className="text-[13px] font-medium whitespace-nowrap text-positive tabular-nums">
        {formatCurrency(row.salesTax)}
      </span>
    ),
  },
  {
    header: "Purchase Tax",
    align: "right",
    cell: (row) => (
      <span className="whitespace-nowrap text-negative tabular-nums">
        {formatCurrency(row.purchaseTax)}
      </span>
    ),
  },
  {
    header: "Net Tax",
    align: "right",
    cell: (row) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(row.netTax)}
      </span>
    ),
  },
];

export default function TaxReportsPage() {
  return (
    <div className="space-y-5">
      <ReportHeader
        title="Tax Reports"
        description="Track sales tax collected and purchase tax paid"
      />

      <ReportFilters from="2024-07-01" to="2024-12-31" />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <ReportStat
          label="Sales Tax Collected"
          value={formatCurrency(19450)}
          icon={DollarSign}
          tone="positive"
          valueTone="positive"
          delay={40}
        />
        <ReportStat
          label="Purchase Tax Paid"
          value={formatCurrency(11320)}
          icon={ReceiptText}
          tone="negative"
          valueTone="negative"
          delay={80}
        />
        <ReportStat
          label="Net Tax Liability"
          value={formatCurrency(8130)}
          icon={FileText}
          tone="brand"
          delay={120}
        />
      </div>

      <ReportTableCard
        title="Monthly Tax Summary (10% rate)"
        columns={columns}
        rows={[...rows, totals]}
        getRowKey={(row) => row.month}
        minWidth="min-w-[680px]"
      />
    </div>
  );
}
