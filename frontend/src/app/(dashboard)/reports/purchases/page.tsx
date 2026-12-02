import type { Metadata } from "next";
import { ChartColumnBig, DollarSign, Package, TrendingDown } from "lucide-react";
import { ReportHeader } from "@/components/reports/report-header";
import { ReportFilters } from "@/components/reports/report-filters";
import { ReportStat } from "@/components/reports/report-stat";
import { ReportTrendChart } from "@/components/reports/report-trend-chart";
import { ReportBreakdown } from "@/components/reports/report-breakdown";
import {
  ReportTableCard,
  type ReportColumn,
} from "@/components/reports/report-table";
import { formatCurrency } from "@/lib/format";

export const metadata: Metadata = {
  title: "Purchase Reports — BunotiQ",
};

const monthlyPurchases = {
  labels: ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
  values: [18200, 21400, 19800, 22800, 24100, 26300],
};

type Supplier = { rank: number; name: string; orders: number; amount: number };

const suppliers: Supplier[] = [
  { rank: 1, name: "PharmaCorp Distribution", orders: 8, amount: 42500 },
  { rank: 2, name: "GlobalMed Supply", orders: 5, amount: 23200.5 },
  { rank: 3, name: "HealthFirst Pharmacy", orders: 4, amount: 18900 },
  { rank: 4, name: "MediCare Distributors", orders: 3, amount: 12400 },
  { rank: 5, name: "NutriPharm Supplies", orders: 2, amount: 8500 },
];

const supplierColumns: ReportColumn<Supplier>[] = [
  {
    header: "#",
    headerClassName: "w-[56px]",
    cell: (supplier) => (
      <span className="text-[12px] text-faint tabular-nums">
        {supplier.rank}
      </span>
    ),
  },
  {
    header: "Supplier",
    cell: (supplier) => (
      <span className="text-[13px] font-medium whitespace-nowrap text-strong">
        {supplier.name}
      </span>
    ),
  },
  {
    header: "Orders",
    align: "right",
    cell: (supplier) => (
      <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
        {supplier.orders}
      </span>
    ),
  },
  {
    header: "Amount",
    align: "right",
    cell: (supplier) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(supplier.amount)}
      </span>
    ),
  },
];

const categoryBreakdown = [
  { label: "Antibiotics", amount: formatCurrency(28500), meta: "(24%)", bar: 24 },
  {
    label: "Cardiovascular",
    amount: formatCurrency(22100),
    meta: "(19%)",
    bar: 19,
  },
  { label: "Analgesics", amount: formatCurrency(18700), meta: "(16%)", bar: 16 },
  { label: "Diabetes", amount: formatCurrency(15400), meta: "(13%)", bar: 13 },
  {
    label: "Gastrointestinal",
    amount: formatCurrency(12800),
    meta: "(11%)",
    bar: 11,
  },
  { label: "Others", amount: formatCurrency(19600), meta: "(17%)", bar: 17 },
];

export default function PurchaseReportsPage() {
  return (
    <div className="space-y-5">
      <ReportHeader
        title="Purchase Reports"
        description="Analyze your purchase patterns and supplier performance"
      />

      <ReportFilters from="2024-07-01" to="2024-12-31" />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <ReportStat
          label="Total Purchases"
          value={formatCurrency(132600)}
          icon={DollarSign}
          tone="info"
          delay={40}
        />
        <ReportStat
          label="Total Orders"
          value="63"
          icon={Package}
          tone="warning"
          delay={80}
        />
        <ReportStat
          label="Avg. Order"
          value={formatCurrency(2104.76)}
          icon={ChartColumnBig}
          tone="positive"
          delay={120}
        />
        <ReportStat
          label="vs Last Period"
          value="+5.3%"
          icon={TrendingDown}
          tone="negative"
          valueTone="positive"
          delay={160}
        />
      </div>

      <ReportTrendChart
        title="Monthly Purchase Trend"
        labels={monthlyPurchases.labels}
        values={monthlyPurchases.values}
        format="currency"
      />

      <div className="grid gap-5 xl:grid-cols-2">
        <ReportTableCard
          title="Top Suppliers"
          columns={supplierColumns}
          rows={suppliers}
          getRowKey={(supplier) => supplier.name}
          minWidth="min-w-[520px]"
        />
        <ReportBreakdown title="Purchases by Category" items={categoryBreakdown} />
      </div>
    </div>
  );
}
