"use client";

/**
 * The financial ledger page.
 *
 * The list comes from `GET /transactions`. **The ledger is a register
 * over the source records** — every row points back at the document
 * that carries the money, and the rows are written by the system, never
 * by the client.
 *
 * **The direction is the server's.** A row carries `direction` (`in` or
 * `out`) alongside a signed `amount`, so the two never have to be
 * reconciled against each other: the client reads the sign the server
 * wrote.
 */

import { useMemo, useState } from "react";
import { Download, Minus, Plus, type LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { SummaryCard } from "@/components/inventory/summary-card";
import { Pagination } from "@/components/inventory/pagination";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  listTransactions,
  type FinancialTransaction,
} from "@/lib/api/finance";
import {
  formatCurrency,
  formatDate,
  formatSignedCurrency,
} from "@/lib/format";
import { cn } from "@/lib/utils";

const pageSize = 10;

/** The source types the server writes. */
const SOURCE_TYPES = ["sale", "expense", "income", "purchase", "customer", "manual"];

type Direction = { icon: LucideIcon; className: string };

/** The icon a direction wears. */
function direction(row: FinancialTransaction): Direction {
  return row.direction === "in"
    ? { icon: Plus, className: "bg-positive/12 text-positive" }
    : { icon: Minus, className: "bg-negative/12 text-negative" };
}

export default function TransactionsPage() {
  const { t, locale } = useMessages();

  const [query, setQuery] = useState("");
  const [source, setSource] = useState("all");
  const [page, setPage] = useState(1);

  const transactions = useResource(
    () =>
      listTransactions({
        page,
        page_size: pageSize,
        source_type: source === "all" ? undefined : source,
      }),
    [page, source],
  );

  const rows = transactions.data?.data ?? [];
  const total = transactions.data?.meta.total ?? 0;
  const totalPages = transactions.data?.meta.total_pages ?? 1;

  const sourceOptions = useMemo(
    () => [
      { value: "all", label: t("finance.transactions.allTypes") },
      ...SOURCE_TYPES.map((value) => ({
        value,
        label: t(`finance.transactions.source.${value}`),
      })),
    ],
    [t],
  );

  // The search is over the rows on screen: the ledger's own search
  // endpoint does not exist, and a till that filters what it is
  // looking at is the behaviour the staff member expects.
  const visible = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = transactions.data?.data ?? [];
    if (!term) return all;

    return all.filter((row) =>
      [
        row.transaction_code,
        row.description ?? "",
        row.source_number ?? "",
        row.source_type,
      ].some((value) => value.toLowerCase().includes(term)),
    );
  }, [transactions.data, query]);

  const columns: TableColumn<FinancialTransaction>[] = [
    {
      header: "TXN #",
      cell: (row) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
          {row.transaction_code}
        </span>
      ),
    },
    {
      header: t("finance.expenses.description"),
      cell: (row) => {
        const { icon: Icon, className } = direction(row);

        return (
          <div className="flex items-center gap-3">
            <span
              className={cn(
                "grid size-7 shrink-0 place-items-center rounded-sm",
                className
              )}
            >
              <Icon className="size-3" strokeWidth={2.4} />
            </span>
            <span className="min-w-0">
              <span className="block text-[13px] font-medium whitespace-nowrap text-strong">
                {row.description ?? row.source_number ?? row.source_type}
              </span>
              {row.source_number ? (
                <span className="mt-0.5 block text-[11.5px] whitespace-nowrap text-faint">
                  {row.source_number}
                </span>
              ) : null}
            </span>
          </div>
        );
      },
    },
    {
      header: t("finance.expenses.category"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {t(`finance.transactions.source.${row.source_type}`)}
        </span>
      ),
    },
    {
      header: t("finance.payments.amount"),
      align: "right",
      cell: (row) => (
        <span
          className={cn(
            "text-[13px] font-semibold whitespace-nowrap tabular-nums",
            row.direction === "in" ? "text-positive" : "text-negative"
          )}
        >
          {formatSignedCurrency(row.amount, locale)}
        </span>
      ),
    },
    {
      header: t("common.date"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDate(row.transaction_date, locale)}
        </span>
      ),
    },
  ];

  const totalIn = rows
    .filter((row) => row.direction === "in")
    .reduce((sum, row) => sum + Number(row.amount), 0);
  const totalOut = rows
    .filter((row) => row.direction === "out")
    .reduce((sum, row) => sum + Math.abs(Number(row.amount)), 0);
  const netBalance = totalIn - totalOut;

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("finance.transactions.title")}
        description={t("finance.transactions.subtitle")}
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            {t("reports.export")}
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <SummaryCard
          label={t("finance.transactions.totalIncome")}
          value={formatCurrency(totalIn, locale)}
          valueTone="positive"
        />
        <SummaryCard
          label={t("finance.transactions.totalExpenses")}
          value={formatCurrency(totalOut, locale)}
          valueTone="negative"
        />
        <SummaryCard
          label={t("finance.transactions.netBalance")}
          value={formatSignedCurrency(netBalance, locale)}
          valueTone={netBalance >= 0 ? "positive" : "negative"}
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("finance.transactions.searchPlaceholder")}
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("finance.transactions.allTypes")}
          options={sourceOptions}
          value={source}
          onChange={(value) => {
            setSource(value);
            setPage(1);
          }}
          className="sm:w-[150px]"
        />
      </Toolbar>

      <ResourceState
        loading={transactions.loading}
        error={transactions.error}
        empty={visible.length === 0}
        hasRows={visible.length > 0}
        emptyMessage={t("finance.transactions.empty")}
        onRetry={transactions.reload}
      >
        <DataTable
          columns={columns}
          rows={visible}
          getRowKey={(row) => row.id}
          minWidth="min-w-[1080px]"
          emptyMessage={t("finance.transactions.empty")}
          footer={
            <Pagination
              summary={`${page} / ${totalPages} · ${total}`}
              page={page}
              totalPages={totalPages}
              onPageChange={setPage}
            />
          }
        />
      </ResourceState>
    </div>
  );
}
