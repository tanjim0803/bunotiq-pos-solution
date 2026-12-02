"use client";

import { useMemo, useState } from "react";
import { Download } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge } from "@/components/inventory/status-badge";
import { cn } from "@/lib/utils";

type StockRow = {
  name: string;
  sku: string;
  location: string;
  available: number;
  reserved: number;
  reorder: number;
};

const stockRows: StockRow[] = [
  {
    name: "Amoxicillin 500mg",
    sku: "MED-001",
    location: "Shelf A1",
    available: 156,
    reserved: 10,
    reorder: 50,
  },
  {
    name: "Paracetamol 500mg",
    sku: "MED-002",
    location: "Shelf A2",
    available: 420,
    reserved: 20,
    reorder: 100,
  },
  {
    name: "Metformin 500mg",
    sku: "MED-004",
    location: "Shelf B1",
    available: 45,
    reserved: 5,
    reorder: 50,
  },
  {
    name: "Ciprofloxacin 500mg",
    sku: "MED-009",
    location: "Shelf A3",
    available: 0,
    reserved: 0,
    reorder: 30,
  },
  {
    name: "Losartan 50mg",
    sku: "MED-011",
    location: "Shelf C1",
    available: 8,
    reserved: 2,
    reorder: 25,
  },
  {
    name: "Azithromycin 250mg",
    sku: "MED-013",
    location: "Shelf A4",
    available: 3,
    reserved: 0,
    reorder: 20,
  },
  {
    name: "Omeprazole 20mg",
    sku: "MED-003",
    location: "Shelf B2",
    available: 89,
    reserved: 8,
    reorder: 30,
  },
  {
    name: "Amlodipine 5mg",
    sku: "MED-005",
    location: "Shelf C2",
    available: 78,
    reserved: 5,
    reorder: 30,
  },
  {
    name: "Cetirizine 10mg",
    sku: "MED-006",
    location: "Shelf D1",
    available: 210,
    reserved: 15,
    reorder: 50,
  },
  {
    name: "Vitamin D3 1000IU",
    sku: "MED-008",
    location: "Shelf E1",
    available: 167,
    reserved: 10,
    reorder: 40,
  },
];

type StockStatus = "In Stock" | "Low Stock" | "Out Of-Stock";

function getStatus(row: StockRow): StockStatus {
  if (row.available === 0) return "Out Of-Stock";
  if (row.available <= row.reorder) return "Low Stock";
  return "In Stock";
}

const statusOptions = [
  { value: "all", label: "All Status" },
  { value: "in", label: "In Stock" },
  { value: "low", label: "Low Stock" },
  { value: "out", label: "Out Of-Stock" },
];

const statusTone: Record<StockStatus, "positive" | "warning" | "negative"> = {
  "In Stock": "positive",
  "Low Stock": "warning",
  "Out Of-Stock": "negative",
};

const columns: TableColumn<StockRow>[] = [
  {
    header: "Medicine",
    cell: (row) => (
      <div className="min-w-0">
        <p className="truncate text-[13px] font-medium whitespace-nowrap text-strong">
          {row.name}
        </p>
        <p className="mt-0.5 text-[11px] text-faint">{row.sku}</p>
      </div>
    ),
  },
  {
    header: "Location",
    cell: (row) => (
      <span className="text-[12.5px] whitespace-nowrap text-body">
        {row.location}
      </span>
    ),
  },
  {
    header: "Available",
    cell: (row) => {
      const status = getStatus(row);
      return (
        <span
          className={cn(
            "text-[13px] font-semibold tabular-nums",
            status === "Out Of-Stock"
              ? "text-negative"
              : status === "Low Stock"
                ? "text-warning"
                : "text-strong"
          )}
        >
          {row.available}
        </span>
      );
    },
  },
  {
    header: "Reserved",
    cell: (row) => (
      <span className="text-[13px] text-subtle tabular-nums">
        {row.reserved}
      </span>
    ),
  },
  {
    header: "Reorder",
    cell: (row) => (
      <span className="text-[13px] text-subtle tabular-nums">
        {row.reorder}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (row) => {
      const status = getStatus(row);
      return <StatusBadge tone={statusTone[status]}>{status}</StatusBadge>;
    },
  },
];

export default function StockLevelsPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return stockRows.filter((row) => {
      const matchesQuery =
        term.length === 0 ||
        row.name.toLowerCase().includes(term) ||
        row.sku.toLowerCase().includes(term) ||
        row.location.toLowerCase().includes(term);

      const current = getStatus(row);
      const matchesStatus =
        status === "all" ||
        (status === "in" && current === "In Stock") ||
        (status === "low" && current === "Low Stock") ||
        (status === "out" && current === "Out Of-Stock");

      return matchesQuery && matchesStatus;
    });
  }, [query, status]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Stock Levels"
        description="Monitor current inventory levels across all locations"
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            Export
          </ActionButton>
        }
      />

      <Toolbar className="flex flex-col gap-3 md:flex-row md:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search..."
          value={query}
          onChange={setQuery}
        />
        <Select
          ariaLabel="Filter stock by status"
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="md:w-[150px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={filtered}
        getRowKey={(row) => row.sku}
        minWidth="min-w-[900px]"
        emptyMessage="No stock records match your search."
      />
    </div>
  );
}
