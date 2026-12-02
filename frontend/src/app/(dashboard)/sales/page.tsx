"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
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
import { formatCurrency } from "@/lib/format";

type SaleStatus = "Paid" | "Partial" | "Unpaid";

type Sale = {
  invoice: string;
  customer: string;
  date: string;
  items: number;
  total: number;
  status: SaleStatus;
};

const sales: Sale[] = [
  {
    invoice: "PH2401-0001",
    customer: "John Smith",
    date: "Dec 15, 2024",
    items: 3,
    total: 151.25,
    status: "Paid",
  },
  {
    invoice: "PH2401-0002",
    customer: "Emily Davis",
    date: "Dec 15, 2024",
    items: 2,
    total: 93.5,
    status: "Paid",
  },
  {
    invoice: "PH2401-0003",
    customer: "Robert Wilson",
    date: "Dec 14, 2024",
    items: 5,
    total: 231,
    status: "Partial",
  },
  {
    invoice: "PH2401-0004",
    customer: "Maria Garcia",
    date: "Dec 14, 2024",
    items: 1,
    total: 70.4,
    status: "Paid",
  },
  {
    invoice: "PH2401-0005",
    customer: "David Brown",
    date: "Dec 13, 2024",
    items: 4,
    total: 311.3,
    status: "Unpaid",
  },
  {
    invoice: "PH2401-0006",
    customer: "Sarah Johnson",
    date: "Dec 13, 2024",
    items: 2,
    total: 46.75,
    status: "Paid",
  },
  {
    invoice: "PH2401-0007",
    customer: "Michael Lee",
    date: "Dec 12, 2024",
    items: 3,
    total: 176,
    status: "Paid",
  },
  {
    invoice: "PH2401-0008",
    customer: "Jennifer White",
    date: "Dec 12, 2024",
    items: 2,
    total: 96.8,
    status: "Partial",
  },
  {
    invoice: "PH2401-0009",
    customer: "James Taylor",
    date: "Dec 11, 2024",
    items: 6,
    total: 369.6,
    status: "Paid",
  },
  {
    invoice: "PH2401-0010",
    customer: "Amanda Clark",
    date: "Dec 11, 2024",
    items: 1,
    total: 42.89,
    status: "Paid",
  },
];

const statusTones: Record<SaleStatus, StatusTone> = {
  Paid: "positive",
  Partial: "warning",
  Unpaid: "negative",
};

const statusOptions = [
  { value: "all", label: "All Status" },
  { value: "Paid", label: "Paid" },
  { value: "Partial", label: "Partial" },
  { value: "Unpaid", label: "Unpaid" },
];

const columns: TableColumn<Sale>[] = [
  {
    header: "Invoice",
    cell: (sale) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {sale.invoice}
      </span>
    ),
  },
  {
    header: "Customer",
    cell: (sale) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {sale.customer}
      </span>
    ),
  },
  {
    header: "Date",
    cell: (sale) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {sale.date}
      </span>
    ),
  },
  {
    header: "Items",
    align: "center",
    cell: (sale) => (
      <span className="text-[13px] text-body tabular-nums">{sale.items}</span>
    ),
  },
  {
    header: "Total",
    align: "right",
    cell: (sale) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(sale.total)}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (sale) => (
      <StatusBadge tone={statusTones[sale.status]}>{sale.status}</StatusBadge>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (sale) => <RowMenu label={sale.invoice} />,
  },
];

export default function AllSalesPage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return sales.filter((sale) => {
      const matchesQuery =
        term.length === 0 ||
        sale.invoice.toLowerCase().includes(term) ||
        sale.customer.toLowerCase().includes(term);

      const matchesStatus = status === "all" || sale.status === status;

      return matchesQuery && matchesStatus;
    });
  }, [query, status]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="All Sales"
        description={`View and manage all sales transactions (${sales.length} sales)`}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
            <ActionButton
              variant="primary"
              onClick={() => router.push("/sales/pos")}
            >
              New Sale
            </ActionButton>
          </>
        }
      />

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search by invoice or customer..."
          value={query}
          onChange={setQuery}
        />
        <Select
          ariaLabel="Filter sales by status"
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="sm:w-[150px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={filtered}
        getRowKey={(sale) => sale.invoice}
        minWidth="min-w-[980px]"
        emptyMessage="No sales match your search."
      />
    </div>
  );
}
