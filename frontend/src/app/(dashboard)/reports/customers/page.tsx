import type { Metadata } from "next";
import {
  ChartColumnBig,
  DollarSign,
  UserPlus,
  Users,
} from "lucide-react";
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
  title: "Customer Reports — BunotiQ",
};

const newCustomers = {
  labels: ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
  values: [12, 15, 18, 14, 20, 22],
};

type TopCustomer = {
  rank: number;
  name: string;
  group: string;
  purchases: number;
};

const topCustomers: TopCustomer[] = [
  { rank: 1, name: "Sarah Johnson", group: "Premium", purchases: 7800 },
  { rank: 2, name: "Emily Davis", group: "Premium", purchases: 5680 },
  { rank: 3, name: "Maria Garcia", group: "Senior", purchases: 3200 },
  { rank: 4, name: "John Smith", group: "Regular", purchases: 2450 },
  { rank: 5, name: "Jennifer White", group: "Senior", purchases: 2100 },
  { rank: 6, name: "Robert Wilson", group: "Regular", purchases: 1890 },
];

const columns: ReportColumn<TopCustomer>[] = [
  {
    header: "#",
    headerClassName: "w-[56px]",
    cell: (customer) => (
      <span className="text-[12px] text-faint tabular-nums">
        {customer.rank}
      </span>
    ),
  },
  {
    header: "Customer",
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
    header: "Purchases",
    align: "right",
    cell: (customer) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(customer.purchases)}
      </span>
    ),
  },
];

const groupRevenue = [
  { label: "Premium", value: 128500 },
  { label: "Regular", value: 45200 },
  { label: "Senior Citizen", value: 34800 },
  { label: "Corporate", value: 89400 },
  { label: "Wholesale", value: 234600 },
  { label: "Insurance", value: 67300 },
];

const maxGroupRevenue = Math.max(...groupRevenue.map((group) => group.value));

const groupBreakdown = groupRevenue.map((group) => ({
  label: group.label,
  amount: formatCurrency(group.value),
  bar: (group.value / maxGroupRevenue) * 100,
}));

export default function CustomerReportsPage() {
  return (
    <div className="space-y-5">
      <ReportHeader
        title="Customer Reports"
        description="Analyze customer demographics and purchasing behavior"
      />

      <ReportFilters from="2024-07-01" to="2024-12-31" />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <ReportStat
          label="Total Customers"
          value="392"
          icon={Users}
          tone="positive"
          delay={40}
        />
        <ReportStat
          label="New This Period"
          value="101"
          icon={UserPlus}
          tone="positive"
          delay={80}
        />
        <ReportStat
          label="Total Revenue"
          value={formatCurrency(599800)}
          icon={DollarSign}
          tone="info"
          delay={120}
        />
        <ReportStat
          label="Avg. Spend"
          value={formatCurrency(1530.1)}
          icon={ChartColumnBig}
          tone="positive"
          delay={160}
        />
      </div>

      <ReportTrendChart
        title="New Customers per Month"
        labels={newCustomers.labels}
        values={newCustomers.values}
      />

      <div className="grid gap-5 xl:grid-cols-2">
        <ReportTableCard
          title="Top Customers"
          columns={columns}
          rows={topCustomers}
          getRowKey={(customer) => customer.name}
          minWidth="min-w-[460px]"
        />
        <ReportBreakdown title="Revenue by Group" items={groupBreakdown} />
      </div>
    </div>
  );
}
