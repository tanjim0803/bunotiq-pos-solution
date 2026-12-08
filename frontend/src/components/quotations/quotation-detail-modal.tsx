"use client";

/**
 * The quotation's own screen.
 *
 * **The lines render from the server's snapshots.** The medicine name
 * as quoted, the price, the discount and the tax rate are what the
 * customer was told; a later price change cannot rewrite them, and this
 * screen does not re-price anything locally.
 *
 * **The available quantity is a display snapshot.** It is what the
 * shelf held when the quote was raised — not a reservation, and not a
 * live figure. It is labelled as such so nobody reads it as a promise
 * that the stock is still there.
 *
 * **This screen is read-only.** It shows what the customer was told and
 * nothing else. The lifecycle moves live on the list, in the row's
 * menu, and they are offered there — and only there — where the
 * quotation's **status** is known.
 */

import { Modal } from "@/components/inventory/modal";
import { ActionButton } from "@/components/ui/action-button";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { formatCurrency, formatDate, formatQuantity } from "@/lib/format";
import type { Locale } from "@/lib/i18n";
import { getQuotation, type Quotation } from "@/lib/api/quotations";

/** The tone a quotation status wears. */
export function toneForQuotationStatus(status: string): StatusTone {
  switch (status) {
    case "draft":
      return "neutral";
    case "sent":
      return "info";
    case "accepted":
      return "positive";
    case "converted":
      return "positive";
    case "rejected":
      return "negative";
    case "expired":
      return "warning";
    default:
      return "neutral";
  }
}

type QuotationDetailModalProps = {
  /** The quotation's id, or null when the dialog is closed. */
  quotationId: string | null;
  onClose: () => void;
};

export function QuotationDetailModal({
  quotationId,
  onClose,
}: QuotationDetailModalProps) {
  const { t, locale } = useMessages();

  const quotation = useResource<Quotation>(
    () =>
      quotationId
        ? getQuotation(quotationId).then((response) => response.data)
        : Promise.resolve(null as unknown as Quotation),
    [quotationId],
  );

  const record = quotation.data;

  return (
    <Modal
      open={quotationId !== null}
      onClose={onClose}
      title={record?.quotation_number ?? t("quotations.detail")}
      size="lg"
      showSubmit={false}
    >
      {quotation.loading ? (
        <p className="text-[12.5px] text-muted-foreground">
          {t("common.loading")}
        </p>
      ) : null}

      {quotation.error ? (
        <p className="text-[12px] text-negative" role="alert">
          {quotation.error.message}
        </p>
      ) : null}

      {record ? (
        <QuotationBody record={record} locale={locale} onClose={onClose} />
      ) : null}
    </Modal>
  );
}

type QuotationBodyProps = {
  record: Quotation;
  locale: Locale;
  onClose: () => void;
};

function QuotationBody({ record, locale, onClose }: QuotationBodyProps) {
  const { t } = useMessages();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <StatusBadge tone={toneForQuotationStatus(record.status)}>
          {t(`quotations.status.${record.status}`) || record.status}
        </StatusBadge>
        {record.customer ? (
          <span className="text-[13px] text-body">
            {record.customer.name}{" "}
            <span className="text-faint">({record.customer.customer_code})</span>
          </span>
        ) : (
          <span className="text-[13px] text-faint">
            {t("quotations.walkIn")}
          </span>
        )}
        <span className="text-[12.5px] text-faint">
          {t("quotations.location")}: {record.location.name}
        </span>
      </div>

      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Figure label={t("common.date")} value={formatDate(record.quotation_date, locale)} />
        <Figure
          label={t("quotations.validUntil")}
          value={record.valid_until ? formatDate(record.valid_until, locale) : "—"}
        />
        <Figure
          label={t("common.subtotal")}
          value={formatCurrency(record.subtotal, locale)}
        />
        <Figure
          label={t("common.discount")}
          value={formatCurrency(record.discount_total, locale)}
        />
        <Figure
          label={t("common.tax")}
          value={formatCurrency(record.tax_total, locale)}
        />
        <Figure
          label={t("common.grandTotal")}
          value={formatCurrency(record.grand_total, locale)}
        />
      </dl>

      <div>
        <p className="mb-2 text-[12.5px] font-semibold text-strong">
          {t("quotations.lines")}
        </p>
        <div className="overflow-hidden rounded-md border border-line">
          <table className="w-full text-[12.5px]">
            <thead className="bg-surface-soft text-left">
              <tr>
                <th className="px-3 py-2 font-medium text-body">
                  {t("quotations.medicine")}
                </th>
                <th className="px-3 py-2 text-right font-medium text-body">
                  {t("common.quantity")}
                </th>
                <th className="px-3 py-2 text-right font-medium text-body">
                  {t("common.price")}
                </th>
                <th className="px-3 py-2 text-right font-medium text-body">
                  {t("common.discount")}
                </th>
                <th className="px-3 py-2 text-right font-medium text-body">
                  {t("common.tax")}
                </th>
                <th className="px-3 py-2 text-right font-medium text-body">
                  {t("common.total")}
                </th>
              </tr>
            </thead>
            <tbody>
              {record.items.map((item) => (
                <tr key={item.id} className="border-t border-line-soft">
                  <td className="px-3 py-2 text-body">
                    {item.medicine_name}
                    <span className="mt-0.5 block text-[11px] text-faint">
                      {t("quotations.availableAtRaise")}:{" "}
                      {formatQuantity(item.available_quantity, locale)}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums">
                    {formatQuantity(item.quantity, locale)}
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums">
                    {formatCurrency(item.unit_price, locale)}
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums">
                    {formatCurrency(item.discount_amount, locale)}
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums">
                    {formatCurrency(item.tax_amount, locale)}
                  </td>
                  <td className="px-3 py-2 text-right font-semibold tabular-nums text-strong">
                    {formatCurrency(item.line_total, locale)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {record.notes ? (
        <div>
          <p className="mb-1 text-[12.5px] font-semibold text-strong">
            {t("common.notes")}
          </p>
          <p className="text-[12.5px] whitespace-pre-line text-body">
            {record.notes}
          </p>
        </div>
      ) : null}

      {record.terms ? (
        <div>
          <p className="mb-1 text-[12.5px] font-semibold text-strong">
            {t("quotations.terms")}
          </p>
          <p className="text-[12.5px] whitespace-pre-line text-body">
            {record.terms}
          </p>
        </div>
      ) : null}

      {record.converted_sale_id ? (
        <p className="text-[12.5px] text-body">
          {t("quotations.becameSale")}:{" "}
          <span className="font-medium text-strong">
            {record.converted_sale_id}
          </span>
        </p>
      ) : null}

      <div className="flex justify-end">
        <ActionButton variant="outline" onClick={onClose}>
          {t("common.close")}
        </ActionButton>
      </div>
    </div>
  );
}

function Figure({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] text-faint">{label}</dt>
      <dd className="truncate text-[13px] font-medium tabular-nums text-strong">
        {value}
      </dd>
    </div>
  );
}
