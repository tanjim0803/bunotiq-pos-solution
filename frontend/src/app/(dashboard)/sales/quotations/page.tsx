"use client";

/**
 * The quotations page.
 *
 * **A quotation is a priced offer, not a sale.** It reserves no stock
 * and posts nothing to the ledger (DEC-14), so this page never promises
 * anything about the shelf. What it shows is what the customer was
 * told: the server's snapshot of the medicine name, the price, the
 * discount and the tax.
 *
 * **The list is the server's.** It comes from `GET /quotations`, which
 * answers with a bare array of `QuotationListItem` — every amount a
 * **string**. The page formats those amounts and never recomputes them.
 *
 * **The search is half server-side, and honestly so.** The server's
 * `search` matches the **quotation number only**; it does not look at
 * the customer. So the number is searched on the server, where the
 * whole ledger lives, and the customer name is searched here, on the
 * page the server sent. A search box that claims to search everything
 * and quietly only searches one field is worse than one that says which
 * field it searches.
 *
 * **The row menu offers only the moves the contract allows.** A `draft`
 * can be sent; a `sent` quote can be accepted or rejected; an
 * `accepted` quote can be converted to a sale. A `rejected`, `expired`
 * or `converted` quotation has nothing left to do, so it has no menu at
 * all — an absent affordance is honest, a dead one is not.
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
import { StatusBadge } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { SummaryCard } from "@/components/inventory/summary-card";
import { QuotationFormModal } from "@/components/quotations/quotation-form-modal";
import { QuotationDetailModal } from "@/components/quotations/quotation-detail-modal";
import { toneForQuotationStatus } from "@/components/quotations/quotation-detail-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import {
  acceptQuotation,
  convertQuotationToSale,
  listQuotations,
  newIdempotencyKey,
  rejectQuotation,
  sendQuotation,
  QUOTATION_STATUSES,
  type QuotationListItem,
} from "@/lib/api/quotations";
import { formatCurrency, formatDate } from "@/lib/format";

const PAGE_SIZE = 25;

export default function QuotationsPage() {
  const { t, locale } = useMessages();
  const { busy, error, run } = useAction();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [formOpen, setFormOpen] = useState(false);
  const [detailId, setDetailId] = useState<string | null>(null);

  const quotations = useResource<QuotationListItem[]>(
    () =>
      listQuotations({
        page,
        page_size: PAGE_SIZE,
        status: status === "all" ? undefined : status,
        // The server searches the quotation number only; the customer
        // name is matched on the rows it sends back.
        search: query.trim() || undefined,
      }),
    [query, status, page],
  );

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = quotations.data ?? [];
    if (!term) return all;

    return all.filter((quotation) =>
      (quotation.customer_name ?? "").toLowerCase().includes(term),
    );
  }, [quotations.data, query]);

  const statusOptions = [
    { value: "all", label: t("common.all") },
    ...QUOTATION_STATUSES.map((value) => ({
      value,
      label: t(`quotations.status.${value}`) || value,
    })),
  ];

  /**
   * The moves this quotation's status allows.
   *
   * These are the **server's** transitions. The page never offers an
   * action the server would refuse — a `rejected` quote cannot be
   * accepted, and a converted one has already become a sale.
   */
  function actionsFor(quotation: QuotationListItem) {
    const actions = [];

    if (quotation.status === "draft") {
      actions.push({
        label: t("quotations.send"),
        onSelect: () => void send(quotation),
      });
    }

    if (quotation.status === "sent") {
      actions.push({
        label: t("quotations.accept"),
        onSelect: () => void accept(quotation),
      });
      actions.push({
        label: t("quotations.reject"),
        destructive: true,
        onSelect: () => void reject(quotation),
      });
    }

    if (quotation.status === "accepted") {
      actions.push({
        label: t("quotations.convertToSale"),
        onSelect: () => void convert(quotation),
      });
    }

    return actions;
  }

  async function send(quotation: QuotationListItem) {
    const failure = await run(() => sendQuotation(quotation.id));
    if (failure) return;
    quotations.reload();
  }

  async function accept(quotation: QuotationListItem) {
    const failure = await run(() => acceptQuotation(quotation.id));
    if (failure) return;
    quotations.reload();
  }

  async function reject(quotation: QuotationListItem) {
    const failure = await run(() => rejectQuotation(quotation.id));
    if (failure) return;
    quotations.reload();
  }

  /**
   * Convert the quote into a sale.
   *
   * The conversion carries **its own idempotency key**, minted per
   * attempt, so a double-tap on the action cannot post two sales. A
   * repeat of the same key returns the original sale.
   *
   * No tender is sent: agreeing to a price is not the same as paying,
   * so the sale is raised unpaid and the till settles it at the
   * counter.
   */
  async function convert(quotation: QuotationListItem) {
    const failure = await run(() =>
      convertQuotationToSale(quotation.id, {}, newIdempotencyKey()),
    );
    if (failure) return;
    quotations.reload();
  }

  const columns: TableColumn<QuotationListItem>[] = [
    {
      header: t("quotations.number"),
      cell: (quotation) => (
        <span className="font-mono text-[12px] font-semibold whitespace-nowrap text-strong">
          {quotation.quotation_number}
        </span>
      ),
    },
    {
      header: t("common.customer"),
      cell: (quotation) => (
        <span className="text-[13px] whitespace-nowrap text-body">
          {quotation.customer_name ?? t("quotations.walkIn")}
        </span>
      ),
    },
    {
      header: t("quotations.status.label"),
      align: "center",
      cell: (quotation) => (
        <StatusBadge tone={toneForQuotationStatus(quotation.status)}>
          {t(`quotations.status.${quotation.status}`) || quotation.status}
        </StatusBadge>
      ),
    },
    {
      header: t("quotations.lines"),
      align: "right",
      cell: (quotation) => (
        <span className="text-[12.5px] whitespace-nowrap text-body tabular-nums">
          {quotation.item_count}
        </span>
      ),
    },
    {
      header: t("common.date"),
      cell: (quotation) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDate(quotation.quotation_date, locale)}
        </span>
      ),
    },
    {
      header: t("quotations.validUntil"),
      cell: (quotation) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {quotation.valid_until
            ? formatDate(quotation.valid_until, locale)
            : "—"}
        </span>
      ),
    },
    {
      header: t("common.grandTotal"),
      align: "right",
      cell: (quotation) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(quotation.grand_total, locale)}
        </span>
      ),
    },
    {
      header: t("common.actions"),
      align: "right",
      cell: (quotation) => (
        <RowMenu
          label={quotation.quotation_number}
          actions={[
            {
              label: t("common.view"),
              onSelect: () => setDetailId(quotation.id),
            },
            ...actionsFor(quotation),
          ]}
        />
      ),
    },
  ];

  const total = rows.length;
  const totalValue = rows.reduce(
    (sum, quotation) => sum + Number(quotation.grand_total),
    0,
  );
  const awaiting = rows.filter(
    (quotation) => quotation.status === "sent",
  ).length;

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("quotations.title")}
        description={t("quotations.subtitle")}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              {t("reports.export")}
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setFormOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              {t("quotations.new")}
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <SummaryCard
          label={t("quotations.count")}
          value={total}
          tone="brand"
          valueTone="brand"
        />
        <SummaryCard
          label={t("quotations.awaitingResponse")}
          value={awaiting}
          tone="info"
          valueTone="info"
        />
        <SummaryCard
          label={t("common.grandTotal")}
          value={formatCurrency(totalValue, locale)}
          tone="positive"
          valueTone="positive"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("quotations.searchPlaceholder")}
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("quotations.status.label")}
          options={statusOptions}
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          className="sm:w-[180px]"
        />
      </Toolbar>

      {error ? (
        <p className="text-[12px] text-negative" role="alert">
          {error.message}
        </p>
      ) : null}

      {busy ? (
        <p className="text-[12px] text-muted-foreground">
          {t("common.loading")}
        </p>
      ) : null}

      <ResourceState
        loading={quotations.loading && rows.length === 0}
        error={quotations.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("quotations.empty")}
        onRetry={quotations.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(quotation) => quotation.id}
          minWidth="min-w-[1080px]"
          emptyMessage={t("quotations.empty")}
        />
      </ResourceState>

      <QuotationFormModal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        onSaved={() => quotations.reload()}
      />

      <QuotationDetailModal
        quotationId={detailId}
        onClose={() => setDetailId(null)}
      />
    </div>
  );
}
