"use client";

import { useMemo, useState } from "react";
import {
  Briefcase,
  DollarSign,
  Download,
  FileText,
  TrendingUp,
} from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { Pagination } from "@/components/inventory/pagination";
import { FinanceStatCard } from "@/components/finance/stat-card";
import { MethodCell } from "@/components/finance/method-cell";
import { formatCurrency } from "@/lib/format";

type IncomeSource = "Sales" | "Services" | "Refunds" | "Other";

type Income = {
  reference: string;
  description: string;
  code: string;
  source: IncomeSource;
  amount: number;
  method: string;
  date: string;
};

const income: Income[] = [
  {
    reference: "INC-2024-001",
    description: "Daily POS sales revenue",
    code: "POS-DAILY-1215",
    source: "Sales",
    amount: 4280,
    method: "Mixed",
    date: "Dec 15, 2024",
  },
  {
    reference: "INC-2024-002",
    description: "Online order deliveries",
    code: "ONL-1215",
    source: "Sales",
    amount: 1850,
    method: "Online",
    date: "Dec 15, 2024",
  },
  {
    reference: "INC-2024-003",
    description: "Health consultation fees",
    code: "SVC-1215-001",
    source: "Services",
    amount: 350,
    method: "Cash",
    date: "Dec 15, 2024",
  },
  {
    reference: "INC-2024-004",
    description: "Daily POS sales revenue",
    code: "POS-DAILY-1214",
    source: "Sales",
    amount: 3920,
    method: "Mixed",
    date: "Dec 14, 2024",
  },
  {
    reference: "INC-2024-005",
    description: "Supplier refund - damaged goods",
    code: "REF-SUP-001",
    source: "Refunds",
    amount: 450,
    method: "Bank Transfer",
    date: "Dec 14, 2024",
  },
  {
    reference: "INC-2024-006",
    description: "Blood pressure monitoring service",
    code: "SVC-1214-002",
    source: "Services",
    amount: 120,
    method: "Cash",
    date: "Dec 14, 2024",
  },
  {
    reference: "INC-2024-007",
    description: "Daily POS sales revenue",
    code: "POS-DAILY-1213",
    source: "Sales",
    amount: 4150,
    method: "Mixed",
    date: "Dec 13, 2024",
  },
  {
    reference: "INC-2024-008",
    description: "Commission from insurance partner",
    code: "COMM-04-001",
    source: "Other",
    amount: 780,
    method: "Bank Transfer",
    date: "Dec 13, 2024",
  },
];

const sourceTones: Record<IncomeSource, StatusTone> = {
  Sales: "positive",
  Services: "info",
  Refunds: "warning",
  Other: "brand",
};

const sourceOptions = [
  { value: "all", label: "All" },
  ...Array.from(new Set(income.map((item) => item.source))).map((source) => ({
    value: source,
    label: source,
  })),
];

const columns: TableColumn<Income>[] = [
  {
    header: "Income #",
    cell: (item) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {item.reference}
      </span>
    ),
  },
  {
    header: "Description",
    cell: (item) => (
      <div className="min-w-0">
        <p className="text-[13px] font-medium whitespace-nowrap text-strong">
          {item.description}
        </p>
        <p className="mt-0.5 text-[11.5px] whitespace-nowrap text-faint">
          {item.code}
        </p>
      </div>
    ),
  },
  {
    header: "Source",
    cell: (item) => (
      <StatusBadge tone={sourceTones[item.source]}>{item.source}</StatusBadge>
    ),
  },
  {
    header: "Amount",
    align: "right",
    cell: (item) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-positive tabular-nums">
        {formatCurrency(item.amount)}
      </span>
    ),
  },
  {
    header: "Method",
    cell: (item) => <MethodCell method={item.method} />,
  },
  {
    header: "Date",
    cell: (item) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {item.date}
      </span>
    ),
  },
];

const pageSize = 10;

export default function IncomePage() {
  const [query, setQuery] = useState("");
  const [source, setSource] = useState("all");
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return income.filter((item) => {
      const matchesQuery =
        term.length === 0 ||
        item.reference.toLowerCase().includes(term) ||
        item.description.toLowerCase().includes(term) ||
        item.code.toLowerCase().includes(term);

      const matchesSource = source === "all" || item.source === source;

      return matchesQuery && matchesSource;
    });
  }, [query, source]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const rows = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );
  const from = filtered.length === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const to = Math.min(currentPage * pageSize, filtered.length);

  const sumBy = (predicate: (item: Income) => boolean) =>
    income.filter(predicate).reduce((sum, item) => sum + item.amount, 0);

  const totalIncome = income.reduce((sum, item) => sum + item.amount, 0);
  const salesIncome = sumBy((item) => item.source === "Sales");
  const servicesIncome = sumBy((item) => item.source === "Services");
  const otherIncome = sumBy(
    (item) => item.source === "Refunds" || item.source === "Other"
  );

  return (
    <div className="space-y-5">
      <PageHeader
        title="Income"
        description={`Track all revenue and income sources (${income.length} entries)`}
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            Export
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <FinanceStatCard
          label="Total Income"
          value={formatCurrency(totalIncome)}
          icon={DollarSign}
          tone="green"
          valueClassName="text-positive"
        />
        <FinanceStatCard
          label="Sales"
          value={formatCurrency(salesIncome)}
          icon={FileText}
          tone="blue"
        />
        <FinanceStatCard
          label="Services"
          value={formatCurrency(servicesIncome)}
          icon={Briefcase}
          tone="brand"
        />
        <FinanceStatCard
          label="Other"
          value={formatCurrency(otherIncome)}
          icon={TrendingUp}
          tone="amber"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search income..."
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
        />
        <Select
          ariaLabel="Filter income by source"
          options={sourceOptions}
          value={source}
          onChange={(value) => {
            setSource(value);
            setPage(1);
          }}
          className="sm:w-[150px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(item) => item.reference}
        minWidth="min-w-[1000px]"
        emptyMessage="No income records match your search."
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
