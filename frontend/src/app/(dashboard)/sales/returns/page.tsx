"use client";

import { useMemo, useState } from "react";
import { Download } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { ViewButton } from "@/components/sales/view-button";
import { formatCurrency } from "@/lib/format";

type ReturnStatus = "Approved" | "Pending";

type SalesReturn = {
  reference: string;
  invoice: string;
  customer: string;
  medicine: string;
  qty: number;
  refund: number;
  status: ReturnStatus;
};

const returns: SalesReturn[] = [
  {
    reference: "RET-001",
    invoice: "PH2401-0003",
    customer: "Robert Wilson",
    medicine: "Amoxicillin 500mg",
    qty: 2,
    refund: 25.98,
    status: "Approved",
  },
  {
    reference: "RET-002",
    invoice: "PH2401-0006",
    customer: "Sarah Johnson",
    medicine: "Cetirizine 10mg",
    qty: 1,
    refund: 7.99,
    status: "Approved",
  },
  {
    reference: "RET-003",
    invoice: "PH2401-0008",
    customer: "Jennifer White",
    medicine: "Omeprazole 20mg",
    qty: 1,
    refund: 18.5,
    status: "Pending",
  },
  {
    reference: "RET-004",
    invoice: "PH2401-0010",
    customer: "Amanda Clark",
    medicine: "Vitamin D3 1000IU",
    qty: 3,
    refund: 29.97,
    status: "Approved",
  },
];

const statusTones: Record<ReturnStatus, StatusTone> = {
  Approved: "positive",
  Pending: "warning",
};

const columns: TableColumn<SalesReturn>[] = [
  {
    header: "Return #",
    cell: (entry) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {entry.reference}
      </span>
    ),
  },
  {
    header: "Invoice",
    cell: (entry) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {entry.invoice}
      </span>
    ),
  },
  {
    header: "Customer",
    cell: (entry) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {entry.customer}
      </span>
    ),
  },
  {
    header: "Medicine",
    cell: (entry) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {entry.medicine}
      </span>
    ),
  },
  {
    header: "Qty",
    align: "center",
    cell: (entry) => (
      <span className="text-[13px] text-body tabular-nums">{entry.qty}</span>
    ),
  },
  {
    header: "Refund",
    align: "right",
    cell: (entry) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(entry.refund)}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (entry) => (
      <StatusBadge tone={statusTones[entry.status]}>
        {entry.status}
      </StatusBadge>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (entry) => <ViewButton label={entry.reference} />,
  },
];

export default function SalesReturnsPage() {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return returns;

    return returns.filter(
      (entry) =>
        entry.reference.toLowerCase().includes(term) ||
        entry.invoice.toLowerCase().includes(term) ||
        entry.customer.toLowerCase().includes(term) ||
        entry.medicine.toLowerCase().includes(term)
    );
  }, [query]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Sales Returns"
        description={`Manage and track product returns (${returns.length} returns)`}
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            Export
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder="Search returns..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={filtered}
        getRowKey={(entry) => entry.reference}
        minWidth="min-w-[1080px]"
        emptyMessage="No returns match your search."
      />
    </div>
  );
}
