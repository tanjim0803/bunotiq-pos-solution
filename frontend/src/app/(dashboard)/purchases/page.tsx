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
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { SummaryCard } from "@/components/inventory/summary-card";
import { Pagination } from "@/components/inventory/pagination";
import { formatCurrency } from "@/lib/format";

type PaymentStatus = "Paid" | "Partial" | "Unpaid";
type ReceiveStatus = "Received" | "Partial" | "Pending";

type Purchase = {
  reference: string;
  supplier: string;
  invoice: string;
  date: string;
  items: number;
  total: number;
  payment: PaymentStatus;
  receive: ReceiveStatus;
};

const purchases: Purchase[] = [
  {
    reference: "PUR-2024-001",
    supplier: "PharmaCorp Distribution",
    invoice: "INV-PC-2024-001",
    date: "Dec 15, 2024",
    items: 12,
    total: 8500,
    payment: "Paid",
    receive: "Received",
  },
  {
    reference: "PUR-2024-002",
    supplier: "GlobalMed Supply",
    invoice: "INV-GM-2024-002",
    date: "Dec 14, 2024",
    items: 8,
    total: 5200.5,
    payment: "Partial",
    receive: "Partial",
  },
  {
    reference: "PUR-2024-003",
    supplier: "HealthFirst Pharmacy",
    invoice: "INV-HF-2024-003",
    date: "Dec 13, 2024",
    items: 15,
    total: 12300,
    payment: "Unpaid",
    receive: "Pending",
  },
  {
    reference: "PUR-2024-004",
    supplier: "MediCare Distributors",
    invoice: "INV-MC-2024-004",
    date: "Dec 12, 2024",
    items: 6,
    total: 3400,
    payment: "Unpaid",
    receive: "Pending",
  },
  {
    reference: "PUR-2024-005",
    supplier: "PharmaCorp Distribution",
    invoice: "INV-PC-2024-005",
    date: "Dec 11, 2024",
    items: 10,
    total: 7800,
    payment: "Paid",
    receive: "Received",
  },
  {
    reference: "PUR-2024-006",
    supplier: "GlobalMed Supply",
    invoice: "INV-GM-2024-006",
    date: "Dec 10, 2024",
    items: 5,
    total: 2500,
    payment: "Paid",
    receive: "Received",
  },
  {
    reference: "PUR-2024-007",
    supplier: "NutriPharm Supplies",
    invoice: "INV-NP-2024-007",
    date: "Dec 9, 2024",
    items: 8,
    total: 4500,
    payment: "Partial",
    receive: "Received",
  },
];

const paymentTones: Record<PaymentStatus, StatusTone> = {
  Paid: "positive",
  Partial: "warning",
  Unpaid: "negative",
};

const receiveTones: Record<ReceiveStatus, StatusTone> = {
  Received: "positive",
  Partial: "warning",
  Pending: "info",
};

const statusOptions = [
  { value: "all", label: "All Status" },
  { value: "Paid", label: "Paid" },
  { value: "Partial", label: "Partial" },
  { value: "Unpaid", label: "Unpaid" },
];

const columns: TableColumn<Purchase>[] = [
  {
    header: "Purchase #",
    cell: (purchase) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {purchase.reference}
      </span>
    ),
  },
  {
    header: "Supplier",
    cell: (purchase) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {purchase.supplier}
      </span>
    ),
  },
  {
    header: "Invoice",
    cell: (purchase) => (
      <span className="text-[12.5px] whitespace-nowrap text-subtle">
        {purchase.invoice}
      </span>
    ),
  },
  {
    header: "Date",
    cell: (purchase) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {purchase.date}
      </span>
    ),
  },
  {
    header: "Items",
    align: "center",
    cell: (purchase) => (
      <span className="text-[13px] text-body tabular-nums">
        {purchase.items}
      </span>
    ),
  },
  {
    header: "Total",
    align: "right",
    cell: (purchase) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(purchase.total)}
      </span>
    ),
  },
  {
    header: "Payment",
    align: "center",
    cell: (purchase) => (
      <StatusBadge tone={paymentTones[purchase.payment]}>
        {purchase.payment}
      </StatusBadge>
    ),
  },
  {
    header: "Receive",
    align: "center",
    cell: (purchase) => (
      <StatusBadge tone={receiveTones[purchase.receive]}>
        {purchase.receive}
      </StatusBadge>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (purchase) => <RowMenu label={purchase.reference} />,
  },
];

const pageSize = 10;

export default function AllPurchasesPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return purchases.filter((purchase) => {
      const matchesQuery =
        term.length === 0 ||
        purchase.reference.toLowerCase().includes(term) ||
        purchase.supplier.toLowerCase().includes(term) ||
        purchase.invoice.toLowerCase().includes(term);

      const matchesStatus = status === "all" || purchase.payment === status;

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

  const totalValue = purchases.reduce((sum, item) => sum + item.total, 0);
  const paidCount = purchases.filter((item) => item.payment === "Paid").length;
  const unpaidCount = purchases.filter(
    (item) => item.payment === "Unpaid"
  ).length;

  return (
    <div className="space-y-5">
      <PageHeader
        title="All Purchases"
        description={`View and manage all purchase records (${purchases.length} purchases)`}
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            Export
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <SummaryCard label="Total Purchases" value={formatCurrency(totalValue)} />
        <SummaryCard
          label="Paid"
          value={paidCount}
          tone="positive"
          valueTone="positive"
        />
        <SummaryCard
          label="Unpaid"
          value={unpaidCount}
          tone="negative"
          valueTone="negative"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search by purchase #, supplier, or invoice..."
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
        />
        <Select
          ariaLabel="Filter purchases by payment status"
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
        getRowKey={(purchase) => purchase.reference}
        minWidth="min-w-[1080px]"
        emptyMessage="No purchases match your search."
        footer={
          <Pagination
            summary={`Showing ${from} to ${to} of ${filtered.length}`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />
    </div>
  );
}
