"use client";

import { useMemo, useState } from "react";
import { Plus } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { ViewButton } from "@/components/sales/view-button";
import { CreateQuotationModal } from "@/components/sales/create-quotation-modal";
import { formatCurrency } from "@/lib/format";

type QuoteStatus = "Pending" | "Accepted" | "Expired";

type Quotation = {
  quote: string;
  customer: string;
  date: string;
  validUntil: string;
  items: number;
  total: number;
  status: QuoteStatus;
};

const quotations: Quotation[] = [
  {
    quote: "QUO-001",
    customer: "City Hospital",
    date: "Dec 15, 2024",
    validUntil: "Dec 30, 2024",
    items: 15,
    total: 4520,
    status: "Pending",
  },
  {
    quote: "QUO-002",
    customer: "Wellness Clinic",
    date: "Dec 14, 2024",
    validUntil: "Dec 29, 2024",
    items: 8,
    total: 1890.5,
    status: "Accepted",
  },
  {
    quote: "QUO-003",
    customer: "Care Pharmacy Chain",
    date: "Dec 13, 2024",
    validUntil: "Dec 28, 2024",
    items: 25,
    total: 12350,
    status: "Pending",
  },
  {
    quote: "QUO-004",
    customer: "HealthPlus Medical",
    date: "Dec 12, 2024",
    validUntil: "Dec 27, 2024",
    items: 5,
    total: 780,
    status: "Expired",
  },
  {
    quote: "QUO-005",
    customer: "Metro General Hospital",
    date: "Dec 11, 2024",
    validUntil: "Dec 26, 2024",
    items: 18,
    total: 8900,
    status: "Accepted",
  },
];

const statusTones: Record<QuoteStatus, StatusTone> = {
  Pending: "warning",
  Accepted: "positive",
  Expired: "neutral",
};

const columns: TableColumn<Quotation>[] = [
  {
    header: "Quote #",
    cell: (quote) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {quote.quote}
      </span>
    ),
  },
  {
    header: "Customer",
    cell: (quote) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {quote.customer}
      </span>
    ),
  },
  {
    header: "Date",
    cell: (quote) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {quote.date}
      </span>
    ),
  },
  {
    header: "Valid Until",
    cell: (quote) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {quote.validUntil}
      </span>
    ),
  },
  {
    header: "Items",
    align: "center",
    cell: (quote) => (
      <span className="text-[13px] text-body tabular-nums">{quote.items}</span>
    ),
  },
  {
    header: "Total",
    align: "right",
    cell: (quote) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(quote.total)}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (quote) => (
      <StatusBadge tone={statusTones[quote.status]}>
        {quote.status}
      </StatusBadge>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (quote) => <ViewButton label={quote.quote} />,
  },
];

export default function QuotationsPage() {
  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return quotations;

    return quotations.filter(
      (quote) =>
        quote.quote.toLowerCase().includes(term) ||
        quote.customer.toLowerCase().includes(term)
    );
  }, [query]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Quotations"
        description="Create and manage price quotations"
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            New Quotation
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder="Search quotations..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={filtered}
        getRowKey={(quote) => quote.quote}
        minWidth="min-w-[1080px]"
        emptyMessage="No quotations match your search."
      />

      <CreateQuotationModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
