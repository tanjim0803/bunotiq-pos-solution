import type { Metadata } from "next";
import { Ban, Boxes, ChartColumnBig, TriangleAlert } from "lucide-react";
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
  title: "Inventory Reports — BunotiQ",
};

const stockByCategory = {
  labels: [
    "Antib",
    "Analg",
    "Cardi",
    "Diabe",
    "Respi",
    "Antih",
    "Gastr",
    "Vitam",
  ],
  values: [45, 38, 32, 28, 24, 22, 30, 35],
};

type LowStockItem = {
  name: string;
  category: string;
  stock: number;
  reorder: number;
};

const lowStock: LowStockItem[] = [
  { name: "Losartan 50mg", category: "Cardiovascular", stock: 8, reorder: 20 },
  { name: "Azithromycin 250mg", category: "Antibiotics", stock: 3, reorder: 15 },
  { name: "Metformin 500mg", category: "Diabetes", stock: 45, reorder: 50 },
  {
    name: "Salbutamol Inhaler",
    category: "Respiratory",
    stock: 34,
    reorder: 40,
  },
];

type InventoryValueItem = { name: string; stock: number; value: number };

const inventoryValue: InventoryValueItem[] = [
  { name: "Atorvastatin 20mg", stock: 95, value: 2279.05 },
  { name: "Amlodipine 5mg", stock: 78, value: 1559.22 },
  { name: "Pantoprazole 40mg", stock: 92, value: 1931.08 },
  { name: "Salbutamol Inhaler", stock: 34, value: 1325.66 },
  { name: "Omeprazole 20mg", stock: 89, value: 1646.5 },
];

const lowStockColumns: ReportColumn<LowStockItem>[] = [
  {
    header: "Medicine",
    cell: (item) => (
      <div className="min-w-0">
        <p className="text-[13px] font-medium whitespace-nowrap text-strong">
          {item.name}
        </p>
        <p className="mt-0.5 text-[11.5px] whitespace-nowrap text-faint">
          {item.category}
        </p>
      </div>
    ),
  },
  {
    header: "Stock",
    align: "right",
    cell: (item) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-warning tabular-nums">
        {item.stock}
      </span>
    ),
  },
  {
    header: "Reorder",
    align: "right",
    cell: (item) => (
      <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
        {item.reorder}
      </span>
    ),
  },
];

const inventoryValueColumns: ReportColumn<InventoryValueItem>[] = [
  {
    header: "Medicine",
    cell: (item) => (
      <span className="text-[13px] font-medium whitespace-nowrap text-strong">
        {item.name}
      </span>
    ),
  },
  {
    header: "Stock",
    align: "right",
    cell: (item) => (
      <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
        {item.stock}
      </span>
    ),
  },
  {
    header: "Value",
    align: "right",
    cell: (item) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(item.value)}
      </span>
    ),
  },
];

export default function InventoryReportsPage() {
  return (
    <div className="space-y-5">
      <ReportHeader
        title="Inventory Reports"
        description="Monitor stock levels and inventory value"
      />

      <ReportFilters from="2024-07-01" to="2024-12-31" />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <ReportStat
          label="Total Items"
          value="254"
          icon={Boxes}
          tone="brand"
          delay={40}
        />
        <ReportStat
          label="Inventory Value"
          value={formatCurrency(77400)}
          icon={ChartColumnBig}
          tone="positive"
          delay={80}
        />
        <ReportStat
          label="Low Stock"
          value="4"
          icon={TriangleAlert}
          tone="warning"
          delay={120}
        />
        <ReportStat
          label="Out of Stock"
          value="7"
          icon={Ban}
          tone="negative"
          delay={160}
        />
      </div>

      <ReportTrendChart
        title="Stock by Category"
        labels={stockByCategory.labels}
        values={stockByCategory.values}
      />

      <div className="grid gap-5 xl:grid-cols-2">
        <ReportTableCard
          title="Low Stock Alert"
          columns={lowStockColumns}
          rows={lowStock}
          getRowKey={(item) => item.name}
          minWidth="min-w-[480px]"
        />
        <ReportTableCard
          title="Top Inventory Value"
          columns={inventoryValueColumns}
          rows={inventoryValue}
          getRowKey={(item) => item.name}
          minWidth="min-w-[480px]"
        />
      </div>
    </div>
  );
}
