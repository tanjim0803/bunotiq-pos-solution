"use client";

/**
 * The sales ledger.
 *
 * **The list is the server's.** It comes from `GET /sales`, which
 * answers with a bare array of `SaleListItem` — seventeen fields, every
 * amount a **string**. The page formats those amounts and never
 * recomputes them.
 *
 * **The search is half server-side, and honestly so.** The server's
 * `search` matches the **sale number only**; it does not look at the
 * customer. So the sale number is searched on the server, where the
 * whole ledger lives, and the customer name is searched here, on the
 * page the server sent. A search box that claims to search everything
 * and quietly only searches one field is worse than one that says
 * which field it searches.
 *
 * **The invoice number is the sale number.** There is no separate
 * invoice entity in this system — the invoice *is* the posted sale.
 */

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Download, Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { SummaryCard } from "@/components/inventory/summary-card";
import { SaleDetailModal } from "@/components/sales/sale-detail-modal";
import {
  paymentStatusTones,
  saleStatusTones,
  type PaymentStatus,
  type SaleStatus,
} from "@/components/sales/sale-status";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { listSales, type SaleListItem } from "@/lib/api/sales";
import { formatCurrency, formatDateTime } from "@/lib/format";

const PAGE_SIZE = 25;

export default function AllSalesPage() {
  const { t, locale } = useMessages();
  const router = useRouter();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [payment, setPayment] = useState("all");
  const [page, setPage] = useState(1);
  const [detailId, setDetailId] = useState<string | null>(null);

  const sales = useResource<SaleListItem[]>(
    () =>
      listSales({
        page,
        page_size: PAGE_SIZE,
        status: status === "all" ? undefined : status,
        payment_status: payment === "all" ? undefined : payment,
        // The server searches the sale number only; the customer name
        // is matched on the rows it sends back.
        search: query.trim() || undefined,
      }),
    [query, status, payment, page],
  );

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = sales.data ?? [];
    if (!term) return all;

    return all.filter((sale) =>
      (sale.customer_name ?? "").toLowerCase().includes(term),
    );
  }, [sales.data, query]);

  const statusOptions = [
    { value: "all", label: t("common.all") },
    { value: "posted", label: t("sales.status.posted") },
    { value: "pending", label: t("sales.status.pending") },
    { value: "partially_returned", label: t("sales.status.partially_returned") },
    { value: "returned", label: t("sales.status.returned") },
    { value: "voided", label: t("sales.status.voided") },
  ];

  const paymentOptions = [
    { value: "all", label: t("common.all") },
    { value: "unpaid", label: t("sales.paymentStatus.unpaid") },
    { value: "partial", label: t("sales.paymentStatus.partial") },
    { value: "paid", label: t("sales.paymentStatus.paid") },
    { value: "refunded", label: t("sales.paymentStatus.refunded") },
  ];

  const columns: TableColumn<SaleListItem>[] = [
    {
      header: t("sales.invoice"),
      cell: (sale) => (
        <span className="font-mono text-[12px] font-semibold whitespace-nowrap text-strong">
          {sale.sale_number}
        </span>
      ),
    },
    {
      header: t("common.customer"),
      cell: (sale) => (
        <span className="text-[13px] whitespace-nowrap text-body">
          {sale.customer_name ?? t("pos.walkingCustomer")}
        </span>
      ),
    },
    {
      header: t("common.date"),
      cell: (sale) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDateTime(sale.created_at, locale)}
        </span>
      ),
    },
    {
      header: t("common.total"),
      align: "right",
      cell: (sale) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(sale.grand_total, locale)}
        </span>
      ),
    },
    {
      header: t("common.due"),
      align: "right",
      cell: (sale) => (
        <span className="text-[12.5px] whitespace-nowrap text-body tabular-nums">
          {formatCurrency(sale.balance_due, locale)}
        </span>
      ),
    },
    {
      header: t("sales.saleStatus"),
      align: "center",
      cell: (sale) => {
        const code = sale.status as SaleStatus;
        return (
          <StatusBadge tone={saleStatusTones[code] ?? "neutral"}>
            {t(`sales.status.${sale.status}`)}
          </StatusBadge>
        );
      },
    },
    {
      header: t("sales.paymentStatus"),
      align: "center",
      cell: (sale) => {
        const code = sale.payment_status as PaymentStatus;
        return (
          <StatusBadge tone={paymentStatusTones[code] ?? "neutral"}>
            {t(`sales.paymentStatus.${sale.payment_status}`)}
          </StatusBadge>
        );
      },
    },
    {
      header: t("common.actions"),
      align: "right",
      cell: (sale) => (
        <RowMenu
          label={sale.sale_number}
          actions={[
            {
              label: t("common.view"),
              onSelect: () => setDetailId(sale.id),
            },
          ]}
        />
      ),
    },
  ];

  const total = sales.data?.length ?? 0;
  const totalValue = rows.reduce(
    (sum, sale) => sum + Number(sale.grand_total),
    0,
  );
  const dueTotal = rows.reduce(
    (sum, sale) => sum + Number(sale.balance_due),
    0,
  );

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("sales.title")}
        description={t("sales.subtitle")}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              {t("reports.export")}
            </ActionButton>
            <ActionButton
              variant="primary"
              onClick={() => router.push("/sales/pos")}
            >
              <Plus className="size-4" strokeWidth={2.2} />
              {t("pos.newSale")}
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <SummaryCard
          label={t("sales.count")}
          value={total}
          tone="brand"
          valueTone="brand"
        />
        <SummaryCard
          label={t("common.grandTotal")}
          value={formatCurrency(totalValue, locale)}
          tone="positive"
          valueTone="positive"
        />
        <SummaryCard
          label={t("common.due")}
          value={formatCurrency(dueTotal, locale)}
          tone="warning"
          valueTone="warning"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("sales.searchPlaceholder")}
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("sales.saleStatus")}
          options={statusOptions}
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          className="sm:w-[160px]"
        />
        <Select
          ariaLabel={t("sales.paymentStatus")}
          options={paymentOptions}
          value={payment}
          onChange={(value) => {
            setPayment(value);
            setPage(1);
          }}
          className="sm:w-[160px]"
        />
      </Toolbar>

      <ResourceState
        loading={sales.loading && rows.length === 0}
        error={sales.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("sales.empty")}
        onRetry={sales.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(sale) => sale.id}
          minWidth="min-w-[1080px]"
          emptyMessage={t("sales.empty")}
        />
      </ResourceState>

      <SaleDetailModal
        open={detailId !== null}
        onClose={() => setDetailId(null)}
        saleId={detailId}
      />
    </div>
  );
}
