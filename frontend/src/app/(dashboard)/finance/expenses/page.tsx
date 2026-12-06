"use client";

/**
 * The expenses page.
 *
 * The list comes from `GET /expenses`. The **category filter is the
 * server's** — the category is a closed vocabulary, so the server
 * groups and filters on exactly the values the report can group by.
 *
 * **The totals are the server's.** The summary cards show the sums of
 * the rows on screen, which is what the staff member is looking at; the
 * report's own figures live in the reports section, over a stated
 * window.
 */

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
import { SummaryCard } from "@/components/inventory/summary-card";
import { Pagination } from "@/components/inventory/pagination";
import { MethodCell } from "@/components/finance/method-cell";
import { AddExpenseModal } from "@/components/finance/add-expense-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  EXPENSE_CATEGORIES,
  listExpenses,
  type Expense,
  type ExpenseCategory,
} from "@/lib/api/finance";
import { formatCurrency, formatDate } from "@/lib/format";

const pageSize = 10;

/** The tone a category's badge wears. */
const categoryTones: Record<ExpenseCategory, StatusTone> = {
  rent: "positive",
  utilities: "info",
  salary: "positive",
  transport: "warning",
  maintenance: "warning",
  supplies: "brand",
  other: "neutral",
};

export default function ExpensesPage() {
  const { t, locale } = useMessages();

  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [page, setPage] = useState(1);
  const [addOpen, setAddOpen] = useState(false);

  const expenses = useResource(
    () =>
      listExpenses({
        page,
        page_size: pageSize,
        category: category === "all" ? undefined : (category as ExpenseCategory),
        search: query.trim() || undefined,
      }),
    [page, category, query],
  );

  const rows = expenses.data?.data ?? [];
  const total = expenses.data?.meta.total ?? 0;
  const totalPages = expenses.data?.meta.total_pages ?? 1;

  const categoryOptions = useMemo(
    () => [
      { value: "all", label: t("common.all") },
      ...EXPENSE_CATEGORIES.map((value) => ({
        value,
        label: t(`finance.expenses.category.${value}`),
      })),
    ],
    [t],
  );

  const columns: TableColumn<Expense>[] = [
    {
      header: t("finance.expenses.number"),
      cell: (expense) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
          {expense.expense_number}
        </span>
      ),
    },
    {
      header: t("finance.expenses.description"),
      cell: (expense) => (
        <div className="min-w-0">
          <p className="text-[13px] font-medium whitespace-nowrap text-strong">
            {expense.description}
          </p>
          {expense.vendor_name ? (
            <p className="mt-0.5 text-[11.5px] whitespace-nowrap text-faint">
              {expense.vendor_name}
            </p>
          ) : null}
        </div>
      ),
    },
    {
      header: t("finance.expenses.category"),
      cell: (expense) => (
        <StatusBadge tone={categoryTones[expense.category] ?? "neutral"}>
          {t(`finance.expenses.category.${expense.category}`)}
        </StatusBadge>
      ),
    },
    {
      header: t("finance.expenses.amount"),
      align: "right",
      cell: (expense) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-negative tabular-nums">
          {formatCurrency(expense.amount, locale)}
        </span>
      ),
    },
    {
      header: t("common.method"),
      cell: (expense) => (
        <MethodCell method={expense.payment_method_code} />
      ),
    },
    {
      header: t("common.status"),
      cell: (expense) => (
        <StatusBadge tone={expense.status === "cancelled" ? "neutral" : "positive"}>
          {expense.status === "cancelled"
            ? t("finance.expenses.cancelled")
            : t("common.posted")}
        </StatusBadge>
      ),
    },
    {
      header: t("common.date"),
      cell: (expense) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDate(expense.expense_date, locale)}
        </span>
      ),
    },
  ];

  // The summary is the sum of the rows **on screen** — not the whole
  // table's total. The report's figures, over a stated window, live in
  // the reports section.
  const totalExpenses = rows.reduce(
    (sum, expense) => sum + Number(expense.amount),
    0,
  );
  const categoryCount = new Set(rows.map((item) => item.category)).size;

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("finance.expenses.title")}
        description={t("finance.expenses.subtitle")}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              {t("reports.export")}
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              {t("finance.expenses.add")}
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <SummaryCard
          label={t("finance.expenses.total")}
          value={formatCurrency(totalExpenses, locale)}
          valueTone="negative"
        />
        <SummaryCard label={t("finance.expenses.thisMonth")} value={rows.length} />
        <SummaryCard label={t("finance.expenses.categories")} value={categoryCount} />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("finance.expenses.searchPlaceholder")}
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("finance.expenses.category")}
          options={categoryOptions}
          value={category}
          onChange={(value) => {
            setCategory(value);
            setPage(1);
          }}
          className="sm:w-[170px]"
        />
      </Toolbar>

      <ResourceState
        loading={expenses.loading}
        error={expenses.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("finance.expenses.empty")}
        onRetry={expenses.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(expense) => expense.id}
          minWidth="min-w-[1080px]"
          emptyMessage={t("finance.expenses.empty")}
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

      <AddExpenseModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={expenses.reload}
      />
    </div>
  );
}
