import type { Metadata } from "next";
import { Ban, Info, TriangleAlert } from "lucide-react";
import { ReportHeader } from "@/components/reports/report-header";
import { ReportFilters } from "@/components/reports/report-filters";
import { ReportStat } from "@/components/reports/report-stat";
import {
  ReportTableCard,
  type ReportColumn,
} from "@/components/reports/report-table";
import { formatCurrency } from "@/lib/format";

export const metadata: Metadata = {
  title: "Expiry Reports — BunotiQ",
};

type ExpiringMedicine = {
  name: string;
  category: string;
  batch: string;
  expiry: string;
  qty: number;
  value: number;
};

const medicines: ExpiringMedicine[] = [
  {
    name: "Amoxicillin 250mg",
    category: "Antibiotics",
    batch: "BAT-2024-006",
    expiry: "Dec 22, 2024",
    qty: 45,
    value: 405,
  },
  {
    name: "Paracetamol Syrup",
    category: "Analgesics",
    batch: "BAT-2023-020",
    expiry: "Dec 28, 2024",
    qty: 30,
    value: 180,
  },
  {
    name: "Ibuprofen 400mg",
    category: "Analgesics",
    batch: "BAT-2023-015",
    expiry: "Jun 10, 2024",
    qty: 0,
    value: 0,
  },
  {
    name: "Cough Syrup DX",
    category: "Respiratory",
    batch: "BAT-2024-009",
    expiry: "Jan 12, 2025",
    qty: 23,
    value: 345,
  },
  {
    name: "Vitamin B Complex",
    category: "Vitamins",
    batch: "BAT-2024-010",
    expiry: "Jan 18, 2025",
    qty: 89,
    value: 623,
  },
  {
    name: "Omeprazole 10mg",
    category: "Gastrointestinal",
    batch: "BAT-2024-011",
    expiry: "Feb 5, 2025",
    qty: 67,
    value: 1005,
  },
  {
    name: "Cetirizine 10mg",
    category: "Antihistamines",
    batch: "BAT-2024-012",
    expiry: "Mar 15, 2025",
    qty: 120,
    value: 720,
  },
  {
    name: "Metformin 250mg",
    category: "Diabetes",
    batch: "BAT-2024-013",
    expiry: "Apr 20, 2025",
    qty: 55,
    value: 550,
  },
  {
    name: "Atorvastatin 10mg",
    category: "Cardiovascular",
    batch: "BAT-2024-014",
    expiry: "May 10, 2025",
    qty: 40,
    value: 800,
  },
  {
    name: "Losartan 25mg",
    category: "Cardiovascular",
    batch: "BAT-2024-016",
    expiry: "Jun 30, 2025",
    qty: 35,
    value: 612,
  },
];

const columns: ReportColumn<ExpiringMedicine>[] = [
  {
    header: "Medicine",
    cell: (medicine) => (
      <div className="min-w-0">
        <p className="text-[13px] font-medium whitespace-nowrap text-strong">
          {medicine.name}
        </p>
        <p className="mt-0.5 text-[11.5px] whitespace-nowrap text-faint">
          {medicine.category}
        </p>
      </div>
    ),
  },
  {
    header: "Batch",
    cell: (medicine) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {medicine.batch}
      </span>
    ),
  },
  {
    header: "Expiry Date",
    cell: (medicine) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {medicine.expiry}
      </span>
    ),
  },
  {
    header: "Qty",
    align: "right",
    cell: (medicine) => (
      <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
        {medicine.qty}
      </span>
    ),
  },
  {
    header: "Value",
    align: "right",
    cell: (medicine) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(medicine.value)}
      </span>
    ),
  },
  {
    header: "Status",
    align: "right",
    cell: () => (
      <span className="text-[12.5px] font-medium whitespace-nowrap text-negative">
        Expired
      </span>
    ),
  },
];

export default function ExpiryReportsPage() {
  return (
    <div className="space-y-5">
      <ReportHeader
        title="Expiry Reports"
        description="Monitor medicine expiry dates and minimize losses"
      />

      <ReportFilters from="2024-07-01" to="2025-06-30" />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <ReportStat
          label="Expired"
          value="10"
          icon={Ban}
          tone="negative"
          delay={40}
        />
        <ReportStat
          label="Expiring in 7 days"
          value="0"
          icon={TriangleAlert}
          tone="warning"
          delay={80}
        />
        <ReportStat
          label="Expiring in 30 days"
          value="0"
          icon={TriangleAlert}
          tone="warning"
          delay={120}
        />
        <ReportStat
          label="Total at Risk"
          value="10"
          icon={Info}
          tone="info"
          delay={160}
        />
      </div>

      <ReportTableCard
        title="Expiring Medicines Detail"
        columns={columns}
        rows={medicines}
        getRowKey={(medicine) => medicine.batch}
        minWidth="min-w-[900px]"
      />
    </div>
  );
}
