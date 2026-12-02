"use client";

import { useMemo, useState } from "react";
import { Download, Plus } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { SummaryCard } from "@/components/inventory/summary-card";
import { Pagination } from "@/components/inventory/pagination";
import { CreateReturnModal } from "@/components/purchases/create-return-modal";
import { formatCurrency } from "@/lib/format";

type ReturnStatus = "Approved" | "Pending" | "Rejected" | "Completed";

type PurchaseReturn = {
  reference: string;
  medicine: string;
  reason: string;
  supplier: string;
  qty: number;
  refund: number;
  status: ReturnStatus;
  date: string;
};

const returns: PurchaseReturn[] = [
  {
    reference: "PR-2024-001",
    medicine: "Amoxicillin 250mg",
    reason: "Damaged packaging",
    supplier: "PharmaCorp Distribution",
    qty: 20,
    refund: 170,
    status: "Approved",
    date: "Dec 14, 2024",
  },
  {
    reference: "PR-2024-002",
    medicine: "Paracetamol Syrup",
    reason: "Wrong batch received",
    supplier: "GlobalMed Supply",
    qty: 15,
    refund: 75,
    status: "Pending",
    date: "Dec 13, 2024",
  },
  {
    reference: "PR-2024-003",
    medicine: "Ibuprofen 400mg",
    reason: "Expired on delivery",
    supplier: "HealthFirst Pharmacy",
    qty: 30,
    refund: 120,
    status: "Approved",
    date: "Dec 12, 2024",
  },
  {
    reference: "PR-2024-004",
    medicine: "Cetirizine 10mg",
    reason: "Defective units",
    supplier: "MediCare Distributors",
    qty: 10,
    refund: 45,
    status: "Rejected",
    date: "Dec 11, 2024",
  },
  {
    reference: "PR-2024-005",
    medicine: "Metformin 500mg",
    reason: "Excess quantity delivered",
    supplier: "PharmaCorp Distribution",
    qty: 25,
    refund: 250,
    status: "Completed",
    date: "Dec 10, 2024",
  },
];

const statusTones: Record<ReturnStatus, StatusTone> = {
  Approved: "info",
  Pending: "warning",
  Rejected: "negative",
  Completed: "positive",
};

const statusOptions = [
  { value: "all", label: "All Status" },
  { value: "Approved", label: "Approved" },
  { value: "Pending", label: "Pending" },
  { value: "Rejected", label: "Rejected" },
  { value: "Completed", label: "Completed" },
];

const columns: TableColumn<PurchaseReturn>[] = [
  {
    header: "Return #",
    cell: (entry) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {entry.reference}
      </span>
    ),
  },
  {
    header: "Medicine",
    cell: (entry) => (
      <div className="min-w-0">
        <p className="truncate text-[13px] font-medium whitespace-nowrap text-strong">
          {entry.medicine}
        </p>
        <p className="mt-0.5 truncate text-[11px] text-faint">{entry.reason}</p>
      </div>
    ),
  },
  {
    header: "Supplier",
    cell: (entry) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {entry.supplier}
      </span>
    ),
  },
  {
    header: "Qty",
    align: "center",
    cell: (entry) => (
      <span className="text-[13px] text-body tabular-nums">{entry.qty}</span>
    ),
  },
  {
    header: "Refund",
    align: "right",
    cell: (entry) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-positive tabular-nums">
        {formatCurrency(entry.refund)}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (entry) => (
      <StatusBadge tone={statusTones[entry.status]}>
        {entry.status}
      </StatusBadge>
    ),
  },
  {
    header: "Date",
    cell: (entry) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {entry.date}
      </span>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (entry) => <RowMenu label={entry.reference} />,
  },
];

const pageSize = 10;

export default function PurchaseReturnsPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return returns.filter((entry) => {
      const matchesQuery =
        term.length === 0 ||
        entry.reference.toLowerCase().includes(term) ||
        entry.medicine.toLowerCase().includes(term) ||
        entry.supplier.toLowerCase().includes(term);

      const matchesStatus = status === "all" || entry.status === status;

      return matchesQuery && matchesStatus;
    });
  }, [query, status]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const rows = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );
  const from = filtered.length === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const to = Math.min(currentPage * pageSize, filtered.length);

  const totalRefunds = returns.reduce((sum, item) => sum + item.refund, 0);
  const pendingCount = returns.filter(
    (item) => item.status === "Pending"
  ).length;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Purchase Returns"
        description={`Manage returned purchases and refunds (${returns.length} returns)`}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              New Return
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <SummaryCard label="Total Returns" value={returns.length} />
        <SummaryCard
          label="Total Refunds"
          value={formatCurrency(totalRefunds)}
          tone="positive"
          valueTone="positive"
        />
        <SummaryCard
          label="Pending Approval"
          value={pendingCount}
          tone="warning"
          valueTone="warning"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search returns..."
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
        />
        <Select
          ariaLabel="Filter purchase returns by status"
          options={statusOptions}
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          className="sm:w-[150px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(entry) => entry.reference}
        minWidth="min-w-[1080px]"
        emptyMessage="No purchase returns match your search."
        footer={
          <Pagination
            summary={`Showing ${from} to ${to} of ${filtered.length}`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />

      <CreateReturnModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
