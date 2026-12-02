"use client";

import { useMemo, useState } from "react";
import { Download, Eye, FileText, Printer } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import { IconTile } from "@/components/inventory/icon-tile";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { formatCurrency } from "@/lib/format";

type InvoiceStatus = "Paid" | "Partial" | "Unpaid";

type Invoice = {
  number: string;
  date: string;
  customer: string;
  items: number;
  total: number;
  status: InvoiceStatus;
};

const invoices: Invoice[] = [
  {
    number: "PH2401-0001",
    date: "Dec 15, 2024",
    customer: "John Smith",
    items: 3,
    total: 151.25,
    status: "Paid",
  },
  {
    number: "PH2401-0002",
    date: "Dec 15, 2024",
    customer: "Emily Davis",
    items: 2,
    total: 93.5,
    status: "Paid",
  },
  {
    number: "PH2401-0003",
    date: "Dec 14, 2024",
    customer: "Robert Wilson",
    items: 5,
    total: 231,
    status: "Partial",
  },
  {
    number: "PH2401-0004",
    date: "Dec 14, 2024",
    customer: "Maria Garcia",
    items: 1,
    total: 70.4,
    status: "Paid",
  },
  {
    number: "PH2401-0005",
    date: "Dec 13, 2024",
    customer: "David Brown",
    items: 4,
    total: 311.3,
    status: "Unpaid",
  },
  {
    number: "PH2401-0006",
    date: "Dec 13, 2024",
    customer: "Sarah Johnson",
    items: 2,
    total: 46.75,
    status: "Paid",
  },
  {
    number: "PH2401-0007",
    date: "Dec 12, 2024",
    customer: "Michael Lee",
    items: 3,
    total: 176,
    status: "Paid",
  },
  {
    number: "PH2401-0008",
    date: "Dec 12, 2024",
    customer: "Jennifer White",
    items: 2,
    total: 96.8,
    status: "Partial",
  },
];

const statusTones: Record<InvoiceStatus, StatusTone> = {
  Paid: "positive",
  Partial: "warning",
  Unpaid: "negative",
};

export default function InvoicesPage() {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return invoices;

    return invoices.filter(
      (invoice) =>
        invoice.number.toLowerCase().includes(term) ||
        invoice.customer.toLowerCase().includes(term)
    );
  }, [query]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Invoices"
        description="Manage and print sales invoices"
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            Export All
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder="Search invoices..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-line bg-panel px-5 py-14 text-center text-[13px] text-faint">
          No invoices match your search.
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filtered.map((invoice, index) => (
            <article
              key={invoice.number}
              className="dash-in flex flex-col rounded-xl border border-line bg-panel p-4 transition-colors duration-200 hover:border-line-strong"
              style={{ animationDelay: `${40 + index * 25}ms` }}
            >
              <div className="flex items-start gap-3">
                <IconTile icon={FileText} tone="brand" />
                <div className="min-w-0 flex-1 pt-0.5">
                  <h2 className="truncate text-[13.5px] font-semibold tracking-tight text-strong">
                    {invoice.number}
                  </h2>
                  <p className="mt-0.5 text-[11px] text-faint">{invoice.date}</p>
                </div>
                <StatusBadge tone={statusTones[invoice.status]}>
                  {invoice.status}
                </StatusBadge>
              </div>

              <dl className="mt-4 space-y-2">
                <div className="flex items-center justify-between gap-3 text-[12px]">
                  <dt className="text-muted-foreground">Customer</dt>
                  <dd className="truncate font-medium text-body">
                    {invoice.customer}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-3 text-[12px]">
                  <dt className="text-muted-foreground">Items</dt>
                  <dd className="font-medium text-body tabular-nums">
                    {invoice.items}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-3 border-t border-line pt-2">
                  <dt className="text-[13px] font-semibold text-strong">Total</dt>
                  <dd className="text-[13px] font-semibold text-strong tabular-nums">
                    {formatCurrency(invoice.total)}
                  </dd>
                </div>
              </dl>

              <div className="mt-3.5 grid grid-cols-2 gap-2">
                <ActionButton variant="soft" size="sm">
                  <Eye className="size-3.5" strokeWidth={1.9} />
                  View
                </ActionButton>
                <ActionButton
                  variant="primary"
                  size="sm"
                  onClick={() => window.print()}
                >
                  <Printer className="size-3.5" strokeWidth={1.9} />
                  Print
                </ActionButton>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
