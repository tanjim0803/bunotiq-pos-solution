"use client";

/**
 * The payments page.
 *
 * **A payment settles a sale.** The contract puts the endpoint at
 * `POST /sales/{id}/payments` (api-contracts §5.4) — there is no
 * free-standing payment document, because a payment is money received
 * *against something*. So this page lists the **sales** and their
 * payment state: what was owed, what was paid, and what is still due.
 *
 * **The payment status is the server's.** It is recomputed from the sum
 * of the sale's payments on every write, so the client never sends it
 * and never computes it.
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
import { RecordPaymentModal } from "@/components/finance/record-payment-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { listSales, type SaleListItem } from "@/lib/api/sales";
import { formatCurrency, formatDate } from "@/lib/format";

const pageSize = 10;

/** The tone a payment status's badge wears. */
const statusTones: Record<string, StatusTone> = {
  paid: "positive",
  partial: "warning",
  unpaid: "info",
  refunded: "neutral",
};

export default function PaymentsPage() {
  const { t, locale } = useMessages();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [addOpen, setAddOpen] = useState(false);

  const sales = useResource(
    () =>
      listSales({
        page,
        page_size: pageSize,
        payment_status: status === "all" ? undefined : status,
      }),
    [page, status],
  );

  const total = sales.data?.length ?? 0;

  const statusOptions = [
    { value: "all", label: t("common.all") },
    { value: "paid", label: t("finance.payments.status.completed") },
    { value: "unpaid", label: t("finance.payments.status.pending") },
    { value: "partial", label: t("finance.payments.status.partial") },
  ];

  const visible = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = sales.data ?? [];
    if (!term) return all;

    return all.filter((sale) =>
      [
        sale.sale_number,
        sale.customer_name ?? "",
      ].some((value) => value.toLowerCase().includes(term)),
    );
  }, [sales.data, query]);

  const columns: TableColumn<SaleListItem>[] = [
    {
      header: t("finance.payments.number"),
      cell: (sale) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
          {sale.sale_number}
        </span>
      ),
    },
    {
      header: t("finance.payments.customer"),
      cell: (sale) => (
        <span className="text-[13px] whitespace-nowrap text-body">
          {sale.customer_name ?? t("pos.walkingCustomer")}
        </span>
      ),
    },
    {
      header: t("finance.payments.amount"),
      align: "right",
      cell: (sale) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(sale.grand_total, locale)}
        </span>
      ),
    },
    {
      header: t("common.paid"),
      align: "right",
      cell: (sale) => (
        <span className="text-[13px] whitespace-nowrap text-body tabular-nums">
          {formatCurrency(sale.paid_amount, locale)}
        </span>
      ),
    },
    {
      header: t("common.due"),
      align: "right",
      cell: (sale) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-warning tabular-nums">
          {formatCurrency(sale.balance_due, locale)}
        </span>
      ),
    },
    {
      header: t("common.status"),
      align: "center",
      cell: (sale) => (
        <StatusBadge tone={statusTones[sale.payment_status] ?? "neutral"}>
          {t(`finance.payments.status.${sale.payment_status}`)}
        </StatusBadge>
      ),
    },
    {
      header: t("common.date"),
      cell: (sale) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDate(sale.created_at, locale)}
        </span>
      ),
    },
  ];

  const totalAmount = visible.reduce(
    (sum, sale) => sum + Number(sale.grand_total),
    0,
  );
  const paidCount = visible.filter(
    (sale) => sale.payment_status === "paid",
  ).length;
  const pendingCount = visible.filter(
    (sale) => sale.payment_status === "unpaid",
  ).length;
  const partialCount = visible.filter(
    (sale) => sale.payment_status === "partial",
  ).length;

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("finance.payments.title")}
        description={t("finance.payments.subtitle")}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              {t("reports.export")}
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              {t("finance.payments.record")}
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <SummaryCard
          label={t("finance.payments.total")}
          value={formatCurrency(totalAmount, locale)}
        />
        <SummaryCard
          label={t("finance.payments.status.completed")}
          value={paidCount}
          tone="positive"
          valueTone="positive"
        />
        <SummaryCard
          label={t("finance.payments.status.pending")}
          value={pendingCount}
          tone="info"
          valueTone="info"
        />
        <SummaryCard
          label={t("finance.payments.status.partial")}
          value={partialCount}
          tone="warning"
          valueTone="warning"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("finance.payments.searchPlaceholder")}
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("common.status")}
          options={statusOptions}
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          className="sm:w-[150px]"
        />
      </Toolbar>

      <ResourceState
        loading={sales.loading}
        error={sales.error}
        empty={visible.length === 0}
        hasRows={visible.length > 0}
        emptyMessage={t("finance.payments.empty")}
        onRetry={sales.reload}
      >
        <DataTable
          columns={columns}
          rows={visible}
          getRowKey={(sale) => sale.id}
          minWidth="min-w-[1040px]"
          emptyMessage={t("finance.payments.empty")}
          footer={
            <Pagination
              summary={`${page} / ${total} · ${total}`}
              page={page}
              totalPages={Math.max(1, total)}
              onPageChange={setPage}
            />
          }
        />
      </ResourceState>

      <RecordPaymentModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={sales.reload}
      />
    </div>
  );
}
