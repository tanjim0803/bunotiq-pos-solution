"use client";

import { useMemo, useState } from "react";
import { Boxes, Check, Clock, Download, Plus } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { Pagination } from "@/components/inventory/pagination";
import { ViewButton } from "@/components/sales/view-button";
import { IconStatCard } from "@/components/purchases/icon-stat-card";
import { CreateGrnModal } from "@/components/purchases/create-grn-modal";
import { formatCurrency } from "@/lib/format";

type ReceiptStatus = "Complete" | "Partial" | "Pending";

type GoodsReceipt = {
  reference: string;
  order: string;
  supplier: string;
  receivedItems: number;
  totalItems: number;
  amount: number;
  status: ReceiptStatus;
  receivedDate: string | null;
};

const receipts: GoodsReceipt[] = [
  {
    reference: "GRN-2024-001",
    order: "PUR-2024-001",
    supplier: "PharmaCorp Distribution",
    receivedItems: 12,
    totalItems: 12,
    amount: 8500,
    status: "Complete",
    receivedDate: "Dec 15, 2024",
  },
  {
    reference: "GRN-2024-002",
    order: "PUR-2024-002",
    supplier: "GlobalMed Supply",
    receivedItems: 5,
    totalItems: 8,
    amount: 5200.5,
    status: "Partial",
    receivedDate: "Dec 14, 2024",
  },
  {
    reference: "GRN-2024-003",
    order: "PUR-2024-005",
    supplier: "PharmaCorp Distribution",
    receivedItems: 10,
    totalItems: 10,
    amount: 7800,
    status: "Complete",
    receivedDate: "Dec 11, 2024",
  },
  {
    reference: "GRN-2024-004",
    order: "PUR-2024-006",
    supplier: "GlobalMed Supply",
    receivedItems: 5,
    totalItems: 5,
    amount: 2500,
    status: "Complete",
    receivedDate: "Dec 10, 2024",
  },
  {
    reference: "GRN-2024-005",
    order: "PUR-2024-007",
    supplier: "NutriPharm Supplies",
    receivedItems: 8,
    totalItems: 8,
    amount: 4500,
    status: "Complete",
    receivedDate: "Dec 9, 2024",
  },
  {
    reference: "GRN-2024-006",
    order: "PUR-2024-003",
    supplier: "HealthFirst Pharmacy",
    receivedItems: 0,
    totalItems: 15,
    amount: 12300,
    status: "Pending",
    receivedDate: null,
  },
];

const statusTones: Record<ReceiptStatus, StatusTone> = {
  Complete: "positive",
  Partial: "warning",
  Pending: "info",
};

const statusIcons = {
  Complete: Check,
  Partial: Boxes,
  Pending: Clock,
} as const;

const statusOptions = [
  { value: "all", label: "All Status" },
  { value: "Complete", label: "Complete" },
  { value: "Partial", label: "Partial" },
  { value: "Pending", label: "Pending" },
];

const columns: TableColumn<GoodsReceipt>[] = [
  {
    header: "GRN #",
    cell: (receipt) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {receipt.reference}
      </span>
    ),
  },
  {
    header: "PO #",
    cell: (receipt) => (
      <span className="text-[12.5px] whitespace-nowrap text-body">
        {receipt.order}
      </span>
    ),
  },
  {
    header: "Supplier",
    cell: (receipt) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {receipt.supplier}
      </span>
    ),
  },
  {
    header: "Items",
    align: "center",
    cell: (receipt) => (
      <span className="text-[13px] whitespace-nowrap tabular-nums">
        <span className="font-semibold text-strong">
          {receipt.receivedItems}
        </span>
        <span className="text-subtle"> / {receipt.totalItems}</span>
      </span>
    ),
  },
  {
    header: "Amount",
    align: "right",
    cell: (receipt) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(receipt.amount)}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (receipt) => {
      const Icon = statusIcons[receipt.status];

      return (
        <StatusBadge tone={statusTones[receipt.status]}>
          <Icon className="size-3" strokeWidth={2.2} />
          {receipt.status}
        </StatusBadge>
      );
    },
  },
  {
    header: "Received Date",
    cell: (receipt) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {receipt.receivedDate ?? "—"}
      </span>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (receipt) => <ViewButton label={receipt.reference} />,
  },
];

const pageSize = 10;

export default function GoodsReceivedPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return receipts.filter((receipt) => {
      const matchesQuery =
        term.length === 0 ||
        receipt.reference.toLowerCase().includes(term) ||
        receipt.order.toLowerCase().includes(term) ||
        receipt.supplier.toLowerCase().includes(term);

      const matchesStatus = status === "all" || receipt.status === status;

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

  const summary = [
    {
      key: "Complete",
      label: "Completed",
      icon: Check,
      tone: "positive" as const,
    },
    {
      key: "Partial",
      label: "Partial",
      icon: Boxes,
      tone: "warning" as const,
    },
    {
      key: "Pending",
      label: "Pending",
      icon: Clock,
      tone: "info" as const,
    },
  ];

  function countByStatus(value: string) {
    return receipts.filter((receipt) => receipt.status === value).length;
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Goods Received"
        description={`Track incoming deliveries and verify received items (${receipts.length} GRNs)`}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              New GRN
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {summary.map((item) => (
          <IconStatCard
            key={item.key}
            label={item.label}
            value={countByStatus(item.key)}
            icon={item.icon}
            tone={item.tone}
            active={status === item.key}
            onClick={() => {
              setStatus(status === item.key ? "all" : item.key);
              setPage(1);
            }}
          />
        ))}
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search GRN, PO, or supplier..."
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
        />
        <Select
          ariaLabel="Filter goods received by status"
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
        getRowKey={(receipt) => receipt.reference}
        minWidth="min-w-[1080px]"
        emptyMessage="No goods receipts match your search."
        footer={
          <Pagination
            summary={`Showing ${from} to ${to} of ${filtered.length}`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />

      <CreateGrnModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
