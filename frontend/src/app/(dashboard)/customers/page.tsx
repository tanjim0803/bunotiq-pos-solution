"use client";

/**
 * The customers page.
 *
 * The list comes from `GET /customers`, and two of its columns are
 * **derived on the server**: `current_balance` and `total_purchases`
 * come from the ledger at read time, not from a stored column. The page
 * renders them as they arrive and never adds them up itself.
 *
 * The group column reads the group's **name from the API**. The old page
 * hardcoded "Senior Citizen" as a string in the tone map, so renaming
 * the group on the server left the page showing the old name (defect
 * #16).
 */

import { useMemo, useState } from "react";
import { Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { CustomerAvatar } from "@/components/customers/customer-avatar";
import { AddCustomerModal } from "@/components/customers/add-customer-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  listCustomerGroups,
  listCustomers,
  type Customer,
} from "@/lib/api/customers";
import { formatCurrency } from "@/lib/format";
import { cn } from "@/lib/utils";

/** The tone a group's badge wears. */
function toneForGroup(groupId: string | null): StatusTone {
  if (!groupId) return "neutral";
  const tones: StatusTone[] = ["brand", "warning", "violet", "info"];
  let sum = 0;
  for (const character of groupId) sum += character.charCodeAt(0);
  return tones[sum % tones.length];
}

export default function CustomersPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);

  const customers = useResource<Customer[]>(
    () => listCustomers({ page_size: 100 }),
    [],
  );

  const groups = useResource(
    () => listCustomerGroups(),
    [],
  );

  // The group's name comes from the API, so a rename on the server shows
  // up here without a code change (defect #16).
  const groupName = useMemo(() => {
    const names = new Map<string, string>();
    for (const group of groups.data ?? []) names.set(group.id, group.name);
    return names;
  }, [groups.data]);

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = customers.data ?? [];
    if (!term) return all;

    return all.filter((customer) => {
      const group = customer.customer_group_id
        ? (groupName.get(customer.customer_group_id) ?? "")
        : "";

      return (
        customer.name.toLowerCase().includes(term) ||
        customer.customer_code.toLowerCase().includes(term) ||
        (customer.phone ?? "").toLowerCase().includes(term) ||
        group.toLowerCase().includes(term)
      );
    });
  }, [customers.data, query, groupName]);

  const columns: TableColumn<Customer>[] = [
    {
      header: t("customers.name"),
      cell: (customer) => (
        <div className="flex items-center gap-3">
          <CustomerAvatar name={customer.name} />
          <span className="min-w-0">
            <span className="block text-[13px] leading-snug font-medium whitespace-nowrap text-strong">
              {customer.name}
            </span>
            <span className="mt-0.5 block text-[11.5px] whitespace-nowrap text-faint">
              {customer.customer_code}
            </span>
          </span>
        </div>
      ),
    },
    {
      header: t("common.phone"),
      cell: (customer) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {customer.phone ?? "—"}
        </span>
      ),
    },
    {
      header: t("customers.group"),
      cell: (customer) => (
        <StatusBadge tone={toneForGroup(customer.customer_group_id)}>
          {customer.customer_group_id
            ? (groupName.get(customer.customer_group_id) ?? t("customers.noGroup"))
            : t("customers.noGroup")}
        </StatusBadge>
      ),
    },
    {
      header: t("customers.totalPurchases"),
      align: "right",
      cell: (customer) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(customer.total_purchases)}
        </span>
      ),
    },
    {
      header: t("customers.currentBalance"),
      align: "right",
      cell: (customer) => (
        <span
          className={cn(
            "text-[13px] font-semibold whitespace-nowrap tabular-nums",
            Number(customer.current_balance) > 0 ? "text-warning" : "text-strong"
          )}
        >
          {formatCurrency(customer.current_balance)}
        </span>
      ),
    },
    {
      header: t("common.status"),
      align: "right",
      cell: (customer) => (
        <StatusBadge tone={customer.is_active ? "positive" : "neutral"}>
          {customer.is_active ? t("common.active") : t("common.inactive")}
        </StatusBadge>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("customers.title")}
        description={t("customers.subtitle")}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            {t("customers.add")}
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder={t("customers.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
      </Toolbar>

      <ResourceState
        loading={customers.loading}
        error={customers.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("customers.empty")}
        onRetry={customers.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(customer) => customer.id}
          minWidth="min-w-[920px]"
          emptyMessage={t("customers.empty")}
        />
      </ResourceState>

      <AddCustomerModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={customers.reload}
      />
    </div>
  );
}
