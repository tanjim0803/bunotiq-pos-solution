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
import { Pagination } from "@/components/inventory/pagination";

type Batch = {
  medicine: string;
  supplier: string;
  batchNo: string;
  expiry: string;
  remaining: number;
  total: number;
  price: number;
  status: "Active" | "Expired";
};

const batches: Batch[] = [
  {
    medicine: "Amoxicillin 500mg",
    supplier: "PharmaCorp Distribution",
    batchNo: "BAT-2024-001",
    expiry: "Jan 15, 2025",
    remaining: 156,
    total: 500,
    price: 12.99,
    status: "Active",
  },
  {
    medicine: "Paracetamol 500mg",
    supplier: "GlobalMed Supply",
    batchNo: "BAT-2024-002",
    expiry: "Mar 20, 2026",
    remaining: 420,
    total: 1000,
    price: 5.99,
    status: "Active",
  },
  {
    medicine: "Ibuprofen 400mg",
    supplier: "GlobalMed Supply",
    batchNo: "BAT-2023-015",
    expiry: "Jun 10, 2024",
    remaining: 0,
    total: 300,
    price: 6.99,
    status: "Expired",
  },
  {
    medicine: "Omeprazole 20mg",
    supplier: "MediCare Distributors",
    batchNo: "BAT-2024-003",
    expiry: "Feb 28, 2026",
    remaining: 89,
    total: 400,
    price: 18.5,
    status: "Active",
  },
  {
    medicine: "Metformin 500mg",
    supplier: "PharmaCorp Distribution",
    batchNo: "BAT-2024-004",
    expiry: "Apr 12, 2025",
    remaining: 45,
    total: 250,
    price: 15.99,
    status: "Active",
  },
  {
    medicine: "Cetirizine 10mg",
    supplier: "MediCare Distributors",
    batchNo: "BAT-2024-005",
    expiry: "May 1, 2026",
    remaining: 210,
    total: 600,
    price: 7.99,
    status: "Active",
  },
  {
    medicine: "Amoxicillin 250mg",
    supplier: "PharmaCorp Distribution",
    batchNo: "BAT-2024-006",
    expiry: "Dec 22, 2024",
    remaining: 45,
    total: 200,
    price: 9.99,
    status: "Active",
  },
  {
    medicine: "Salbutamol Inhaler",
    supplier: "GlobalMed Supply",
    batchNo: "BAT-2024-007",
    expiry: "Jan 20, 2025",
    remaining: 34,
    total: 100,
    price: 38.99,
    status: "Active",
  },
  {
    medicine: "Paracetamol Syrup",
    supplier: "GlobalMed Supply",
    batchNo: "BAT-2023-020",
    expiry: "Aug 10, 2024",
    remaining: 0,
    total: 150,
    price: 8.5,
    status: "Expired",
  },
  {
    medicine: "Vitamin D3 1000IU",
    supplier: "HealthFirst Pharmacy",
    batchNo: "BAT-2024-008",
    expiry: "Jul 1, 2026",
    remaining: 167,
    total: 500,
    price: 9.99,
    status: "Active",
  },
];

const statusOptions = [
  { value: "all", label: "All Status" },
  { value: "active", label: "Active" },
  { value: "expired", label: "Expired" },
];

const columns: TableColumn<Batch>[] = [
  {
    header: "Medicine",
    cell: (batch) => (
      <div className="min-w-0">
        <p className="truncate text-[13px] font-medium whitespace-nowrap text-strong">
          {batch.medicine}
        </p>
        <p className="mt-0.5 truncate text-[11px] text-faint">
          {batch.supplier}
        </p>
      </div>
    ),
  },
  {
    header: "Batch No",
    cell: (batch) => (
      <span className="font-mono text-[11.5px] whitespace-nowrap text-body">
        {batch.batchNo}
      </span>
    ),
  },
  {
    header: "Expiry",
    cell: (batch) => (
      <div className="whitespace-nowrap">
        <p className="text-[12.5px] text-body">{batch.expiry}</p>
        <p className="mt-0.5 text-[10.5px] text-negative">Expired</p>
      </div>
    ),
  },
  {
    header: "Remaining",
    cell: (batch) => (
      <span className="text-[13px] whitespace-nowrap tabular-nums">
        <span className="font-semibold text-strong">{batch.remaining}</span>
        <span className="font-normal text-subtle"> / {batch.total}</span>
      </span>
    ),
  },
  {
    header: "Price",
    cell: (batch) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        ${batch.price.toFixed(2)}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (batch) =>
      batch.status === "Active" ? (
        <StatusBadge tone="positive">Active</StatusBadge>
      ) : (
        <StatusBadge tone="negative">Expired</StatusBadge>
      ),
  },
];

export default function BatchesPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return batches.filter((batch) => {
      const matchesQuery =
        term.length === 0 ||
        batch.medicine.toLowerCase().includes(term) ||
        batch.batchNo.toLowerCase().includes(term);

      const matchesStatus =
        status === "all" || batch.status.toLowerCase() === status;

      return matchesQuery && matchesStatus;
    });
  }, [query, status]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Batches"
        description={`Track medicine batches and expiry dates (${batches.length} batches)`}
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
          placeholder="Search by medicine name or batch number..."
          value={query}
          onChange={setQuery}
        />
        <Select
          ariaLabel="Filter batches by status"
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="md:w-[140px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={filtered}
        getRowKey={(batch) => batch.batchNo}
        minWidth="min-w-[1000px]"
        emptyMessage="No batches match your search."
        footer={
          <Pagination
            variant="fraction"
            summary={`Showing ${filtered.length === 0 ? 0 : 1} to ${filtered.length} of ${filtered.length}`}
            page={1}
            totalPages={1}
          />
        }
      />
    </div>
  );
}
