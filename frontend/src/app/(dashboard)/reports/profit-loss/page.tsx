import type { Metadata } from "next";
import { ChartColumnBig, DollarSign, Package, Percent } from "lucide-react";
import { ReportHeader } from "@/components/reports/report-header";
import { ReportFilters } from "@/components/reports/report-filters";
import { ReportStat } from "@/components/reports/report-stat";
import { ReportBreakdown } from "@/components/reports/report-breakdown";
import {
  ReportTableCard,
  type ReportColumn,
} from "@/components/reports/report-table";
import { formatCurrency } from "@/lib/format";

export const metadata: Metadata = {
  title: "Profit & Loss — BunotiQ",
};

type MonthRow = {
  month: string;
  revenue: number;
  cogs: number;
  grossProfit: number;
  expenses: number;
  netProfit: number;
};

const rows: MonthRow[] = [
  {
    month: "Jul",
    revenue: 26700,
    cogs: 15600,
    grossProfit: 11100,
    expenses: 8200,
    netProfit: 2900,
  },
  {
    month: "Aug",
    revenue: 31200,
    cogs: 18200,
    grossProfit: 13000,
    expenses: 8800,
    netProfit: 4200,
  },
  {
    month: "Sep",
    revenue: 29800,
    cogs: 17400,
    grossProfit: 12400,
    expenses: 8500,
    netProfit: 3900,
  },
  {
    month: "Oct",
    revenue: 33500,
    cogs: 19500,
    grossProfit: 14000,
    expenses: 9100,
    netProfit: 4900,
  },
  {
    month: "Nov",
    revenue: 35200,
    cogs: 20400,
    grossProfit: 14800,
    expenses: 9400,
    netProfit: 5400,
  },
  {
    month: "Dec",
    revenue: 38100,
    cogs: 22100,
    grossProfit: 16000,
    expenses: 9800,
    netProfit: 6200,
  },
];

const totals: MonthRow = {
  month: "Total",
  revenue: 194500,
  cogs: 113200,
  grossProfit: 81300,
  expenses: 53800,
  netProfit: 27500,
};

const columns: ReportColumn<MonthRow>[] = [
  {
    header: "Month",
    cell: (row) => (
      <span className="text-[13px] font-medium whitespace-nowrap text-strong">
        {row.month}
      </span>
    ),
  },
  {
    header: "Revenue",
    align: "right",
    cell: (row) => (
      <span className="text-[13px] font-medium whitespace-nowrap text-positive tabular-nums">
        {formatCurrency(row.revenue)}
      </span>
    ),
  },
  {
    header: "COGS",
    align: "right",
    cell: (row) => (
      <span className="whitespace-nowrap text-body tabular-nums">
        {formatCurrency(row.cogs)}
      </span>
    ),
  },
  {
    header: "Gross Profit",
    align: "right",
    cell: (row) => (
      <span className="whitespace-nowrap text-body tabular-nums">
        {formatCurrency(row.grossProfit)}
      </span>
    ),
  },
  {
    header: "Expenses",
    align: "right",
    cell: (row) => (
      <span className="whitespace-nowrap text-negative tabular-nums">
        {formatCurrency(row.expenses)}
      </span>
    ),
  },
  {
    header: "Net Profit",
    align: "right",
    cell: (row) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-positive tabular-nums">
        {formatCurrency(row.netProfit)}
      </span>
    ),
  },
];

const expenseBreakdown = [
  { label: "Rent", amount: formatCurrency(3500), meta: "(35.7%)", bar: 35.7 },
  {
    label: "Salaries",
    amount: formatCurrency(4200),
    meta: "(42.9%)",
    bar: 42.9,
  },
  { label: "Utilities", amount: formatCurrency(570), meta: "(5.8%)", bar: 5.8 },
  {
    label: "Insurance",
    amount: formatCurrency(1200),
    meta: "(12.2%)",
    bar: 12.2,
  },
  { label: "Supplies", amount: formatCurrency(150), meta: "(1.5%)", bar: 1.5 },
  { label: "Marketing", amount: formatCurrency(180), meta: "(1.8%)", bar: 1.8 },
];

export default function ProfitLossReportPage() {
  return (
    <div className="space-y-5">
      <ReportHeader
        title="Profit & Loss"
        description="Comprehensive profit and loss statement"
      />

      <ReportFilters from="2024-07-01" to="2024-12-31" />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <ReportStat
          label="Revenue"
          value={formatCurrency(194500)}
          icon={DollarSign}
          tone="positive"
          valueTone="positive"
          delay={40}
        />
        <ReportStat
          label="COGS"
          value={formatCurrency(113200)}
          icon={Package}
          tone="warning"
          valueTone="warning"
          delay={80}
        />
        <ReportStat
          label="Gross Profit"
          value={formatCurrency(81300)}
          icon={ChartColumnBig}
          tone="positive"
          valueTone="positive"
          delay={120}
        />
        <ReportStat
          label="Net Profit"
          value={formatCurrency(27500)}
          icon={Percent}
          tone="positive"
          valueTone="positive"
          delay={160}
        />
      </div>

      <ReportTableCard
        title="Monthly Trend"
        columns={columns}
        rows={[...rows, totals]}
        getRowKey={(row) => row.month}
        minWidth="min-w-[820px]"
      />

      <ReportBreakdown title="Expense Breakdown" items={expenseBreakdown} />
    </div>
  );
}
