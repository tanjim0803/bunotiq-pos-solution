"use client";

/**
 * The income page.
 *
 * The list comes from `GET /income`. The **source filter is the
 * server's** — the source is a closed vocabulary (`sales`, `services`,
 * `refunds`, `other`), and the server groups and filters on exactly the
 * values the report can group by.
 *
 * **"Other" is Refunds + Other.** The Income report (F-67) rolls the
 * two together, because a refund and a commission are both money that
 * came in without a sale behind it. The summary card here shows the
 * same roll-up, so the page and the report agree.
 */

import { useMemo, useState } from "react";
import {
  Briefcase,
  DollarSign,
  Download,
  FileText,
  TrendingUp,
} from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { Pagination } from "@/components/inventory/pagination";
import { FinanceStatCard } from "@/components/finance/stat-card";
import { MethodCell } from "@/components/finance/method-cell";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  INCOME_SOURCES,
  listIncome,
  type IncomeEntry,
  type IncomeSource,
} from "@/lib/api/finance";
import { formatCurrency, formatDate } from "@/lib/format";

const pageSize = 10;

/** The tone a source's badge wears. */
const sourceTones: Record<IncomeSource, StatusTone> = {
  sales: "positive",
  services: "info",
  refunds: "warning",
  other: "brand",
};

export default function IncomePage() {
  const { t, locale } = useMessages();

  const [query, setQuery] = useState("");
  const [source, setSource] = useState("all");
  const [page, setPage] = useState(1);

  const income = useResource(
    () =>
      listIncome({
        page,
        page_size: pageSize,
        source: source === "all" ? undefined : (source as IncomeSource),
        search: query.trim() || undefined,
      }),
    [page, source, query],
  );

  const rows = income.data?.data ?? [];
  const total = income.data?.meta.total ?? 0;
  const totalPages = income.data?.meta.total_pages ?? 1;

  const sourceOptions = useMemo(
    () => [
      { value: "all", label: t("common.all") },
      ...INCOME_SOURCES.map((value) => ({
        value,
        label: t(`finance.income.source.${value}`),
      })),
    ],
    [t],
  );

  const columns: TableColumn<IncomeEntry>[] = [
    {
      header: t("finance.income.number"),
      cell: (item) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
          {item.income_number}
        </span>
      ),
    },
    {
      header: t("finance.expenses.description"),
      cell: (item) => (
        <div className="min-w-0">
          <p className="text-[13px] font-medium whitespace-nowrap text-strong">
            {item.description}
          </p>
          {item.reference_type ? (
            <p className="mt-0.5 text-[11.5px] whitespace-nowrap text-faint">
              {item.reference_type}
            </p>
          ) : null}
        </div>
      ),
    },
    {
      header: t("finance.income.source"),
      cell: (item) => (
        <StatusBadge tone={sourceTones[item.source] ?? "neutral"}>
          {t(`finance.income.source.${item.source}`)}
        </StatusBadge>
      ),
    },
    {
      header: t("finance.payments.amount"),
      align: "right",
      cell: (item) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-positive tabular-nums">
          {formatCurrency(item.amount, locale)}
        </span>
      ),
    },
    {
      header: t("common.method"),
      cell: (item) => <MethodCell method={item.payment_method_code} />,
    },
    {
      header: t("common.date"),
      cell: (item) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDate(item.income_date, locale)}
        </span>
      ),
    },
  ];

  const sumBy = (predicate: (item: IncomeEntry) => boolean) =>
    rows.filter(predicate).reduce((sum, item) => sum + Number(item.amount), 0);

  const totalIncome = sumBy(() => true);
  const salesIncome = sumBy((item) => item.source === "sales");
  const servicesIncome = sumBy((item) => item.source === "services");
  // "Other" is Refunds + Other (F-67) — the same roll-up the report uses.
  const otherIncome = sumBy(
    (item) => item.source === "refunds" || item.source === "other",
  );

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("finance.income.title")}
        description={t("finance.income.subtitle")}
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            {t("reports.export")}
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <FinanceStatCard
          label={t("finance.income.total")}
          value={formatCurrency(totalIncome, locale)}
          icon={DollarSign}
          tone="green"
          valueClassName="text-positive"
        />
        <FinanceStatCard
          label={t("finance.income.source.sales")}
          value={formatCurrency(salesIncome, locale)}
          icon={FileText}
          tone="blue"
        />
        <FinanceStatCard
          label={t("finance.income.source.services")}
          value={formatCurrency(servicesIncome, locale)}
          icon={Briefcase}
          tone="brand"
        />
        <FinanceStatCard
          label={t("finance.income.source.other")}
          value={formatCurrency(otherIncome, locale)}
          icon={TrendingUp}
          tone="amber"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("finance.income.searchPlaceholder")}
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("finance.income.source")}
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
        loading={income.loading}
        error={income.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("finance.income.empty")}
        onRetry={income.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(item) => item.id}
          minWidth="min-w-[1000px]"
          emptyMessage={t("finance.income.empty")}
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
