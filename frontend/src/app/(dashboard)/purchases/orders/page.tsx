"use client";

import { useMemo, useState } from "react";
import { Download, Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { Pagination } from "@/components/inventory/pagination";
import { CreatePurchaseOrderModal } from "@/components/purchases/create-purchase-order-modal";
import { formatCurrency } from "@/lib/format";

type OrderStatus =
  | "Draft"
  | "Pending Approval"
  | "Approved"
  | "In Transit"
  | "Received";

type PaymentStatus = "Paid" | "Partial" | "Unpaid";

type PurchaseOrder = {
  reference: string;
  supplier: string;
  orderDate: string;
  expected: string;
  amount: number;
  payment: PaymentStatus;
  status: OrderStatus;
};

const orders: PurchaseOrder[] = [
  {
    reference: "PO-2024-001",
    supplier: "PharmaCorp Distribution",
    orderDate: "Dec 10, 2024",
    expected: "Dec 20, 2024",
    amount: 8500,
    payment: "Paid",
    status: "Received",
  },
  {
    reference: "PO-2024-002",
    supplier: "GlobalMed Supply",
    orderDate: "Dec 12, 2024",
    expected: "Dec 22, 2024",
    amount: 5200.5,
    payment: "Partial",
    status: "In Transit",
  },
  {
    reference: "PO-2024-003",
    supplier: "HealthFirst Pharmacy",
    orderDate: "Dec 13, 2024",
    expected: "Dec 25, 2024",
    amount: 12300,
    payment: "Unpaid",
    status: "Approved",
  },
  {
    reference: "PO-2024-004",
    supplier: "MediCare Distributors",
    orderDate: "Dec 14, 2024",
    expected: "Dec 28, 2024",
    amount: 3400,
    payment: "Unpaid",
    status: "Pending Approval",
  },
  {
    reference: "PO-2024-005",
    supplier: "PharmaCorp Distribution",
    orderDate: "Dec 15, 2024",
    expected: "Dec 30, 2024",
    amount: 7800,
    payment: "Unpaid",
    status: "Draft",
  },
];

const paymentTones: Record<PaymentStatus, StatusTone> = {
  Paid: "positive",
  Partial: "warning",
  Unpaid: "negative",
};

const orderTones: Record<OrderStatus, StatusTone> = {
  Draft: "neutral",
  "Pending Approval": "warning",
  Approved: "info",
  "In Transit": "warning",
  Received: "positive",
};

const statusOptions = [
  { value: "all", label: "All Status" },
  { value: "Draft", label: "Draft" },
  { value: "Pending Approval", label: "Pending Approval" },
  { value: "Approved", label: "Approved" },
  { value: "In Transit", label: "In Transit" },
  { value: "Received", label: "Received" },
];

const columns: TableColumn<PurchaseOrder>[] = [
  {
    header: "Order #",
    cell: (order) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {order.reference}
      </span>
    ),
  },
  {
    header: "Supplier",
    cell: (order) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {order.supplier}
      </span>
    ),
  },
  {
    header: "Order Date",
    cell: (order) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {order.orderDate}
      </span>
    ),
  },
  {
    header: "Expected",
    cell: (order) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {order.expected}
      </span>
    ),
  },
  {
    header: "Amount",
    align: "right",
    cell: (order) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(order.amount)}
      </span>
    ),
  },
  {
    header: "Payment",
    align: "center",
    cell: (order) => (
      <StatusBadge tone={paymentTones[order.payment]}>
        {order.payment}
      </StatusBadge>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (order) => (
      <StatusBadge tone={orderTones[order.status]}>{order.status}</StatusBadge>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (order) => <RowMenu label={order.reference} />,
  },
];

const pageSize = 10;

export default function PurchaseOrdersPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return orders.filter((order) => {
      const matchesQuery =
        term.length === 0 ||
        order.reference.toLowerCase().includes(term) ||
        order.supplier.toLowerCase().includes(term);

      const matchesStatus = status === "all" || order.status === status;

      return matchesQuery && matchesStatus;
    });
  }, [query, status]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const rows = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );

  return (
    <div className="space-y-5">
      <PageHeader
        title="Purchase Orders"
        description="What is on order, and what is still outstanding."
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              New order
            </ActionButton>
          </>
        }
      />

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search orders..."
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
        />
        <Select
          ariaLabel="Filter purchase orders by status"
          options={statusOptions}
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          className="sm:w-[170px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(order) => order.reference}
        minWidth="min-w-[1040px]"
        emptyMessage="No purchase orders match your search."
        footer={
          <Pagination
            summary={`Showing ${filtered.length} of ${orders.length} orders`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />

      <CreatePurchaseOrderModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
      />
    </div>
  );
}
