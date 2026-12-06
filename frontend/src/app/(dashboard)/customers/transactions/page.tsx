"use client";

/**
 * The customer ledger.
 *
 * The ledger is **append-only**: a row is written when something
 * happens and is never edited. The server writes the debit, the credit
 * and the balance after; the page renders them and never computes a
 * running balance of its own, because a running balance computed in
 * the browser will disagree with the ledger the moment a page of
 * history is missing.
 */

import { useMemo, useState } from "react";
import { PageHeader } from "@/components/layout/page-header";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { CustomerStat } from "@/components/customers/customer-stat";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  listCustomerTransactionsGlobal,
  listCustomers,
  type Customer,
  type CustomerTransaction,
} from "@/lib/api/customers";
import { formatCurrency, formatDate, formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

/** The tone a transaction type wears. */
function toneForType(type: string): StatusTone {
  switch (type) {
    case "sale":
      return "info";
    case "payment":
      return "positive";
    case "purchase":
      return "warning";
    case "credit_note":
      return "violet";
    default:
      return "neutral";
  }
}

export default function CustomerTransactionsPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");
  const [type, setType] = useState("all");

  const transactions = useResource<CustomerTransaction[]>(
    () => listCustomerTransactionsGlobal({ page_size: 100 }),
    [],
  );

  const customers = useResource<Customer[]>(
    () => listCustomers({ page_size: 100 }),
    [],
  );

  const customerName = useMemo(() => {
    const names = new Map<string, string>();
    for (const customer of customers.data ?? []) {
      names.set(customer.id, customer.name);
    }
    return names;
  }, [customers.data]);

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = transactions.data ?? [];

    return all.filter((transaction) => {
      const matchesType =
        type === "all" || transaction.transaction_type === type;

      if (!matchesType) return false;
      if (!term) return true;

      const name = customerName.get(transaction.customer_id) ?? "";

      return (
        transaction.transaction_number.toLowerCase().includes(term) ||
        name.toLowerCase().includes(term) ||
        (transaction.reference_number ?? "").toLowerCase().includes(term)
      );
    });
  }, [transactions.data, query, type, customerName]);

  const totalDebit = rows.reduce(
    (sum, transaction) => sum + Number(transaction.debit_amount),
    0,
  );
  const totalCredit = rows.reduce(
    (sum, transaction) => sum + Number(transaction.credit_amount),
    0,
  );

  const columns: TableColumn<CustomerTransaction>[] = [
    {
      header: t("customerTransactions.number"),
      cell: (transaction) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
          {transaction.transaction_number}
        </span>
      ),
    },
    {
      header: t("customerTransactions.customer"),
      cell: (transaction) => (
        <span className="text-[13px] whitespace-nowrap text-body">
          {customerName.get(transaction.customer_id) ?? "—"}
        </span>
      ),
    },
    {
      header: t("customerTransactions.type"),
      align: "center",
      cell: (transaction) => (
        <StatusBadge tone={toneForType(transaction.transaction_type)}>
          {t(`customerTransactions.type.${transaction.transaction_type}`) ||
            transaction.transaction_type}
        </StatusBadge>
      ),
    },
    {
      header: t("common.reference"),
      cell: (transaction) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {transaction.reference_number ?? "—"}
        </span>
      ),
    },
    {
      header: t("customerTransactions.debit"),
      align: "right",
      cell: (transaction) => (
        <span
          className={cn(
            "text-[13px] font-semibold whitespace-nowrap tabular-nums",
            Number(transaction.debit_amount) > 0
              ? "text-strong"
              : "text-faint",
          )}
        >
          {formatCurrency(transaction.debit_amount)}
        </span>
      ),
    },
    {
      header: t("customerTransactions.credit"),
      align: "right",
      cell: (transaction) => (
        <span
          className={cn(
            "text-[13px] font-semibold whitespace-nowrap tabular-nums",
            Number(transaction.credit_amount) > 0
              ? "text-positive"
              : "text-faint",
          )}
        >
          {formatCurrency(transaction.credit_amount)}
        </span>
      ),
    },
    {
      header: t("customerTransactions.balanceAfter"),
      align: "right",
      cell: (transaction) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(transaction.balance_after)}
        </span>
      ),
    },
    {
      header: t("customerTransactions.businessDate"),
      cell: (transaction) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDate(transaction.business_date)}
        </span>
      ),
    },
  ];

  const typeOptions = [
    { value: "all", label: t("common.none") },
    { value: "sale", label: t("customerTransactions.type.sale") },
    { value: "payment", label: t("customerTransactions.type.payment") },
    { value: "purchase", label: t("customerTransactions.type.purchase") },
    {
      value: "credit_note",
      label: t("customerTransactions.type.credit_note"),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("customerTransactions.title")}
        description={t("customerTransactions.subtitle")}
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <CustomerStat
          label={t("customerTransactions.title")}
          value={formatNumber(rows.length)}
        />
        <CustomerStat
          label={t("customerTransactions.debit")}
          value={formatCurrency(totalDebit)}
          tone="warning"
        />
        <CustomerStat
          label={t("customerTransactions.credit")}
          value={formatCurrency(totalCredit)}
          tone="positive"
        />
        <CustomerStat
          label={t("common.balance")}
          value={formatCurrency(totalDebit - totalCredit)}
          tone="brand"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("common.search")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("customerTransactions.type")}
          options={typeOptions}
          value={type}
          onChange={setType}
          className="sm:w-[180px]"
        />
      </Toolbar>

      <ResourceState
        loading={transactions.loading}
        error={transactions.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("customerTransactions.empty")}
        onRetry={transactions.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(transaction) => transaction.id}
          minWidth="min-w-[1040px]"
          emptyMessage={t("customerTransactions.empty")}
        />
      </ResourceState>
    </div>
  );
}
