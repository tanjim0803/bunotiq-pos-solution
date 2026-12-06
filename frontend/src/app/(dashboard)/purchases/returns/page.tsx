"use client";

/**
 * The purchase-returns page.
 *
 * **The status vocabulary is the server's** — `pending`, `approved`,
 * `rejected`, `completed` — and the labels come from the message
 * catalogue. The sale-returns page uses the same four codes, so the
 * two pages cannot drift (defect #15).
 *
 * **Approving is the act that moves the goods.** A return does
 * nothing on its own: the restock and the credit are written together
 * when it is approved. A rejected return issues no credit and moves no
 * stock.
 */

import { useMemo, useState } from "react";
import { Check, Plus, X } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge } from "@/components/inventory/status-badge";
import { CustomerStat } from "@/components/customers/customer-stat";
import {
  purchaseReturnTones,
  reasonCodeTones,
} from "@/components/purchases/status-tone";
import { CreateReturnModal } from "@/components/purchases/create-return-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import {
  approvePurchaseReturn,
  listPurchaseReturns,
  rejectPurchaseReturn,
  type PurchaseReturn,
} from "@/lib/api/purchasing";
import { formatCurrency, formatDate } from "@/lib/format";

export default function PurchaseReturnsPage() {
  const { t } = useMessages();
  const { busy, error: actionError, run } = useAction();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [addOpen, setAddOpen] = useState(false);

  const returns = useResource<PurchaseReturn[]>(
    () => listPurchaseReturns({ page_size: 100 }),
    [],
  );

  const all = useMemo(() => returns.data ?? [], [returns.data]);

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();

    return all.filter((purchaseReturn) => {
      const matchesStatus =
        status === "all" || purchaseReturn.status === status;
      if (!matchesStatus) return false;
      if (!term) return true;

      return (
        purchaseReturn.return_number.toLowerCase().includes(term) ||
        purchaseReturn.supplier_name.toLowerCase().includes(term) ||
        (purchaseReturn.purchase_number ?? "")
          .toLowerCase()
          .includes(term)
      );
    });
  }, [all, query, status]);

  const pending = all.filter(
    (purchaseReturn) => purchaseReturn.status === "pending",
  );
  const completed = all.filter(
    (purchaseReturn) => purchaseReturn.status === "completed",
  );
  const creditedValue = completed.reduce(
    (sum, purchaseReturn) => sum + Number(purchaseReturn.total_amount),
    0,
  );

  async function approve(purchaseReturn: PurchaseReturn) {
    await run(() => approvePurchaseReturn(purchaseReturn.id));
    returns.reload();
  }

  async function reject(purchaseReturn: PurchaseReturn) {
    const reason = window.prompt(t("purchaseReturns.modal.rejectReason"));
    if (!reason) return;

    await run(() => rejectPurchaseReturn(purchaseReturn.id, reason.trim()));
    returns.reload();
  }

  const columns: TableColumn<PurchaseReturn>[] = [
    {
      header: t("purchaseReturns.number"),
      cell: (purchaseReturn) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
          {purchaseReturn.return_number}
        </span>
      ),
    },
    {
      header: t("purchaseReturns.purchase"),
      cell: (purchaseReturn) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {purchaseReturn.purchase_number ?? "—"}
        </span>
      ),
    },
    {
      header: t("purchaseReturns.supplier"),
      cell: (purchaseReturn) => (
        <span className="text-[13px] whitespace-nowrap text-body">
          {purchaseReturn.supplier_name}
        </span>
      ),
    },
    {
      header: t("purchaseReturns.reason"),
      align: "center",
      cell: (purchaseReturn) => (
        <StatusBadge
          tone={reasonCodeTones[purchaseReturn.reason_code] ?? "neutral"}
        >
          {t(`purchaseReturns.reason.${purchaseReturn.reason_code}`) ||
            purchaseReturn.reason_code}
        </StatusBadge>
      ),
    },
    {
      header: t("purchaseReturns.itemCount"),
      align: "center",
      cell: (purchaseReturn) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {purchaseReturn.item_count}
        </span>
      ),
    },
    {
      header: t("purchaseReturns.total"),
      align: "right",
      cell: (purchaseReturn) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(purchaseReturn.total_amount)}
        </span>
      ),
    },
    {
      header: t("purchaseReturns.status"),
      align: "center",
      cell: (purchaseReturn) => (
        <StatusBadge
          tone={purchaseReturnTones[purchaseReturn.status] ?? "neutral"}
        >
          {t(`purchaseReturns.status.${purchaseReturn.status}`) ||
            purchaseReturn.status}
        </StatusBadge>
      ),
    },
    {
      header: t("common.actions"),
      align: "right",
      cell: (purchaseReturn) =>
        purchaseReturn.status === "pending" ? (
          <div className="flex items-center justify-end gap-1.5">
            <ActionButton
              variant="primary"
              size="sm"
              disabled={busy}
              onClick={() => void approve(purchaseReturn)}
            >
              <Check className="size-3.5" strokeWidth={2.2} />
              {t("purchaseReturns.approve")}
            </ActionButton>
            <ActionButton
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() => void reject(purchaseReturn)}
            >
              <X className="size-3.5" strokeWidth={2.1} />
              {t("purchaseReturns.reject")}
            </ActionButton>
          </div>
        ) : (
          <span className="text-[12px] whitespace-nowrap text-faint">
            {purchaseReturn.credit_issued_at
              ? formatDate(purchaseReturn.credit_issued_at.slice(0, 10))
              : "—"}
          </span>
        ),
    },
  ];

  const statusOptions = [
    { value: "all", label: t("common.all") },
    { value: "pending", label: t("purchaseReturns.status.pending") },
    { value: "approved", label: t("purchaseReturns.status.approved") },
    { value: "rejected", label: t("purchaseReturns.status.rejected") },
    { value: "completed", label: t("purchaseReturns.status.completed") },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("purchaseReturns.title")}
        description={t("purchaseReturns.subtitle")}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            {t("purchaseReturns.add")}
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <CustomerStat
          label={t("purchaseReturns.status.pending")}
          value={pending.length}
          tone="warning"
        />
        <CustomerStat
          label={t("purchaseReturns.status.completed")}
          value={completed.length}
          tone="positive"
        />
        <CustomerStat
          label={t("purchaseReturns.total")}
          value={formatCurrency(creditedValue)}
          tone="brand"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("purchaseReturns.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("purchaseReturns.status")}
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="sm:w-[170px]"
        />
      </Toolbar>

      {actionError ? (
        <p className="text-[12px] text-negative" role="alert">
          {actionError.message}
        </p>
      ) : null}

      <ResourceState
        loading={returns.loading}
        error={returns.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("purchaseReturns.empty")}
        onRetry={returns.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(purchaseReturn) => purchaseReturn.id}
          minWidth="min-w-[1120px]"
          emptyMessage={t("purchaseReturns.empty")}
        />
      </ResourceState>

      <CreateReturnModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={returns.reload}
      />
    </div>
  );
}
