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
import { Pagination } from "@/components/inventory/pagination";
import { ViewButton } from "@/components/sales/view-button";
import { CustomerStat } from "@/components/customers/customer-stat";
import { formatCurrency, formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

type TransactionType = "Purchase" | "Payment" | "Refund" | "Credit";

type Transaction = {
  number: string;
  customer: string;
  type: TransactionType;
  reference: string;
  amount: number;
  payment: string;
  date: string;
};

const transactions: Transaction[] = [
  {
    number: "TXN-2024-001",
    customer: "John Smith",
    type: "Purchase",
    reference: "PH2401-0001",
    amount: 151.25,
    payment: "Cash",
    date: "Dec 15, 2024",
  },
  {
    number: "TXN-2024-002",
    customer: "Emily Davis",
    type: "Payment",
    reference: "PAY-2024-001",
    amount: 120,
    payment: "Card",
    date: "Dec 15, 2024",
  },
  {
    number: "TXN-2024-003",
    customer: "Robert Wilson",
    type: "Purchase",
    reference: "PH2401-0003",
    amount: 231,
    payment: "Cash",
    date: "Dec 14, 2024",
  },
  {
    number: "TXN-2024-004",
    customer: "Maria Garcia",
    type: "Refund",
    reference: "REF-2024-001",
    amount: -70.4,
    payment: "Cash",
    date: "Dec 14, 2024",
  },
  {
    number: "TXN-2024-005",
    customer: "David Brown",
    type: "Purchase",
    reference: "PH2401-0005",
    amount: 311.3,
    payment: "Bank Transfer",
    date: "Dec 13, 2024",
  },
  {
    number: "TXN-2024-006",
    customer: "Sarah Johnson",
    type: "Payment",
    reference: "PAY-2024-002",
    amount: 250,
    payment: "Mobile",
    date: "Dec 13, 2024",
  },
  {
    number: "TXN-2024-007",
    customer: "Michael Lee",
    type: "Purchase",
    reference: "PH2401-0007",
    amount: 176,
    payment: "Card",
    date: "Dec 12, 2024",
  },
  {
    number: "TXN-2024-008",
    customer: "Jennifer White",
    type: "Credit",
    reference: "CRD-2024-001",
    amount: 96.8,
    payment: "Credit",
    date: "Dec 12, 2024",
  },
  {
    number: "TXN-2024-009",
    customer: "Maria Garcia",
    type: "Purchase",
    reference: "PH2401-0009",
    amount: 82.39,
    payment: "Cash",
    date: "Dec 11, 2024",
  },
  {
    number: "TXN-2024-010",
    customer: "David Brown",
    type: "Purchase",
    reference: "PH2401-0010",
    amount: 50,
    payment: "Card",
    date: "Dec 11, 2024",
  },
];

const typeTones: Record<TransactionType, StatusTone> = {
  Purchase: "info",
  Payment: "positive",
  Refund: "warning",
  Credit: "warning",
};

const typeOptions = [
  { value: "all", label: "All Types" },
  { value: "Purchase", label: "Purchase" },
  { value: "Payment", label: "Payment" },
  { value: "Refund", label: "Refund" },
  { value: "Credit", label: "Credit" },
];

const columns: TableColumn<Transaction>[] = [
  {
    header: "Transaction #",
    cell: (transaction) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {transaction.number}
      </span>
    ),
  },
  {
    header: "Customer",
    cell: (transaction) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {transaction.customer}
      </span>
    ),
  },
  {
    header: "Type",
    align: "center",
    cell: (transaction) => (
      <StatusBadge tone={typeTones[transaction.type]}>
        {transaction.type}
      </StatusBadge>
    ),
  },
  {
    header: "Reference",
    cell: (transaction) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {transaction.reference}
      </span>
    ),
  },
  {
    header: "Amount",
    align: "right",
    cell: (transaction) => (
      <span
        className={cn(
          "text-[13px] font-semibold whitespace-nowrap tabular-nums",
          transaction.amount < 0 ? "text-negative" : "text-strong"
        )}
      >
        {formatCurrency(transaction.amount)}
      </span>
    ),
  },
  {
    header: "Payment",
    cell: (transaction) => (
      <span className="text-[12.5px] whitespace-nowrap text-body">
        {transaction.payment}
      </span>
    ),
  },
  {
    header: "Date",
    cell: (transaction) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {transaction.date}
      </span>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (transaction) => <ViewButton label={transaction.number} />,
  },
];

const pageSize = 8;

const totalAmount = transactions.reduce(
  (sum, transaction) => sum + transaction.amount,
  0
);
const purchaseCount = transactions.filter(
  (transaction) => transaction.type === "Purchase"
).length;
const paymentCount = transactions.filter(
  (transaction) => transaction.type === "Payment"
).length;

export default function CustomerTransactionsPage() {
  const [query, setQuery] = useState("");
  const [type, setType] = useState("all");
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return transactions.filter((transaction) => {
      const matchesQuery =
        term.length === 0 ||
        transaction.number.toLowerCase().includes(term) ||
        transaction.customer.toLowerCase().includes(term) ||
        transaction.reference.toLowerCase().includes(term);

      const matchesType = type === "all" || transaction.type === type;

      return matchesQuery && matchesType;
    });
  }, [query, type]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const rows = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );

  const start = filtered.length === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const end = Math.min(currentPage * pageSize, filtered.length);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Customer Transactions"
        description={`View all customer financial transactions (${transactions.length} transactions)`}
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            Export
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <CustomerStat
          label="Total Transactions"
          value={formatNumber(transactions.length)}
        />
        <CustomerStat
          label="Total Amount"
          value={formatCurrency(totalAmount)}
          tone="positive"
        />
        <CustomerStat
          label="Purchases"
          value={formatNumber(purchaseCount)}
          tone="info"
        />
        <CustomerStat
          label="Payments"
          value={formatNumber(paymentCount)}
          tone="positive"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search by customer, transaction #, or reference..."
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
        />
        <Select
          ariaLabel="Filter transactions by type"
          options={typeOptions}
          value={type}
          onChange={(value) => {
            setType(value);
            setPage(1);
          }}
          className="sm:w-[130px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(transaction) => transaction.number}
        minWidth="min-w-[1040px]"
        emptyMessage="No transactions match your search."
        footer={
          <Pagination
            summary={`Showing ${start} to ${end} of ${filtered.length}`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />
    </div>
  );
}
