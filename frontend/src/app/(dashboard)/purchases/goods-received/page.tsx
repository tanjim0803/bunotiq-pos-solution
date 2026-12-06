"use client";

/**
 * The goods-received page.
 *
 * **Three distinct numbers, never conflated (defect #13).** A goods
 * receipt has its own `grn_number`, it may point at a **purchase order**
 * (`po_number`) and it may point at a **purchase** (`purchase_number`).
 * The old mock put a purchase number under a "PO #" header, which made
 * two different documents look like one. The three have separate
 * columns here, and each column reads its own field — a receipt with no
 * purchase order shows an em dash, not the purchase's number.
 *
 * Posting is the one action on this page. It is the only thing that
 * puts stock on the shelf: the batches, the stock levels and the stock
 * movements are written in one transaction or not at all.
 */

import { useMemo, useState } from "react";
import { Check, Clock, PackageCheck, Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge } from "@/components/inventory/status-badge";
import { IconStatCard } from "@/components/purchases/icon-stat-card";
import { goodsReceiptTones } from "@/components/purchases/status-tone";
import { CreateGrnModal } from "@/components/purchases/create-grn-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import {
  listGoodsReceipts,
  postGoodsReceipt,
  type GoodsReceipt,
} from "@/lib/api/purchasing";
import { formatCurrency, formatDate } from "@/lib/format";

export default function GoodsReceivedPage() {
  const { t } = useMessages();
  const { busy, error: actionError, run } = useAction();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [addOpen, setAddOpen] = useState(false);

  const receipts = useResource<GoodsReceipt[]>(
    () => listGoodsReceipts({ page_size: 100 }),
    [],
  );

  const all = useMemo(() => receipts.data ?? [], [receipts.data]);

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();

    return all.filter((receipt) => {
      const matchesStatus =
        status === "all" || receipt.status === status;
      if (!matchesStatus) return false;
      if (!term) return true;

      return (
        receipt.grn_number.toLowerCase().includes(term) ||
        (receipt.po_number ?? "").toLowerCase().includes(term) ||
        (receipt.purchase_number ?? "").toLowerCase().includes(term) ||
        receipt.supplier_name.toLowerCase().includes(term)
      );
    });
  }, [all, query, status]);

  const posted = all.filter((receipt) => receipt.status === "posted");
  const draft = all.filter((receipt) => receipt.status === "draft");
  const postedValue = posted.reduce(
    (sum, receipt) => sum + Number(receipt.total_amount),
    0,
  );

  async function post(receipt: GoodsReceipt) {
    await run(() => postGoodsReceipt(receipt.id));
    receipts.reload();
  }

  const columns: TableColumn<GoodsReceipt>[] = [
    {
      header: t("goodsReceipts.number"),
      cell: (receipt) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
          {receipt.grn_number}
        </span>
      ),
    },
    {
      // The **purchase order's** number. Never the purchase's.
      header: t("goodsReceipts.poNumber"),
      cell: (receipt) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {receipt.po_number ?? "—"}
        </span>
      ),
    },
    {
      // The **purchase's** number — a separate document from the PO
      // above, and a separate column from it (defect #13).
      header: t("goodsReceipts.purchaseNumber"),
      cell: (receipt) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {receipt.purchase_number ?? "—"}
        </span>
      ),
    },
    {
      header: t("goodsReceipts.supplier"),
      cell: (receipt) => (
        <span className="text-[13px] whitespace-nowrap text-body">
          {receipt.supplier_name}
        </span>
      ),
    },
    {
      header: t("goodsReceipts.itemCount"),
      align: "center",
      cell: (receipt) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {receipt.item_count}
        </span>
      ),
    },
    {
      header: t("goodsReceipts.total"),
      align: "right",
      cell: (receipt) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(receipt.total_amount)}
        </span>
      ),
    },
    {
      header: t("goodsReceipts.status"),
      align: "center",
      cell: (receipt) => (
        <StatusBadge tone={goodsReceiptTones[receipt.status] ?? "neutral"}>
          {t(`goodsReceipts.status.${receipt.status}`) || receipt.status}
        </StatusBadge>
      ),
    },
    {
      header: t("goodsReceipts.receiptDate"),
      cell: (receipt) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDate(receipt.receipt_date)}
        </span>
      ),
    },
    {
      header: t("common.actions"),
      align: "right",
      cell: (receipt) =>
        receipt.status === "draft" ? (
          <ActionButton
            variant="soft"
            size="sm"
            disabled={busy}
            onClick={() => void post(receipt)}
          >
            <PackageCheck className="size-3.5" strokeWidth={2.1} />
            {t("goodsReceipts.post")}
          </ActionButton>
        ) : (
          <span className="text-[12px] text-faint">
            {receipt.posted_at
              ? formatDate(receipt.posted_at.slice(0, 10))
              : "—"}
          </span>
        ),
    },
  ];

  const statusOptions = [
    { value: "all", label: t("common.all") },
    { value: "draft", label: t("goodsReceipts.status.draft") },
    { value: "posted", label: t("goodsReceipts.status.posted") },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("goodsReceipts.title")}
        description={t("goodsReceipts.subtitle")}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            {t("goodsReceipts.add")}
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <IconStatCard
          label={t("goodsReceipts.status.posted")}
          value={posted.length}
          icon={Check}
          tone="positive"
          active={status === "posted"}
          onClick={() => setStatus(status === "posted" ? "all" : "posted")}
        />
        <IconStatCard
          label={t("goodsReceipts.status.draft")}
          value={draft.length}
          icon={Clock}
          tone="warning"
          active={status === "draft"}
          onClick={() => setStatus(status === "draft" ? "all" : "draft")}
        />
        <IconStatCard
          label={t("goodsReceipts.total")}
          value={formatCurrency(postedValue)}
          icon={PackageCheck}
          tone="info"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("goodsReceipts.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("goodsReceipts.status")}
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="sm:w-[160px]"
        />
      </Toolbar>

      {actionError ? (
        <p className="text-[12px] text-negative" role="alert">
          {actionError.message}
        </p>
      ) : null}

      <ResourceState
        loading={receipts.loading}
        error={receipts.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("goodsReceipts.empty")}
        onRetry={receipts.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(receipt) => receipt.id}
          minWidth="min-w-[1160px]"
          emptyMessage={t("goodsReceipts.empty")}
        />
      </ResourceState>

      <CreateGrnModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={receipts.reload}
      />
    </div>
  );
}
