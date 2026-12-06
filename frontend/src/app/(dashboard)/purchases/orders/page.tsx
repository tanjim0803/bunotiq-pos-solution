"use client";

/**
 * The purchase-orders page.
 *
 * The lifecycle is:
 *
 * ```
 * draft ──submit──> pending_approval ──approve──> approved ──(GRN)──> in_transit
 *                                                            └─(all in)──> received
 * any of the first four ──cancel──> cancelled
 * ```
 *
 * **`in_transit` and `received` are derived**, never hand-set: the only
 * event that proves goods moved is a goods receipt being posted. So
 * this page never offers those two as an action — the server moves the
 * order there on its own.
 *
 * The actions on each row are the ones the server will accept. A
 * `draft` can be submitted; a `pending_approval` can be approved or
 * cancelled; an `approved` one can be cancelled. Anything else offers
 * nothing, because the server would reject it anyway.
 */

import { useMemo, useState } from "react";
import { Check, Plus, Send, X } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge } from "@/components/inventory/status-badge";
import { CustomerStat } from "@/components/customers/customer-stat";
import { purchaseOrderTones } from "@/components/purchases/status-tone";
import { CreatePurchaseOrderModal } from "@/components/purchases/create-purchase-order-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import {
  approvePurchaseOrder,
  cancelPurchaseOrder,
  listPurchaseOrders,
  submitPurchaseOrder,
  type PurchaseOrder,
} from "@/lib/api/purchasing";
import { formatCurrency, formatDate } from "@/lib/format";

export default function PurchaseOrdersPage() {
  const { t } = useMessages();
  const { busy, error: actionError, run } = useAction();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [addOpen, setAddOpen] = useState(false);

  const orders = useResource<PurchaseOrder[]>(
    () => listPurchaseOrders({ page_size: 100 }),
    [],
  );

  const all = useMemo(() => orders.data ?? [], [orders.data]);

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();

    return all.filter((order) => {
      const matchesStatus = status === "all" || order.status === status;
      if (!matchesStatus) return false;
      if (!term) return true;

      return (
        order.po_number.toLowerCase().includes(term) ||
        order.supplier_name.toLowerCase().includes(term)
      );
    });
  }, [all, query, status]);

  const draft = all.filter((order) => order.status === "draft");
  const pending = all.filter((order) => order.status === "pending_approval");
  const totalValue = all.reduce(
    (sum, order) => sum + Number(order.total_amount),
    0,
  );

  async function submit(order: PurchaseOrder) {
    await run(() => submitPurchaseOrder(order.id));
    orders.reload();
  }

  async function approve(order: PurchaseOrder) {
    await run(() => approvePurchaseOrder(order.id));
    orders.reload();
  }

  async function cancel(order: PurchaseOrder) {
    await run(() => cancelPurchaseOrder(order.id));
    orders.reload();
  }

  const columns: TableColumn<PurchaseOrder>[] = [
    {
      header: t("purchaseOrders.number"),
      cell: (order) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
          {order.po_number}
        </span>
      ),
    },
    {
      header: t("purchaseOrders.supplier"),
      cell: (order) => (
        <span className="text-[13px] whitespace-nowrap text-body">
          {order.supplier_name}
        </span>
      ),
    },
    {
      header: t("purchaseOrders.itemCount"),
      align: "center",
      cell: (order) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {order.item_count}
        </span>
      ),
    },
    {
      header: t("purchaseOrders.expectedDelivery"),
      cell: (order) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {order.expected_delivery_date
            ? formatDate(order.expected_delivery_date)
            : "—"}
        </span>
      ),
    },
    {
      header: t("purchaseOrders.total"),
      align: "right",
      cell: (order) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(order.total_amount)}
        </span>
      ),
    },
    {
      header: t("purchaseOrders.status"),
      align: "center",
      cell: (order) => (
        <StatusBadge tone={purchaseOrderTones[order.status] ?? "neutral"}>
          {t(`purchaseOrders.status.${order.status}`) || order.status}
        </StatusBadge>
      ),
    },
    {
      header: t("common.actions"),
      align: "right",
      cell: (order) => (
        <div className="flex items-center justify-end gap-1.5">
          {order.status === "draft" ? (
            <ActionButton
              variant="soft"
              size="sm"
              disabled={busy}
              onClick={() => void submit(order)}
            >
              <Send className="size-3.5" strokeWidth={2.1} />
              {t("purchaseOrders.submit")}
            </ActionButton>
          ) : null}

          {order.status === "pending_approval" ? (
            <ActionButton
              variant="primary"
              size="sm"
              disabled={busy}
              onClick={() => void approve(order)}
            >
              <Check className="size-3.5" strokeWidth={2.2} />
              {t("purchaseOrders.approve")}
            </ActionButton>
          ) : null}

          {order.status === "draft" ||
          order.status === "pending_approval" ||
          order.status === "approved" ? (
            <ActionButton
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() => void cancel(order)}
            >
              <X className="size-3.5" strokeWidth={2.1} />
              {t("purchaseOrders.cancel")}
            </ActionButton>
          ) : null}
        </div>
      ),
    },
  ];

  const statusOptions = [
    { value: "all", label: t("common.all") },
    { value: "draft", label: t("purchaseOrders.status.draft") },
    {
      value: "pending_approval",
      label: t("purchaseOrders.status.pending_approval"),
    },
    { value: "approved", label: t("purchaseOrders.status.approved") },
    { value: "in_transit", label: t("purchaseOrders.status.in_transit") },
    { value: "received", label: t("purchaseOrders.status.received") },
    { value: "cancelled", label: t("purchaseOrders.status.cancelled") },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("purchaseOrders.title")}
        description={t("purchaseOrders.subtitle")}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            {t("purchaseOrders.add")}
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <CustomerStat
          label={t("purchaseOrders.status.draft")}
          value={draft.length}
        />
        <CustomerStat
          label={t("purchaseOrders.status.pending_approval")}
          value={pending.length}
          tone="warning"
        />
        <CustomerStat
          label={t("purchaseOrders.total")}
          value={formatCurrency(totalValue)}
          tone="brand"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("purchaseOrders.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("purchaseOrders.status")}
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="sm:w-[190px]"
        />
      </Toolbar>

      {actionError ? (
        <p className="text-[12px] text-negative" role="alert">
          {actionError.message}
        </p>
      ) : null}

      <ResourceState
        loading={orders.loading}
        error={orders.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("purchaseOrders.empty")}
        onRetry={orders.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(order) => order.id}
          minWidth="min-w-[1040px]"
          emptyMessage={t("purchaseOrders.empty")}
        />
      </ResourceState>

      <CreatePurchaseOrderModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={orders.reload}
      />
    </div>
  );
}
