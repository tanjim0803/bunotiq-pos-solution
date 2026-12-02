"use client";

import { useMemo, useState } from "react";
import { ArrowRight, Download, Plus } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import {
  StatusBadge,
  type StatusTone,
} from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { Pagination } from "@/components/inventory/pagination";
import { NewTransferModal } from "@/components/inventory/new-transfer-modal";

type TransferStatus = "Completed" | "In Transit" | "Pending" | "Cancelled";

type Transfer = {
  id: string;
  medicine: string;
  by: string;
  batch: string;
  from: string;
  to: string;
  quantity: number;
  status: TransferStatus;
  date: string;
};

const transfers: Transfer[] = [
  {
    id: "TRF-2024-001",
    medicine: "Amoxicillin 500mg",
    by: "Sarah Wilson",
    batch: "BAT-2024-001",
    from: "Main Pharmacy",
    to: "Downtown Branch",
    quantity: 50,
    status: "Completed",
    date: "Dec 15, 2024",
  },
  {
    id: "TRF-2024-002",
    medicine: "Paracetamol 500mg",
    by: "Mike Johnson",
    batch: "BAT-2024-002",
    from: "Downtown Branch",
    to: "Main Pharmacy",
    quantity: 30,
    status: "In Transit",
    date: "Dec 14, 2024",
  },
  {
    id: "TRF-2024-003",
    medicine: "Metformin 500mg",
    by: "Sarah Wilson",
    batch: "BAT-2024-004",
    from: "Main Pharmacy",
    to: "Airport Branch",
    quantity: 25,
    status: "Pending",
    date: "Dec 13, 2024",
  },
  {
    id: "TRF-2024-004",
    medicine: "Cetirizine 10mg",
    by: "Admin",
    batch: "BAT-2024-006",
    from: "Airport Branch",
    to: "Main Pharmacy",
    quantity: 40,
    status: "Completed",
    date: "Dec 12, 2024",
  },
  {
    id: "TRF-2024-005",
    medicine: "Omeprazole 20mg",
    by: "Mike Johnson",
    batch: "BAT-2024-003",
    from: "Main Pharmacy",
    to: "Downtown Branch",
    quantity: 15,
    status: "Cancelled",
    date: "Dec 11, 2024",
  },
];

const statusTone: Record<TransferStatus, StatusTone> = {
  Completed: "positive",
  "In Transit": "info",
  Pending: "warning",
  Cancelled: "neutral",
};

const statusOptions = [
  { value: "all", label: "All Status" },
  { value: "Completed", label: "Completed" },
  { value: "In Transit", label: "In Transit" },
  { value: "Pending", label: "Pending" },
  { value: "Cancelled", label: "Cancelled" },
];

const PAGE_SIZE = 10;

const columns: TableColumn<Transfer>[] = [
  {
    header: "Transfer #",
    cell: (transfer) => (
      <span className="text-[12.5px] font-medium whitespace-nowrap text-strong">
        {transfer.id}
      </span>
    ),
  },
  {
    header: "Medicine",
    cell: (transfer) => (
      <div className="min-w-0">
        <p className="truncate text-[13px] font-medium whitespace-nowrap text-strong">
          {transfer.medicine}
        </p>
        <p className="mt-0.5 truncate text-[11px] text-faint">
          By {transfer.by}
        </p>
      </div>
    ),
  },
  {
    header: "Batch",
    cell: (transfer) => (
      <span className="font-mono text-[11.5px] whitespace-nowrap text-body">
        {transfer.batch}
      </span>
    ),
  },
  {
    header: "Route",
    cell: (transfer) => (
      <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
        <span className="text-[12.5px] text-body">{transfer.from}</span>
        <ArrowRight className="size-3 shrink-0 text-faint" strokeWidth={2} />
        <span className="text-[12.5px] text-body">{transfer.to}</span>
      </span>
    ),
  },
  {
    header: "Qty",
    cell: (transfer) => (
      <span className="text-[13px] font-semibold text-strong tabular-nums">
        {transfer.quantity}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (transfer) => (
      <StatusBadge tone={statusTone[transfer.status]}>
        {transfer.status}
      </StatusBadge>
    ),
  },
  {
    header: "Date",
    cell: (transfer) => (
      <span className="text-[12px] whitespace-nowrap text-faint">
        {transfer.date}
      </span>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (transfer) => <RowMenu label={transfer.id} />,
  },
];

export default function StockTransfersPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [addOpen, setAddOpen] = useState(false);
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return transfers.filter((transfer) => {
      const matchesQuery =
        term.length === 0 ||
        transfer.medicine.toLowerCase().includes(term) ||
        transfer.id.toLowerCase().includes(term) ||
        transfer.from.toLowerCase().includes(term) ||
        transfer.to.toLowerCase().includes(term);

      const matchesStatus =
        status === "all" || transfer.status === status;

      return matchesQuery && matchesStatus;
    });
  }, [query, status]);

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
        title="Stock Transfers"
        description={`Manage inter-branch medicine transfers (${transfers.length} transfers)`}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              New Transfer
            </ActionButton>
          </>
        }
      />

      <Toolbar className="flex flex-col gap-3 md:flex-row md:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search transfers..."
          value={query}
          onChange={setQuery}
        />
        <Select
          ariaLabel="Filter transfers by status"
          options={statusOptions}
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          className="md:w-[150px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(transfer) => transfer.id}
        minWidth="min-w-[1120px]"
        emptyMessage="No transfers match your search."
        footer={
          <Pagination
            summary={`Showing ${from} to ${to} of ${filtered.length} transfers`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />

      <NewTransferModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
