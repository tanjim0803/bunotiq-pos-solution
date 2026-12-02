"use client";

import { useMemo, useState } from "react";
import { Download, Eye, Minus, Plus, type LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { SummaryCard } from "@/components/inventory/summary-card";
import { Pagination } from "@/components/inventory/pagination";
import { MethodCell } from "@/components/finance/method-cell";
import { formatCurrency, formatSignedCurrency } from "@/lib/format";
import { cn } from "@/lib/utils";

type Transaction = {
  reference: string;
  description: string;
  code: string;
  category: string;
  amount: number;
  method: string;
  date: string;
};

const transactions: Transaction[] = [
  {
    reference: "TXN-2024-001",
    description: "POS Sale - Invoice PH2401-0001",
    code: "PH2401-0001",
    category: "Sales",
    amount: 151.25,
    method: "Cash",
    date: "Dec 15, 2024",
  },
  {
    reference: "TXN-2024-002",
    description: "POS Sale - Invoice PH2401-0002",
    code: "PH2401-0002",
    category: "Sales",
    amount: 93.5,
    method: "Card",
    date: "Dec 15, 2024",
  },
  {
    reference: "TXN-2024-003",
    description: "Packaging materials purchase",
    code: "EXP-2024-005",
    category: "Supplies",
    amount: -150,
    method: "Cash",
    date: "Dec 15, 2024",
  },
  {
    reference: "TXN-2024-004",
    description: "Customer payment - John Smith",
    code: "PAY-2024-001",
    category: "Payments",
    amount: 200,
    method: "Cash",
    date: "Dec 15, 2024",
  },
  {
    reference: "TXN-2024-005",
    description: "Internet bill payment",
    code: "EXP-2024-008",
    category: "Utilities",
    amount: -120,
    method: "Online",
    date: "Dec 14, 2024",
  },
  {
    reference: "TXN-2024-006",
    description: "POS Sale - Invoice PH2401-0003",
    code: "PH2401-0003",
    category: "Sales",
    amount: 231,
    method: "Cash",
    date: "Dec 14, 2024",
  },
  {
    reference: "TXN-2024-007",
    description: "Monthly pharmacy rent",
    code: "EXP-2024-001",
    category: "Rent",
    amount: -3500,
    method: "Bank Transfer",
    date: "Dec 14, 2024",
  },
  {
    reference: "TXN-2024-008",
    description: "Health consultation fee",
    code: "SVC-1215-001",
    category: "Services",
    amount: 350,
    method: "Cash",
    date: "Dec 13, 2024",
  },
  {
    reference: "TXN-2024-009",
    description: "POS Sale - Invoice PH2401-0005",
    code: "PH2401-0005",
    category: "Sales",
    amount: 311.3,
    method: "Card",
    date: "Dec 12, 2024",
  },
  {
    reference: "TXN-2024-010",
    description: "Staff salaries - December",
    code: "EXP-2024-003",
    category: "Salaries",
    amount: -4200,
    method: "Bank Transfer",
    date: "Dec 12, 2024",
  },
];

const typeOptions = [
  { value: "all", label: "All Types" },
  { value: "income", label: "Income" },
  { value: "expense", label: "Expense" },
];

type Direction = { icon: LucideIcon; className: string };

function direction(amount: number): Direction {
  return amount >= 0
    ? { icon: Plus, className: "bg-[#ecfdf5] text-[#16a34a]" }
    : { icon: Minus, className: "bg-[#fff1f2] text-[#e11d48]" };
}

const columns: TableColumn<Transaction>[] = [
  {
    header: "TXN #",
    cell: (transaction) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {transaction.reference}
      </span>
    ),
  },
  {
    header: "Description",
    cell: (transaction) => {
      const { icon: Icon, className } = direction(transaction.amount);

      return (
        <div className="flex items-center gap-3">
          <span
            className={cn(
              "grid size-5 shrink-0 place-items-center rounded-full ring-1 ring-black/[0.04] ring-inset",
              className
            )}
          >
            <Icon className="size-3" strokeWidth={2.4} />
          </span>
          <span className="min-w-0">
            <span className="block text-[13px] font-medium whitespace-nowrap text-strong">
              {transaction.description}
            </span>
            <span className="mt-0.5 block text-[11.5px] whitespace-nowrap text-faint">
              {transaction.code}
            </span>
          </span>
        </div>
      );
    },
  },
  {
    header: "Category",
    cell: (transaction) => (
      <span className="text-[12.5px] whitespace-nowrap text-body">
        {transaction.category}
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
          transaction.amount >= 0 ? "text-positive" : "text-negative"
        )}
      >
        {formatSignedCurrency(transaction.amount)}
      </span>
    ),
  },
  {
    header: "Method",
    cell: (transaction) => <MethodCell method={transaction.method} />,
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
    header: "Action",
    align: "right",
    cell: (transaction) => (
      <button
        type="button"
        aria-label={`View ${transaction.reference}`}
        className="inline-grid size-7 place-items-center rounded-md text-faint transition-colors hover:bg-surface-hover hover:text-foreground"
      >
        <Eye className="size-4" strokeWidth={1.9} />
      </button>
    ),
  },
];

const pageSize = 8;

export default function TransactionsPage() {
  const [query, setQuery] = useState("");
  const [type, setType] = useState("all");
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return transactions.filter((transaction) => {
      const matchesQuery =
        term.length === 0 ||
        transaction.reference.toLowerCase().includes(term) ||
        transaction.description.toLowerCase().includes(term) ||
        transaction.code.toLowerCase().includes(term) ||
        transaction.category.toLowerCase().includes(term);

      const matchesType =
        type === "all" ||
        (type === "income" && transaction.amount >= 0) ||
        (type === "expense" && transaction.amount < 0);

      return matchesQuery && matchesType;
    });
  }, [query, type]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const rows = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );
  const from = filtered.length === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const to = Math.min(currentPage * pageSize, filtered.length);

  const totalIncome = transactions
    .filter((item) => item.amount >= 0)
    .reduce((sum, item) => sum + item.amount, 0);
  const totalExpenses = transactions
    .filter((item) => item.amount < 0)
    .reduce((sum, item) => sum + Math.abs(item.amount), 0);
  const netBalance = totalIncome - totalExpenses;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Financial Transactions"
        description={`Complete view of all financial transactions (${transactions.length} transactions)`}
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            Export
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <SummaryCard
          label="Total Income"
          value={formatCurrency(totalIncome)}
          valueTone="positive"
        />
        <SummaryCard
          label="Total Expenses"
          value={formatCurrency(totalExpenses)}
          valueTone="negative"
        />
        <SummaryCard
          label="Net Balance"
          value={formatSignedCurrency(netBalance)}
          valueTone="negative"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search transactions..."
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
          className="sm:w-[150px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(transaction) => transaction.reference}
        minWidth="min-w-[1080px]"
        emptyMessage="No transactions match your search."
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
