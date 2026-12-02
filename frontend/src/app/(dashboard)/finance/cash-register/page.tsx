"use client";

import { useMemo, useState } from "react";
import {
  ArrowDownRight,
  Banknote,
  Clock,
  DollarSign,
  Download,
  Lock,
  ShoppingCart,
  TrendingDown,
  type LucideIcon,
} from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { Pagination } from "@/components/inventory/pagination";
import { formatCurrency, formatSignedCurrency } from "@/lib/format";
import { cn } from "@/lib/utils";

type EntryType = "Opening" | "Sale" | "Payment" | "Expense" | "Withdrawal";

type Entry = {
  type: EntryType;
  description: string;
  by: string;
  amount: number;
  balance: number;
  date: string;
};

const entries: Entry[] = [
  {
    type: "Opening",
    description: "Opening balance",
    by: "Sarah Wilson",
    amount: 500,
    balance: 500,
    date: "2024-12-15 08:00 AM",
  },
  {
    type: "Sale",
    description: "Sale - PH2401-0001",
    by: "Sarah Wilson",
    amount: 151.25,
    balance: 651.25,
    date: "2024-12-15 08:45 AM",
  },
  {
    type: "Sale",
    description: "Sale - PH2401-0002",
    by: "Sarah Wilson",
    amount: 93.5,
    balance: 744.75,
    date: "2024-12-15 09:30 AM",
  },
  {
    type: "Payment",
    description: "Customer payment - John Smith",
    by: "Sarah Wilson",
    amount: 200,
    balance: 944.75,
    date: "2024-12-15 10:15 AM",
  },
  {
    type: "Sale",
    description: "Sale - PH2401-0003",
    by: "Mike Johnson",
    amount: 231,
    balance: 1175.75,
    date: "2024-12-15 11:00 AM",
  },
  {
    type: "Expense",
    description: "Office supplies",
    by: "Sarah Wilson",
    amount: -45,
    balance: 1130.75,
    date: "2024-12-15 11:30 AM",
  },
  {
    type: "Sale",
    description: "Sale - PH2401-0004",
    by: "Mike Johnson",
    amount: 70.4,
    balance: 1201.15,
    date: "2024-12-15 12:15 PM",
  },
  {
    type: "Withdrawal",
    description: "Cash withdrawal for petty cash",
    by: "Admin",
    amount: -100,
    balance: 1101.15,
    date: "2024-12-15 01:00 PM",
  },
  {
    type: "Payment",
    description: "Customer payment - Bulk order settlement",
    by: "Admin",
    amount: 1500,
    balance: 2601.15,
    date: "2024-12-15 02:10 PM",
  },
  {
    type: "Sale",
    description: "Sale - PH2401-0006",
    by: "Sarah Wilson",
    amount: 246.35,
    balance: 2847.5,
    date: "2024-12-15 03:30 PM",
  },
];

const typeConfig: Record<EntryType, { icon: LucideIcon; className: string }> = {
  Opening: { icon: DollarSign, className: "bg-[#eff6ff] text-[#2563eb]" },
  Sale: { icon: ShoppingCart, className: "bg-[#ecfdf5] text-[#16a34a]" },
  Payment: { icon: Banknote, className: "bg-[#ecfdf5] text-[#16a34a]" },
  Expense: { icon: TrendingDown, className: "bg-[#fff1f2] text-[#e11d48]" },
  Withdrawal: { icon: ArrowDownRight, className: "bg-[#fff1f2] text-[#e11d48]" },
};

function TypeCell({ type }: { type: EntryType }) {
  const { icon: Icon, className } = typeConfig[type];

  return (
    <span className="flex items-center gap-2.5 whitespace-nowrap">
      <span
        className={cn(
          "grid size-6 shrink-0 place-items-center rounded-full ring-1 ring-black/[0.04] ring-inset",
          className
        )}
      >
        <Icon className="size-3.5" strokeWidth={2} />
      </span>
      <span className="text-[13px] font-medium text-strong">{type}</span>
    </span>
  );
}

const columns: TableColumn<Entry>[] = [
  {
    header: "Type",
    cell: (entry) => <TypeCell type={entry.type} />,
  },
  {
    header: "Description",
    cell: (entry) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {entry.description}
      </span>
    ),
  },
  {
    header: "By",
    cell: (entry) => (
      <span className="text-[13px] whitespace-nowrap text-body">{entry.by}</span>
    ),
  },
  {
    header: "Amount",
    align: "right",
    cell: (entry) => (
      <span
        className={cn(
          "text-[13px] font-semibold whitespace-nowrap tabular-nums",
          entry.amount >= 0 ? "text-positive" : "text-negative"
        )}
      >
        {formatSignedCurrency(entry.amount)}
      </span>
    ),
  },
  {
    header: "Balance",
    align: "right",
    cell: (entry) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(entry.balance)}
      </span>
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
];

const pageSize = 8;

export default function CashRegisterPage() {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return entries;

    return entries.filter(
      (entry) =>
        entry.type.toLowerCase().includes(term) ||
        entry.description.toLowerCase().includes(term) ||
        entry.by.toLowerCase().includes(term)
    );
  }, [query]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const rows = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );
  const from = filtered.length === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const to = Math.min(currentPage * pageSize, filtered.length);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Cash Register"
        description="Manage cash register sessions and transactions"
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
            <ActionButton variant="outline">
              <Lock className="size-4" strokeWidth={1.9} />
              Close Register
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="dash-in rounded-xl border border-line bg-panel p-4">
          <p className="text-[12.5px] font-medium text-subtle">
            Opening Balance
          </p>
          <p className="mt-2.5 text-[26px] leading-none font-semibold tracking-tight text-foreground tabular-nums">
            {formatCurrency(500)}
          </p>
        </div>

        <div className="dash-in rounded-xl border border-line bg-panel p-4">
          <p className="text-[12.5px] font-medium text-subtle">
            Current Balance
          </p>
          <p className="mt-2.5 text-[26px] leading-none font-semibold tracking-tight text-positive tabular-nums">
            {formatCurrency(2847.5)}
          </p>
        </div>

        <div className="dash-in rounded-xl border border-line bg-panel p-4">
          <p className="text-[12.5px] font-medium text-subtle">Status</p>
          <p className="mt-3.5 flex items-center gap-2 text-[20px] leading-none font-semibold tracking-tight text-positive">
            <span className="size-2.5 rounded-full bg-positive" />
            Open
          </p>
        </div>

        <div className="dash-in rounded-xl border border-line bg-panel p-4">
          <p className="text-[12.5px] font-medium text-subtle">Opened By</p>
          <p className="mt-2.5 text-[15px] leading-none font-semibold text-strong">
            Sarah Wilson
          </p>
          <p className="mt-2 flex items-center gap-1.5 text-[11.5px] text-faint">
            <Clock className="size-3.5 shrink-0" strokeWidth={1.9} />
            2024-12-15 08:00 AM
          </p>
        </div>
      </div>

      <Toolbar>
        <SearchField
          placeholder="Search entries..."
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(entry) => `${entry.description}-${entry.date}`}
        minWidth="min-w-[1020px]"
        emptyMessage="No entries match your search."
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
