import type { Metadata } from "next";
import {
  ChartColumnBig,
  DollarSign,
  ShoppingCart,
  TrendingUp,
} from "lucide-react";
import { ReportHeader } from "@/components/reports/report-header";
import { ReportFilters } from "@/components/reports/report-filters";
import { ReportStat } from "@/components/reports/report-stat";
import { ReportTrendChart } from "@/components/reports/report-trend-chart";
import {
  ReportTableCard,
  type ReportColumn,
} from "@/components/reports/report-table";
import { formatCurrency } from "@/lib/format";

export const metadata: Metadata = {
  title: "Sales Reports — BunotiQ",
};

const monthlySales = {
  labels: ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
  values: [26700, 31200, 29800, 33500, 35200, 38100],
};

type TopMedicine = {
  rank: number;
  name: string;
  units: number;
  revenue: number;
};

const topMedicines: TopMedicine[] = [
  { rank: 1, name: "Paracetamol 500mg", units: 312, revenue: 1560 },
  { rank: 2, name: "Vitamin D3 1000IU", units: 234, revenue: 1872 },
  { rank: 3, name: "Amoxicillin 500mg", units: 245, revenue: 2450 },
  { rank: 4, name: "Cetirizine 10mg", units: 198, revenue: 1188 },
  { rank: 5, name: "Omeprazole 20mg", units: 189, revenue: 2835 },
];

type Cashier = { name: string; sales: number; amount: number };

const cashiers: Cashier[] = [
  { name: "Sarah Wilson", sales: 42, amount: 6850 },
  { name: "Mike Johnson", sales: 35, amount: 5420 },
  { name: "Admin", sales: 28, amount: 4100 },
];

const medicineColumns: ReportColumn<TopMedicine>[] = [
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
    header: "Medicine",
    cell: (medicine) => (
      <span className="text-[13px] font-medium whitespace-nowrap text-strong">
        {medicine.name}
      </span>
    ),
  },
  {
    header: "Units",
    align: "right",
    cell: (medicine) => (
      <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
        {medicine.units}
      </span>
    ),
  },
  {
    header: "Revenue",
    align: "right",
    cell: (medicine) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(medicine.revenue)}
      </span>
    ),
  },
];

const cashierColumns: ReportColumn<Cashier>[] = [
  {
    header: "Cashier",
    cell: (cashier) => (
      <span className="text-[13px] font-medium whitespace-nowrap text-strong">
        {cashier.name}
      </span>
    ),
  },
  {
    header: "Sales",
    align: "right",
    cell: (cashier) => (
      <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
        {cashier.sales}
      </span>
    ),
  },
  {
    header: "Amount",
    align: "right",
    cell: (cashier) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(cashier.amount)}
      </span>
    ),
  },
];

export default function SalesReportsPage() {
  return (
    <div className="space-y-5">
      <ReportHeader
        title="Sales Reports"
        description="Analyze your pharmacy sales performance"
      />

      <ReportFilters from="2024-07-01" to="2024-12-31" />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <ReportStat
          label="Total Sales"
          value={formatCurrency(194500)}
          icon={DollarSign}
          tone="brand"
          delay={40}
        />
        <ReportStat
          label="Total Orders"
          value="1,043"
          icon={ShoppingCart}
          tone="info"
          delay={80}
        />
        <ReportStat
          label="Avg. Order"
          value={formatCurrency(186.48)}
          icon={ChartColumnBig}
          tone="positive"
          delay={120}
        />
        <ReportStat
          label="Growth"
          value="+8.2%"
          icon={TrendingUp}
          tone="positive"
          valueTone="positive"
          delay={160}
        />
      </div>

      <ReportTrendChart
        title="Monthly Sales Trend"
        labels={monthlySales.labels}
        values={monthlySales.values}
        format="currency"
      />

      <div className="grid gap-5 xl:grid-cols-2">
        <ReportTableCard
          title="Top Selling Medicines"
          columns={medicineColumns}
          rows={topMedicines}
          getRowKey={(medicine) => medicine.name}
          minWidth="min-w-[480px]"
        />
        <ReportTableCard
          title="Sales by Cashier"
          columns={cashierColumns}
          rows={cashiers}
          getRowKey={(cashier) => cashier.name}
          minWidth="min-w-[420px]"
        />
      </div>
    </div>
  );
}
