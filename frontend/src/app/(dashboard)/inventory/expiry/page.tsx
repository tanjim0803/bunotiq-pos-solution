"use client";

import { useMemo, useState } from "react";
import {
  Ban,
  CircleAlert,
  Clock,
  Download,
  TriangleAlert,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import {
  SummaryCard,
  type SummaryTone,
} from "@/components/inventory/summary-card";
import { StatusBadge } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";

type ExpiryBucket = "expired" | "7" | "30" | "90";

type ExpiryItem = {
  medicine: string;
  category: string;
  batch: string;
  expiry: string;
  quantity: number;
  bucket: ExpiryBucket;
};

const expiryItems: ExpiryItem[] = [
  {
    medicine: "Amoxicillin 250mg",
    category: "Antibiotics",
    batch: "BAT-2024-006",
    expiry: "Dec 22, 2024",
    quantity: 45,
    bucket: "expired",
  },
  {
    medicine: "Paracetamol Syrup",
    category: "Analgesics",
    batch: "BAT-2023-029",
    expiry: "Dec 28, 2024",
    quantity: 30,
    bucket: "7",
  },
  {
    medicine: "Ibuprofen 400mg",
    category: "Analgesics",
    batch: "BAT-2023-015",
    expiry: "Jun 10, 2024",
    quantity: 0,
    bucket: "7",
  },
  {
    medicine: "Cough Syrup DX",
    category: "Respiratory",
    batch: "BAT-2024-009",
    expiry: "Jan 12, 2025",
    quantity: 23,
    bucket: "30",
  },
  {
    medicine: "Vitamin B Complex",
    category: "Vitamins",
    batch: "BAT-2024-019",
    expiry: "Jan 18, 2025",
    quantity: 89,
    bucket: "30",
  },
  {
    medicine: "Omeprazole 10mg",
    category: "Gastrointestinal",
    batch: "BAT-2024-011",
    expiry: "Feb 5, 2025",
    quantity: 67,
    bucket: "30",
  },
  {
    medicine: "Cetirizine 10mg",
    category: "Antihistamines",
    batch: "BAT-2024-012",
    expiry: "Mar 15, 2025",
    quantity: 120,
    bucket: "90",
  },
  {
    medicine: "Metformin 250mg",
    category: "Diabetes",
    batch: "BAT-2024-013",
    expiry: "Apr 20, 2025",
    quantity: 55,
    bucket: "90",
  },
];

type FilterKey = "all" | ExpiryBucket;

const summary: {
  key: FilterKey;
  label: string;
  icon: LucideIcon;
  tone: SummaryTone;
}[] = [
  { key: "all", label: "All", icon: Clock, tone: "brand" },
  { key: "expired", label: "Expired", icon: Ban, tone: "negative" },
  { key: "7", label: "Within 7 days", icon: TriangleAlert, tone: "negative" },
  {
    key: "30",
    label: "Within 30 days",
    icon: TriangleAlert,
    tone: "warning",
  },
  {
    key: "90",
    label: "Within 90 days",
    icon: CircleAlert,
    tone: "info",
  },
];

const columns: TableColumn<ExpiryItem>[] = [
  {
    header: "Medicine",
    cell: (item) => (
      <div className="min-w-0">
        <p className="truncate text-[13px] font-medium whitespace-nowrap text-strong">
          {item.medicine}
        </p>
        <p className="mt-0.5 text-[11px] text-faint">{item.category}</p>
      </div>
    ),
  },
  {
    header: "Batch",
    cell: (item) => (
      <span className="font-mono text-[11.5px] whitespace-nowrap text-body">
        {item.batch}
      </span>
    ),
  },
  {
    header: "Expiry Date",
    cell: (item) => (
      <span className="text-[12.5px] font-medium whitespace-nowrap text-negative">
        {item.expiry}
      </span>
    ),
  },
  {
    header: "Quantity",
    cell: (item) => (
      <span className="text-[13px] font-semibold text-strong tabular-nums">
        {item.quantity}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: () => <StatusBadge tone="negative">Expired</StatusBadge>,
  },
  {
    header: "Action",
    align: "right",
    cell: (item) => <RowMenu label={item.medicine} />,
  },
];

export default function ExpiryManagementPage() {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<FilterKey>("all");

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return expiryItems.filter((item) => {
      const matchesQuery =
        term.length === 0 ||
        item.medicine.toLowerCase().includes(term) ||
        item.batch.toLowerCase().includes(term);

      const matchesFilter = filter === "all" || item.bucket === filter;

      return matchesQuery && matchesFilter;
    });
  }, [query, filter]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Expiry Management"
        description="Track and manage medicine expiry dates"
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            Export Report
          </ActionButton>
        }
      />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
        {summary.map((item) => (
          <SummaryCard
            key={item.key}
            label={item.label}
            value={
              item.key === "all"
                ? expiryItems.length
                : expiryItems.filter((entry) => entry.bucket === item.key).length
            }
            icon={item.icon}
            tone={item.tone}
            active={filter === item.key}
            onClick={() => setFilter(item.key)}
          />
        ))}
      </div>

      <Toolbar>
        <SearchField
          placeholder="Search by medicine name or batch number..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={filtered}
        getRowKey={(item) => item.batch}
        minWidth="min-w-[1000px]"
        emptyMessage="No expiring medicines match your filters."
      />
    </div>
  );
}
