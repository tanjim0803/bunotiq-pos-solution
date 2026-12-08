"use client";

/**
 * The sale's detail — the invoice as the customer gets it.
 *
 * **The figures are the server's.** The receipt payload comes from
 * `GET /sales/{id}/receipt`, which assembles it from the posted sale,
 * the business settings and the line snapshots. The client renders it
 * and never recomputes a total: a receipt that disagrees with the
 * ledger is a receipt the shop cannot defend.
 *
 * **A reprint is a reprint.** The receipt endpoint marks a second
 * printing as one, and this screen shows that mark. The shop has to be
 * able to tell the difference between a receipt a customer has and a
 * receipt somebody printed twice.
 */

import { useState } from "react";
import { Printer } from "lucide-react";
import { Modal } from "@/components/inventory/modal";
import { ActionButton } from "@/components/ui/action-button";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { getSaleReceipt, type SaleReceipt } from "@/lib/api/sales";
import {
  formatCurrency,
  formatDateTime,
  formatDiscountPercent,
  formatQuantity,
} from "@/lib/format";

type SaleDetailModalProps = {
  open: boolean;
  onClose: () => void;
  /** The sale to show. `null` means "nothing to show". */
  saleId: string | null;
  /** Called after the receipt is printed, so the list can reload. */
  onPrinted?: () => void;
};

export function SaleDetailModal({
  open,
  onClose,
  saleId,
  onPrinted,
}: SaleDetailModalProps) {
  const { t, locale } = useMessages();

  // The receipt is fetched when the dialog opens and the sale changes.
  // It is **not** fetched when the dialog is closed: there is nothing
  // to show, and the endpoint needs `sales.view` to answer.
  const receipt = useResource<SaleReceipt>(
    () =>
      saleId
        ? getSaleReceipt(saleId).then((body) => body.data)
        : Promise.reject(new Error("No sale is selected.")),
    [saleId, open],
  );

  const [printing, setPrinting] = useState(false);

  function print() {
    setPrinting(true);
    try {
      window.print();
      onPrinted?.();
    } finally {
      setPrinting(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("sales.detail.title")}
      size="lg"
      showSubmit={false}
      cancelLabel={t("common.close")}
    >
      <ResourceState
        loading={receipt.loading}
        error={receipt.error}
        empty={receipt.data === null}
        hasRows={receipt.data !== null}
        emptyMessage={t("sales.detail.empty")}
        onRetry={receipt.reload}
      >
        {receipt.data ? (
          <ReceiptBody receipt={receipt.data} locale={locale} />
        ) : null}
      </ResourceState>

      <div className="mt-6 flex items-center justify-end gap-2.5 border-t border-line-soft pt-4">
        <ActionButton variant="outline" onClick={onClose}>
          {t("common.close")}
        </ActionButton>
        <ActionButton
          variant="primary"
          onClick={print}
          disabled={printing || receipt.data === null}
        >
          <Printer className="size-3.5" strokeWidth={1.9} />
          {t("common.print")}
        </ActionButton>
      </div>
    </Modal>
  );
}

/** The receipt itself. */
function ReceiptBody({
  receipt,
  locale,
}: {
  receipt: SaleReceipt;
  locale: "en" | "bn";
}) {
  const { t } = useMessages();

  return (
    <div className="space-y-5">
      {receipt.is_reprint ? (
        <p className="rounded-md border border-warning/25 bg-warning/10 px-3 py-2 text-[12px] font-medium text-warning">
          {t("sales.detail.reprint")}
        </p>
      ) : null}

      <header className="rounded-md border border-line bg-surface-soft px-4 py-3.5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="text-[15px] font-semibold tracking-tight text-strong">
              {receipt.shop.name}
            </h3>
            {receipt.shop.address ? (
              <p className="mt-0.5 text-[11.5px] text-faint">
                {receipt.shop.address}
              </p>
            ) : null}
            {receipt.shop.phone ? (
              <p className="text-[11.5px] text-faint">{receipt.shop.phone}</p>
            ) : null}
          </div>

          <div className="text-right">
            <p className="text-[11px] text-faint">{t("pos.receiptNumber")}</p>
            <p className="font-mono text-[13px] font-semibold text-strong">
              {receipt.sale_number}
            </p>
            {receipt.posted_at ? (
              <p className="mt-0.5 text-[11px] text-faint">
                {formatDateTime(receipt.posted_at, locale)}
              </p>
            ) : null}
          </div>
        </div>

        <dl className="mt-3.5 grid grid-cols-2 gap-x-4 gap-y-1.5 border-t border-line pt-3 text-[11.5px]">
          <div className="flex gap-2">
            <dt className="text-muted-foreground">{t("common.customer")}</dt>
            <dd className="font-medium text-body">
              {receipt.customer_name ?? t("pos.walkingCustomer")}
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="text-muted-foreground">{t("common.location")}</dt>
            <dd className="font-medium text-body">{receipt.location_name}</dd>
          </div>
        </dl>
      </header>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[520px] border-collapse text-left">
          <thead>
            <tr className="border-b border-line">
              <th className="pb-2 text-[11px] font-medium text-faint">
                {t("sales.detail.item")}
              </th>
              <th className="pb-2 text-right text-[11px] font-medium text-faint">
                {t("common.quantity")}
              </th>
              <th className="pb-2 text-right text-[11px] font-medium text-faint">
                {t("common.price")}
              </th>
              <th className="pb-2 text-right text-[11px] font-medium text-faint">
                {t("common.total")}
              </th>
            </tr>
          </thead>
          <tbody>
            {receipt.items.map((item, index) => (
              <tr key={index} className="border-b border-line-soft last:border-0">
                <td className="py-2.5 pr-3">
                  <span className="block text-[12.5px] font-medium text-strong">
                    {item.medicine_name}
                  </span>
                  <span className="mt-0.5 block font-mono text-[10.5px] text-faint">
                    {item.batch_number} · {item.unit_name}
                  </span>
                  {Number(item.discount_amount) !== 0 ? (
                    <span className="mt-0.5 block text-[10.5px] text-positive">
                      {t("common.discount")}{" "}
                      {formatDiscountPercent(item.discount_percent, locale)}
                    </span>
                  ) : null}
                </td>
                <td className="py-2.5 text-right text-[12px] whitespace-nowrap text-body tabular-nums">
                  {formatQuantity(item.quantity, locale)}
                </td>
                <td className="py-2.5 text-right text-[12px] whitespace-nowrap text-body tabular-nums">
                  {formatCurrency(item.unit_price, locale)}
                </td>
                <td className="py-2.5 text-right text-[12.5px] font-semibold whitespace-nowrap text-strong tabular-nums">
                  {formatCurrency(item.line_total, locale)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <dl className="space-y-1.5 border-t border-line pt-3.5 text-[12.5px]">
        <TotalRow
          label={t("common.subtotal")}
          value={formatCurrency(receipt.subtotal, locale)}
        />
        {Number(receipt.line_discount_total) !== 0 ? (
          <TotalRow
            label={t("sales.detail.lineDiscount")}
            value={`− ${formatCurrency(receipt.line_discount_total, locale)}`}
            tone="positive"
          />
        ) : null}
        {Number(receipt.invoice_discount_amount) !== 0 ? (
          <TotalRow
            label={t("pos.invoiceDiscount")}
            value={`− ${formatCurrency(receipt.invoice_discount_amount, locale)}`}
            tone="positive"
          />
        ) : null}
        {Number(receipt.tax_total) !== 0 ? (
          <TotalRow
            label={t("common.tax")}
            value={formatCurrency(receipt.tax_total, locale)}
          />
        ) : null}
        {Number(receipt.rounding_amount) !== 0 ? (
          <TotalRow
            label={t("sales.detail.rounding")}
            value={formatCurrency(receipt.rounding_amount, locale)}
          />
        ) : null}

        <div className="flex items-center justify-between gap-3 border-t border-line pt-2.5">
          <dt className="text-[13px] font-semibold text-strong">
            {t("common.grandTotal")}
          </dt>
          <dd className="text-[14px] font-semibold text-strong tabular-nums">
            {formatCurrency(receipt.grand_total, locale)}
          </dd>
        </div>

        <TotalRow
          label={t("common.paid")}
          value={formatCurrency(receipt.paid_amount, locale)}
        />
        {Number(receipt.balance_due) !== 0 ? (
          <TotalRow
            label={t("common.due")}
            value={formatCurrency(receipt.balance_due, locale)}
            tone="warning"
          />
        ) : null}
      </dl>

      {receipt.payments.length > 0 ? (
        <div className="rounded-md border border-line bg-surface-soft px-4 py-3">
          <p className="text-[11px] font-medium text-faint">
            {t("sales.detail.payments")}
          </p>
          <ul className="mt-1.5 space-y-1">
            {receipt.payments.map((payment, index) => (
              <li
                key={index}
                className="flex items-center justify-between gap-3 text-[12px]"
              >
                <span className="text-body">{payment.method_name}</span>
                <span className="text-strong tabular-nums">
                  {formatCurrency(payment.amount, locale)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {receipt.receipt_footer || receipt.receipt_terms ? (
        <div className="space-y-1 border-t border-line pt-3 text-[11px] text-faint">
          {receipt.receipt_footer ? <p>{receipt.receipt_footer}</p> : null}
          {receipt.receipt_terms ? <p>{receipt.receipt_terms}</p> : null}
        </div>
      ) : null}
    </div>
  );
}

/** One line of the totals block. */
function TotalRow({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "positive" | "warning";
}) {
  return (
    <div className="flex items-center justify-between gap-3">
      <dt className="text-muted-foreground">{label}</dt>
      <dd
        className={
          tone === "positive"
            ? "text-positive tabular-nums"
            : tone === "warning"
              ? "text-warning tabular-nums"
              : "text-body tabular-nums"
        }
      >
        {value}
      </dd>
    </div>
  );
}
