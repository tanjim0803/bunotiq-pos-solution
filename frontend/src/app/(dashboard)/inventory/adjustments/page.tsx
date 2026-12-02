"use client";

import { useMemo, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Download,
  Minus,
  Plus,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import {
  SummaryCard,
  type SummaryTone,
} from "@/components/inventory/summary-card";
import {
  StatusBadge,
  type StatusTone,
} from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { Pagination } from "@/components/inventory/pagination";
import { NewAdjustmentModal } from "@/components/inventory/new-adjustment-modal";
import { cn } from "@/lib/utils";

type AdjustmentType = "Addition" | "Subtraction" | "Expiry" | "Damage";

type Adjustment = {
  id: string;
  medicine: string;
  reason: string;
  batch: string;
  type: AdjustmentType;
  before: number;
  after: number;
  change: number;
  date: string;
};

const adjustments: Adjustment[] = [
  {
    id: "ADJ-2024-001",
    medicine: "Amoxicillin 500mg",
    reason: "Found additional stock during inventory count",
    batch: "BAT-2024-001",
    type: "Addition",
    before: 150,
    after: 175,
    change: 25,
    date: "Dec 15, 2024",
  },
  {
    id: "ADJ-2024-002",
    medicine: "Paracetamol 500mg",
    reason: "Damaged boxes removed from inventory",
    batch: "BAT-2024-002",
    type: "Subtraction",
    before: 420,
    after: 395,
    change: -25,
    date: "Dec 14, 2024",
  },
  {
    id: "ADJ-2024-003",
    medicine: "Ibuprofen 400mg",
    reason: "Expired batch removed from shelf",
    batch: "BAT-2023-015",
    type: "Expiry",
    before: 45,
    after: 0,
    change: -45,
    date: "Dec 13, 2024",
  },
  {
    id: "ADJ-2024-004",
    medicine: "Salbutamol Inhaler",
    reason: "Leaking inhaler units disposed",
    batch: "BAT-2024-007",
    type: "Damage",
    before: 38,
    after: 35,
    change: -3,
    date: "Dec 12, 2024",
  },
  {
    id: "ADJ-2024-005",
    medicine: "Vitamin D3 1000IU",
    reason: "Received free promotional units from supplier",
    batch: "BAT-2024-008",
    type: "Addition",
    before: 160,
    after: 200,
    change: 40,
    date: "Dec 11, 2024",
  },
  {
    id: "ADJ-2024-006",
    medicine: "Cetirizine 10mg",
    reason: "Customer return processed",
    batch: "BAT-2024-006",
    type: "Subtraction",
    before: 215,
    after: 210,
    change: -5,
    date: "Dec 10, 2024",
  },
  {
    id: "ADJ-2024-007",
    medicine: "Metformin 500mg",
    reason: "Miscount correction from previous audit",
    batch: "BAT-2024-004",
    type: "Addition",
    before: 40,
    after: 50,
    change: 10,
    date: "Dec 9, 2024",
  },
  {
    id: "ADJ-2024-008",
    medicine: "Omeprazole 20mg",
    reason: "Water-damaged units from leak",
    batch: "BAT-2024-003",
    type: "Damage",
    before: 92,
    after: 89,
    change: -3,
    date: "Dec 8, 2024",
  },
];

const typeMeta: Record<
  AdjustmentType,
  { tone: StatusTone; icon: LucideIcon }
> = {
  Addition: { tone: "positive", icon: ArrowUp },
  Subtraction: { tone: "warning", icon: ArrowDown },
  Expiry: { tone: "info", icon: Minus },
  Damage: { tone: "negative", icon: Minus },
};

const stats: {
  key: "all" | AdjustmentType;
  label: string;
  tone: SummaryTone;
}[] = [
  { key: "all", label: "Total Adjustments", tone: "neutral" },
  { key: "Addition", label: "Additions", tone: "positive" },
  { key: "Subtraction", label: "Subtractions", tone: "warning" },
  { key: "Damage", label: "Damages", tone: "negative" },
];

const typeOptions = [
  { value: "all", label: "All" },
  { value: "Addition", label: "Addition" },
  { value: "Subtraction", label: "Subtraction" },
  { value: "Expiry", label: "Expiry" },
  { value: "Damage", label: "Damage" },
];

const PAGE_SIZE = 10;

const columns: TableColumn<Adjustment>[] = [
  {
    header: "Adjustment #",
    cell: (adjustment) => (
      <span className="text-[12.5px] font-medium whitespace-nowrap text-strong">
        {adjustment.id}
      </span>
    ),
  },
  {
    header: "Medicine",
    cell: (adjustment) => (
      <div className="min-w-0">
        <p className="truncate text-[13px] font-medium whitespace-nowrap text-strong">
          {adjustment.medicine}
        </p>
        <p className="mt-0.5 max-w-[230px] truncate text-[11px] text-faint">
          {adjustment.reason}
        </p>
      </div>
    ),
  },
  {
    header: "Batch",
    cell: (adjustment) => (
      <span className="font-mono text-[11.5px] whitespace-nowrap text-body">
        {adjustment.batch}
      </span>
    ),
  },
  {
    header: "Type",
    cell: (adjustment) => {
      const meta = typeMeta[adjustment.type];
      const Icon = meta.icon;
      return (
        <StatusBadge tone={meta.tone}>
          <Icon className="size-2.5" strokeWidth={2.6} />
          {adjustment.type}
        </StatusBadge>
      );
    },
  },
  {
    header: "Qty Before",
    align: "center",
    cell: (adjustment) => (
      <span className="text-[12.5px] text-body tabular-nums">
        {adjustment.before}
      </span>
    ),
  },
  {
    header: "Qty After",
    align: "center",
    cell: (adjustment) => (
      <span className="text-[12.5px] text-body tabular-nums">
        {adjustment.after}
      </span>
    ),
  },
  {
    header: "Change",
    align: "center",
    cell: (adjustment) => (
      <span
        className={cn(
          "text-[12.5px] font-semibold tabular-nums",
          adjustment.change >= 0 ? "text-positive" : "text-negative"
        )}
      >
        {adjustment.change > 0 ? "+" : ""}
        {adjustment.change}
      </span>
    ),
  },
  {
    header: "Date",
    cell: (adjustment) => (
      <span className="text-[12px] whitespace-nowrap text-faint">
        {adjustment.date}
      </span>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (adjustment) => <RowMenu label={adjustment.id} />,
  },
];

export default function StockAdjustmentsPage() {
  const [query, setQuery] = useState("");
  const [type, setType] = useState("all");
  const [cardFilter, setCardFilter] = useState<"all" | AdjustmentType>("all");
  const [addOpen, setAddOpen] = useState(false);
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return adjustments.filter((adjustment) => {
      const matchesQuery =
        term.length === 0 ||
        adjustment.medicine.toLowerCase().includes(term) ||
        adjustment.id.toLowerCase().includes(term) ||
        adjustment.batch.toLowerCase().includes(term);

      const matchesCard =
        cardFilter === "all" || adjustment.type === cardFilter;
      const matchesType = type === "all" || adjustment.type === type;

      return matchesQuery && matchesCard && matchesType;
    });
  }, [query, type, cardFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const rows = filtered.slice(
    (currentPage - 1) * PAGE_SIZE,
    currentPage * PAGE_SIZE
  );
  const from = filtered.length === 0 ? 0 : (currentPage - 1) * PAGE_SIZE + 1;
  const to = Math.min(currentPage * PAGE_SIZE, filtered.length);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Stock Adjustments"
        description={`Track and manage inventory adjustments (${adjustments.length} records)`}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              New Adjustment
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((stat) => (
          <SummaryCard
            key={stat.key}
            label={stat.label}
            value={
              stat.key === "all"
                ? adjustments.length
                : adjustments.filter((entry) => entry.type === stat.key).length
            }
            tone={stat.tone}
            valueTone={stat.key === "all" ? "neutral" : stat.tone}
            active={cardFilter === stat.key && stat.key !== "all"}
            onClick={() => setCardFilter(stat.key)}
          />
        ))}
      </div>

      <Toolbar className="flex flex-col gap-3 md:flex-row md:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search by medicine, adjustment #, or batch..."
          value={query}
          onChange={setQuery}
        />
        <Select
          ariaLabel="Filter adjustments by type"
          options={typeOptions}
          value={type}
          onChange={(value) => {
            setType(value);
            setPage(1);
          }}
          className="md:w-[150px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(adjustment) => adjustment.id}
        minWidth="min-w-[1180px]"
        emptyMessage="No adjustments match your search."
        footer={
          <Pagination
            summary={`Showing ${from} to ${to} of ${filtered.length} adjustments`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />

      <NewAdjustmentModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
