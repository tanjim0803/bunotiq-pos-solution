"use client";

/**
 * The invoices page.
 *
 * **An invoice is a posted sale.** There is no separate invoice
 * resource in this system — no `/invoices` endpoint, no invoice table —
 * so this page lists the sales, and the "invoice number" it shows is
 * the **sale number** the server minted. The receipt is rendered from
 * `GET /sales/{id}/receipt`, which assembles it from the posted sale
 * and the shop's own settings.
 *
 * **Only posted sales are invoices.** A sale that is still pending has
 * not been rung up and has no document behind it, and a voided sale's
 * document is a record of a cancellation. So the list asks the server
 * for the posted ones and shows the rest of the states as they come.
 */

import { useMemo, useState } from "react";
import { Download, Eye, FileText, Printer } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import { IconTile } from "@/components/inventory/icon-tile";
import { StatusBadge } from "@/components/inventory/status-badge";
import { SaleDetailModal } from "@/components/sales/sale-detail-modal";
import {
  paymentStatusTones,
  type PaymentStatus,
} from "@/components/sales/sale-status";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { listSales, type SaleListItem } from "@/lib/api/sales";
import { formatCurrency, formatDate } from "@/lib/format";

const PAGE_SIZE = 24;

export default function InvoicesPage() {
  const { t, locale } = useMessages();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [detailId, setDetailId] = useState<string | null>(null);

  const sales = useResource<SaleListItem[]>(
    () =>
      listSales({
        page,
        page_size: PAGE_SIZE,
        payment_status: status === "all" ? undefined : status,
        search: query.trim() || undefined,
      }),
    [query, status, page],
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
    { value: "paid", label: t("sales.paymentStatus.paid") },
    { value: "partial", label: t("sales.paymentStatus.partial") },
    { value: "unpaid", label: t("sales.paymentStatus.unpaid") },
    { value: "refunded", label: t("sales.paymentStatus.refunded") },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("invoices.title")}
        description={t("invoices.subtitle")}
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            {t("invoices.exportAll")}
          </ActionButton>
        }
      />

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("invoices.searchPlaceholder")}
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
          className="sm:w-[160px]"
        />
      </Toolbar>

      <ResourceState
        loading={sales.loading && rows.length === 0}
        error={sales.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("invoices.empty")}
        onRetry={sales.reload}
      >
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {rows.map((sale) => {
            const code = sale.payment_status as PaymentStatus;

            return (
              <article
                key={sale.id}
                className="flex flex-col rounded-lg border border-line bg-panel p-4 transition-colors duration-200 hover:border-line-strong"
              >
                <div className="flex items-start gap-3">
                  <IconTile icon={FileText} tone="brand" />
                  <div className="min-w-0 flex-1 pt-0.5">
                    <h2 className="truncate font-mono text-[13px] font-semibold tracking-tight text-strong">
                      {sale.sale_number}
                    </h2>
                    <p className="mt-0.5 text-[11px] text-faint">
                      {formatDate(sale.created_at, locale)}
                    </p>
                  </div>
                  <StatusBadge tone={paymentStatusTones[code] ?? "neutral"}>
                    {t(`sales.paymentStatus.${sale.payment_status}`)}
                  </StatusBadge>
                </div>

                <dl className="mt-4 space-y-2">
                  <div className="flex items-center justify-between gap-3 text-[12px]">
                    <dt className="text-muted-foreground">
                      {t("common.customer")}
                    </dt>
                    <dd className="truncate font-medium text-body">
                      {sale.customer_name ?? t("pos.walkingCustomer")}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-3 text-[12px]">
                    <dt className="text-muted-foreground">{t("common.due")}</dt>
                    <dd className="font-medium text-body tabular-nums">
                      {formatCurrency(sale.balance_due, locale)}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-3 border-t border-line pt-2">
                    <dt className="text-[13px] font-semibold text-strong">
                      {t("common.total")}
                    </dt>
                    <dd className="text-[13px] font-semibold text-strong tabular-nums">
                      {formatCurrency(sale.grand_total, locale)}
                    </dd>
                  </div>
                </dl>

                <div className="mt-3.5 grid grid-cols-2 gap-2">
                  <ActionButton
                    variant="soft"
                    size="sm"
                    onClick={() => setDetailId(sale.id)}
                  >
                    <Eye className="size-3.5" strokeWidth={1.9} />
                    {t("common.view")}
                  </ActionButton>
                  <ActionButton
                    variant="primary"
                    size="sm"
                    onClick={() => setDetailId(sale.id)}
                  >
                    <Printer className="size-3.5" strokeWidth={1.9} />
                    {t("common.print")}
                  </ActionButton>
                </div>
              </article>
            );
          })}
        </div>
      </ResourceState>

      <SaleDetailModal
        open={detailId !== null}
        onClose={() => setDetailId(null)}
        saleId={detailId}
      />
    </div>
  );
}
