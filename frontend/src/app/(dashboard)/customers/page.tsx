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
import { RowMenu } from "@/components/inventory/row-menu";
import { CustomerAvatar } from "@/components/customers/customer-avatar";
import { AddCustomerModal } from "@/components/customers/add-customer-modal";
import { formatCurrency } from "@/lib/format";
import { cn } from "@/lib/utils";

type CustomerGroup = "Regular" | "Premium" | "Senior";

type CustomerStatus = "active" | "inactive";

type Customer = {
  name: string;
  code: string;
  phone: string;
  group: CustomerGroup;
  totalPurchases: number;
  balance: number;
  status: CustomerStatus;
};

const customers: Customer[] = [
  {
    name: "John Smith",
    code: "CUS-001",
    phone: "+1-555-1001",
    group: "Regular",
    totalPurchases: 2450,
    balance: 0,
    status: "active",
  },
  {
    name: "Emily Davis",
    code: "CUS-002",
    phone: "+1-555-1002",
    group: "Premium",
    totalPurchases: 5680,
    balance: 120,
    status: "active",
  },
  {
    name: "Robert Wilson",
    code: "CUS-003",
    phone: "+1-555-1003",
    group: "Regular",
    totalPurchases: 1890,
    balance: 231,
    status: "active",
  },
  {
    name: "Maria Garcia",
    code: "CUS-004",
    phone: "+1-555-1004",
    group: "Senior",
    totalPurchases: 3200,
    balance: 0,
    status: "active",
  },
  {
    name: "David Brown",
    code: "CUS-005",
    phone: "+1-555-1005",
    group: "Regular",
    totalPurchases: 890,
    balance: 311.3,
    status: "active",
  },
  {
    name: "Sarah Johnson",
    code: "CUS-006",
    phone: "+1-555-1006",
    group: "Premium",
    totalPurchases: 7800,
    balance: 0,
    status: "active",
  },
  {
    name: "Michael Lee",
    code: "CUS-007",
    phone: "+1-555-1007",
    group: "Regular",
    totalPurchases: 1560,
    balance: 0,
    status: "active",
  },
  {
    name: "Jennifer White",
    code: "CUS-008",
    phone: "+1-555-1008",
    group: "Senior",
    totalPurchases: 2100,
    balance: 96.8,
    status: "inactive",
  },
];

const groupTones: Record<CustomerGroup, StatusTone> = {
  Regular: "brand",
  Premium: "warning",
  Senior: "violet",
};

const columns: TableColumn<Customer>[] = [
  {
    header: "Customer",
    cell: (customer) => (
      <div className="flex items-center gap-3">
        <CustomerAvatar name={customer.name} />
        <span className="min-w-0">
          <span className="block text-[13px] leading-snug font-medium whitespace-nowrap text-strong">
            {customer.name}
          </span>
          <span className="mt-0.5 block text-[11.5px] whitespace-nowrap text-faint">
            {customer.code}
          </span>
        </span>
      </div>
    ),
  },
  {
    header: "Phone",
    cell: (customer) => (
      <span className="text-[12.5px] whitespace-nowrap text-body">
        {customer.phone}
      </span>
    ),
  },
  {
    header: "Group",
    cell: (customer) => (
      <StatusBadge tone={groupTones[customer.group]}>
        {customer.group}
      </StatusBadge>
    ),
  },
  {
    header: "Total Purchases",
    align: "right",
    cell: (customer) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        {formatCurrency(customer.totalPurchases)}
      </span>
    ),
  },
  {
    header: "Balance",
    align: "right",
    cell: (customer) => (
      <span
        className={cn(
          "text-[13px] font-semibold whitespace-nowrap tabular-nums",
          customer.balance > 0 ? "text-warning" : "text-strong"
        )}
      >
        {formatCurrency(customer.balance)}
      </span>
    ),
  },
  {
    header: "Status",
    align: "right",
    cell: (customer) => (
      <StatusBadge
        tone={customer.status === "active" ? "positive" : "neutral"}
      >
        {customer.status}
      </StatusBadge>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (customer) => <RowMenu label={customer.name} />,
  },
];

export default function CustomersPage() {
  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return customers;

    return customers.filter(
      (customer) =>
        customer.name.toLowerCase().includes(term) ||
        customer.code.toLowerCase().includes(term) ||
        customer.phone.toLowerCase().includes(term) ||
        customer.group.toLowerCase().includes(term)
    );
  }, [query]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Customers"
        description={`Manage your customer directory (${customers.length} customers)`}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            Add Customer
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder="Search customers..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={filtered}
        getRowKey={(customer) => customer.code}
        minWidth="min-w-[920px]"
        emptyMessage="No customers match your search."
      />

      <AddCustomerModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
