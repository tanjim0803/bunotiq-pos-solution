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
import { AddExpenseModal } from "@/components/finance/add-expense-modal";
import { formatCurrency } from "@/lib/format";

type Expense = {
  reference: string;
  description: string;
  by: string;
  category: string;
  amount: number;
  method: string;
  date: string;
};

const expenses: Expense[] = [
  {
    reference: "EXP-2024-001",
    description: "Monthly pharmacy rent - December",
    by: "Admin",
    category: "Rent",
    amount: 3500,
    method: "Bank Transfer",
    date: "Dec 1, 2024",
  },
  {
    reference: "EXP-2024-002",
    description: "Electricity bill - December",
    by: "Sarah Wilson",
    category: "Utilities",
    amount: 450,
    method: "Online",
    date: "Dec 5, 2024",
  },
  {
    reference: "EXP-2024-003",
    description: "Staff salaries - December (half month)",
    by: "Admin",
    category: "Salaries",
    amount: 4200,
    method: "Bank Transfer",
    date: "Dec 15, 2024",
  },
  {
    reference: "EXP-2024-004",
    description: "AC repair and maintenance",
    by: "Mike Johnson",
    category: "Maintenance",
    amount: 280,
    method: "Cash",
    date: "Dec 10, 2024",
  },
  {
    reference: "EXP-2024-005",
    description: "Packaging materials and labels",
    by: "Sarah Wilson",
    category: "Supplies",
    amount: 150,
    method: "Cash",
    date: "Dec 8, 2024",
  },
  {
    reference: "EXP-2024-006",
    description: "Pharmacy insurance premium - Q4",
    by: "Admin",
    category: "Insurance",
    amount: 1200,
    method: "Bank Transfer",
    date: "Dec 3, 2024",
  },
  {
    reference: "EXP-2024-007",
    description: "Local newspaper advertisement",
    by: "Admin",
    category: "Marketing",
    amount: 350,
    method: "Online",
    date: "Dec 7, 2024",
  },
  {
    reference: "EXP-2024-008",
    description: "Internet and phone bill - December",
    by: "Sarah Wilson",
    category: "Utilities",
    amount: 120,
    method: "Online",
    date: "Dec 6, 2024",
  },
];

const categoryTones: Record<string, StatusTone> = {
  Rent: "positive",
  Utilities: "info",
  Salaries: "positive",
  Maintenance: "warning",
  Supplies: "brand",
  Insurance: "negative",
  Marketing: "warning",
};

const categoryOptions = [
  { value: "all", label: "All" },
  ...Array.from(new Set(expenses.map((item) => item.category)))
    .sort()
    .map((category) => ({ value: category, label: category })),
];

const columns: TableColumn<Expense>[] = [
  {
    header: "Expense #",
    cell: (expense) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {expense.reference}
      </span>
    ),
  },
  {
    header: "Description",
    cell: (expense) => (
      <div className="min-w-0">
        <p className="text-[13px] font-medium whitespace-nowrap text-strong">
          {expense.description}
        </p>
        <p className="mt-0.5 text-[11.5px] whitespace-nowrap text-faint">
          By {expense.by}
        </p>
      </div>
    ),
  },
  {
    header: "Category",
    cell: (expense) => (
      <StatusBadge tone={categoryTones[expense.category] ?? "neutral"}>
        {expense.category}
      </StatusBadge>
    ),
  },
  {
    header: "Amount",
    align: "right",
    cell: (expense) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-negative tabular-nums">
        {formatCurrency(expense.amount)}
      </span>
    ),
  },
  {
    header: "Method",
    cell: (expense) => <MethodCell method={expense.method} />,
  },
  {
    header: "Date",
    cell: (expense) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {expense.date}
      </span>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (expense) => <RowMenu label={expense.reference} />,
  },
];

const pageSize = 10;

export default function ExpensesPage() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [page, setPage] = useState(1);
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return expenses.filter((expense) => {
      const matchesQuery =
        term.length === 0 ||
        expense.reference.toLowerCase().includes(term) ||
        expense.description.toLowerCase().includes(term) ||
        expense.by.toLowerCase().includes(term);

      const matchesCategory =
        category === "all" || expense.category === category;

      return matchesQuery && matchesCategory;
    });
  }, [query, category]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const rows = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );
  const from = filtered.length === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const to = Math.min(currentPage * pageSize, filtered.length);

  const totalExpenses = expenses.reduce((sum, item) => sum + item.amount, 0);
  const categoryCount = new Set(expenses.map((item) => item.category)).size;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Expenses"
        description={`Track and manage business expenses (${expenses.length} expenses)`}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              Add Expense
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <SummaryCard
          label="Total Expenses"
          value={formatCurrency(totalExpenses)}
          valueTone="negative"
        />
        <SummaryCard label="This Month" value={expenses.length} />
        <SummaryCard label="Categories" value={categoryCount} />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search expenses..."
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
        />
        <Select
          ariaLabel="Filter expenses by category"
          options={categoryOptions}
          value={category}
          onChange={(value) => {
            setCategory(value);
            setPage(1);
          }}
          className="sm:w-[170px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(expense) => expense.reference}
        minWidth="min-w-[1080px]"
        emptyMessage="No expenses match your search."
        footer={
          <Pagination
            summary={`Showing ${from} to ${to} of ${filtered.length}`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />

      <AddExpenseModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
