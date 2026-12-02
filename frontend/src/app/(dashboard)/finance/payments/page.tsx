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
import { MethodCell } from "@/components/finance/method-cell";
import { RecordPaymentModal } from "@/components/finance/record-payment-modal";
import { formatCurrency } from "@/lib/format";

type PaymentStatus = "Completed" | "Pending" | "Partial";

type Payment = {
  reference: string;
  customer: string;
  invoice: string;
  method: string;
  amount: number;
  status: PaymentStatus;
  date: string;
};

const payments: Payment[] = [
  {
    reference: "PAY-2024-001",
    customer: "John Smith",
    invoice: "PH2401-0001",
    method: "Cash",
    amount: 151.25,
    status: "Completed",
    date: "Dec 15, 2024",
  },
  {
    reference: "PAY-2024-002",
    customer: "Emily Davis",
    invoice: "PH2401-0002",
    method: "Card",
    amount: 93.5,
    status: "Completed",
    date: "Dec 15, 2024",
  },
  {
    reference: "PAY-2024-003",
    customer: "Robert Wilson",
    invoice: "PH2401-0003",
    method: "Cash",
    amount: 100,
    status: "Partial",
    date: "Dec 14, 2024",
  },
  {
    reference: "PAY-2024-004",
    customer: "David Brown",
    invoice: "PH2401-0005",
    method: "Bank Transfer",
    amount: 311.3,
    status: "Pending",
    date: "Dec 13, 2024",
  },
  {
    reference: "PAY-2024-005",
    customer: "Sarah Johnson",
    invoice: "PH2401-0006",
    method: "Mobile",
    amount: 46.75,
    status: "Completed",
    date: "Dec 13, 2024",
  },
  {
    reference: "PAY-2024-006",
    customer: "Michael Lee",
    invoice: "PH2401-0007",
    method: "Card",
    amount: 176,
    status: "Completed",
    date: "Dec 12, 2024",
  },
  {
    reference: "PAY-2024-007",
    customer: "Jennifer White",
    invoice: "PH2401-0008",
    method: "Cash",
    amount: 50,
    status: "Partial",
    date: "Dec 12, 2024",
  },
];

const statusTones: Record<PaymentStatus, StatusTone> = {
  Completed: "positive",
  Pending: "info",
  Partial: "warning",
};

const statusOptions = [
  { value: "all", label: "All Status" },
  { value: "Completed", label: "Completed" },
  { value: "Pending", label: "Pending" },
  { value: "Partial", label: "Partial" },
];

const columns: TableColumn<Payment>[] = [
  {
    header: "Payment #",
    cell: (payment) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {payment.reference}
      </span>
    ),
  },
  {
    header: "Customer",
    cell: (payment) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {payment.customer}
      </span>
    ),
  },
  {
    header: "Invoice",
    cell: (payment) => (
      <span className="text-[12.5px] whitespace-nowrap text-subtle">
        {payment.invoice}
      </span>
    ),
  },
  {
    header: "Method",
    cell: (payment) => <MethodCell method={payment.method} />,
  },
  {
    header: "Amount",
    align: "right",
    cell: (payment) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(payment.amount)}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (payment) => (
      <StatusBadge tone={statusTones[payment.status]}>
        {payment.status}
      </StatusBadge>
    ),
  },
  {
    header: "Date",
    cell: (payment) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {payment.date}
      </span>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (payment) => <RowMenu label={payment.reference} />,
  },
];

const pageSize = 10;

export default function PaymentsPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return payments.filter((payment) => {
      const matchesQuery =
        term.length === 0 ||
        payment.reference.toLowerCase().includes(term) ||
        payment.customer.toLowerCase().includes(term) ||
        payment.invoice.toLowerCase().includes(term);

      const matchesStatus = status === "all" || payment.status === status;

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

  const totalAmount = payments.reduce((sum, item) => sum + item.amount, 0);
  const completedCount = payments.filter(
    (item) => item.status === "Completed"
  ).length;
  const pendingCount = payments.filter(
    (item) => item.status === "Pending"
  ).length;
  const partialCount = payments.filter(
    (item) => item.status === "Partial"
  ).length;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Payments"
        description={`Manage customer payments and receipts (${payments.length} payments)`}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              Record Payment
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <SummaryCard label="Total Payments" value={formatCurrency(totalAmount)} />
        <SummaryCard
          label="Completed"
          value={completedCount}
          tone="positive"
          valueTone="positive"
        />
        <SummaryCard
          label="Pending"
          value={pendingCount}
          tone="info"
          valueTone="info"
        />
        <SummaryCard
          label="Partial"
          value={partialCount}
          tone="warning"
          valueTone="warning"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search payments..."
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
        />
        <Select
          ariaLabel="Filter payments by status"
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
        getRowKey={(payment) => payment.reference}
        minWidth="min-w-[1040px]"
        emptyMessage="No payments match your search."
        footer={
          <Pagination
            summary={`Showing ${from} to ${to} of ${filtered.length}`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />

      <RecordPaymentModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
