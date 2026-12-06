"use client";

/**
 * The purchases page.
 *
 * **Two independent axes, shown in two columns (F-45).** A purchase has
 * a *payment* status and a *goods-receipt* status, and they are not
 * the same axis: a purchase can be fully paid and half received, or
 * unpaid and fully received. Collapsing them into one "status" column
 * — which the old mock did, with one `status` and one `payment` — is
 * exactly the confusion F-45 exists to prevent. Here they are two
 * separate columns, each reading its own field.
 *
 * **No total is ever computed here.** The server recomputes the totals
 * at post time from the lines, and a client-sent total is ignored.
 */

import { useMemo, useState } from "react";
import { Plus } from "lucide-react";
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
  goodsReceiptStatusTones,
  paymentStatusTones,
  purchaseTones,
} from "@/components/purchases/status-tone";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { listPurchases, type Purchase } from "@/lib/api/purchasing";
import { formatCurrency, formatDate } from "@/lib/format";

export default function PurchasesPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");
  const [paymentStatus, setPaymentStatus] = useState("all");
  const [goodsReceiptStatus, setGoodsReceiptStatus] = useState("all");

  const purchases = useResource<Purchase[]>(
    () => listPurchases({ page_size: 100 }),
    [],
  );

  const all = useMemo(() => purchases.data ?? [], [purchases.data]);

  const rows = useMemo(() => {
    const term = query.trim().toLowerCase();

    return all.filter((purchase) => {
      const matchesPayment =
        paymentStatus === "all" || purchase.payment_status === paymentStatus;
      const matchesGoods =
        goodsReceiptStatus === "all" ||
        purchase.goods_receipt_status === goodsReceiptStatus;

      if (!matchesPayment || !matchesGoods) return false;
      if (!term) return true;

      return (
        purchase.purchase_number.toLowerCase().includes(term) ||
        purchase.supplier_name.toLowerCase().includes(term)
      );
    });
  }, [all, query, paymentStatus, goodsReceiptStatus]);

  const totalValue = all.reduce(
    (sum, purchase) => sum + Number(purchase.total_amount),
    0,
  );
  const totalDue = all.reduce(
    (sum, purchase) => sum + Number(purchase.balance_due),
    0,
  );
  const awaitingGoods = all.filter(
    (purchase) => purchase.goods_receipt_status !== "received",
  ).length;

  const columns: TableColumn<Purchase>[] = [
    {
      header: t("purchases.number"),
      cell: (purchase) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
          {purchase.purchase_number}
        </span>
      ),
    },
    {
      header: t("purchases.supplier"),
      cell: (purchase) => (
        <span className="text-[13px] whitespace-nowrap text-body">
          {purchase.supplier_name}
        </span>
      ),
    },
    {
      header: t("purchases.purchaseDate"),
      cell: (purchase) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDate(purchase.purchase_date)}
        </span>
      ),
    },
    {
      header: t("purchases.itemCount"),
      align: "center",
      cell: (purchase) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {purchase.item_count}
        </span>
      ),
    },
    {
      header: t("purchases.total"),
      align: "right",
      cell: (purchase) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(purchase.total_amount)}
        </span>
      ),
    },
    {
      // The **money** axis.
      header: t("purchases.paymentStatus"),
      align: "center",
      cell: (purchase) => (
        <StatusBadge
          tone={paymentStatusTones[purchase.payment_status] ?? "neutral"}
        >
          {t(`purchases.paymentStatus.${purchase.payment_status}`) ||
            purchase.payment_status}
        </StatusBadge>
      ),
    },
    {
      // The **goods** axis. Independent of the column to its left.
      header: t("purchases.goodsReceiptStatus"),
      align: "center",
      cell: (purchase) => (
        <StatusBadge
          tone={
            goodsReceiptStatusTones[purchase.goods_receipt_status] ?? "neutral"
          }
        >
          {t(`purchases.goodsReceiptStatus.${purchase.goods_receipt_status}`) ||
            purchase.goods_receipt_status}
        </StatusBadge>
      ),
    },
    {
      header: t("purchases.balanceDue"),
      align: "right",
      cell: (purchase) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(purchase.balance_due)}
        </span>
      ),
    },
    {
      header: t("purchases.status"),
      align: "center",
      cell: (purchase) => (
        <StatusBadge tone={purchaseTones[purchase.status] ?? "neutral"}>
          {t(`purchases.status.${purchase.status}`) || purchase.status}
        </StatusBadge>
      ),
    },
  ];

  const paymentOptions = [
    { value: "all", label: t("common.all") },
    { value: "unpaid", label: t("purchases.paymentStatus.unpaid") },
    { value: "partial", label: t("purchases.paymentStatus.partial") },
    { value: "paid", label: t("purchases.paymentStatus.paid") },
  ];

  const goodsOptions = [
    { value: "all", label: t("common.all") },
    { value: "pending", label: t("purchases.goodsReceiptStatus.pending") },
    { value: "partial", label: t("purchases.goodsReceiptStatus.partial") },
    { value: "received", label: t("purchases.goodsReceiptStatus.received") },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("purchases.title")}
        description={t("purchases.subtitle")}
        actions={
          <ActionButton variant="primary" disabled>
            <Plus className="size-4" strokeWidth={2.2} />
            {t("purchases.add")}
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <CustomerStat
          label={t("purchases.total")}
          value={formatCurrency(totalValue)}
          tone="brand"
        />
        <CustomerStat
          label={t("purchases.balanceDue")}
          value={formatCurrency(totalDue)}
          tone={totalDue > 0 ? "warning" : "neutral"}
        />
        <CustomerStat
          label={t("purchases.goodsReceiptStatus")}
          value={awaitingGoods}
          tone="info"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 lg:flex-row lg:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("purchases.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("purchases.paymentStatus")}
          options={paymentOptions}
          value={paymentStatus}
          onChange={setPaymentStatus}
          className="lg:w-[150px]"
        />
        <Select
          ariaLabel={t("purchases.goodsReceiptStatus")}
          options={goodsOptions}
          value={goodsReceiptStatus}
          onChange={setGoodsReceiptStatus}
          className="lg:w-[150px]"
        />
      </Toolbar>

      <ResourceState
        loading={purchases.loading}
        error={purchases.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("purchases.empty")}
        onRetry={purchases.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(purchase) => purchase.id}
          minWidth="min-w-[1160px]"
          emptyMessage={t("purchases.empty")}
        />
      </ResourceState>
    </div>
  );
}
