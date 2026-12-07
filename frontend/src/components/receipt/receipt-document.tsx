"use client";

/**
 * The receipt.
 *
 * **This renders from the server's payload and from nothing else.**
 * Spec §5.9: *"Renders from the server's returned values, never from
 * local cart state."* The cart on the till's screen is what the
 * cashier intended to sell; the payload is what the customer was
 * charged. When they differ, the ledger is right.
 *
 * **The four layouts are real layouts, not one layout scaled.** A
 * 58 mm roll has 50 mm of printable width and cannot carry a
 * four-column table, so at 58 mm each line becomes a **stack** — the
 * name on one row, the figures on the next — rather than being
 * squeezed until it is unreadable. At 80 mm the table fits and is
 * kept. A4 and Letter get the full width, the address, and the
 * signature.
 *
 * **The total is the server's.** The grand total is printed exactly as
 * the server sent it. The receipt and the ledger are the same numbers
 * because they are the same numbers, not because two things were
 * computed the same way twice.
 *
 * **The money is a string.** The server sends `"125.00"`, and it is
 * printed as `125.00` — never run through `parseFloat` and back,
 * because a float cannot hold every amount of money exactly and a
 * receipt that is a paisa out is a receipt the shop cannot defend.
 */

import { useMessages } from "@/components/offline/message-provider";
import type { PaperSize, Receipt, ReceiptItem } from "@/lib/api/receipt";
import { cn } from "@/lib/utils";

/** The paper sizes, and what each one is called. */
export const PAPER_SIZES: readonly PaperSize[] = [
  "thermal-80",
  "thermal-58",
  "a4",
  "letter",
];

/** Whether a size is one of the narrow thermal rolls. */
function isNarrow(paper: PaperSize): boolean {
  return paper === "thermal-58";
}

/**
 * The receipt's money.
 *
 * The string is printed as it arrived. The only thing added is the
 * currency symbol, which is put **in front** of the number rather
 * than being substituted into it — so a receipt that has to be read
 * aloud, or keyed into a calculator, gives the same number.
 */
function money(receipt: Receipt, amount: string): string {
  return `${receipt.currency_symbol}${amount}`;
}

/**
 * One line, at the narrow widths.
 *
 * The stacked layout: the medicine's name and its line total on the
 * first row, then the batch, the quantity and the rate on the second.
 * Everything the wide table carries is here — nothing is dropped to
 * make it fit.
 */
function StackedLine({
  receipt,
  item,
}: {
  receipt: Receipt;
  item: ReceiptItem;
}) {
  const { t } = useMessages();

  return (
    <tr>
      <td colSpan={4}>
        <div className="receipt-line-head">
          <span>{item.medicine_name}</span>
          <span className="receipt-money receipt-line-money">
            {money(receipt, item.line_total)}
          </span>
        </div>
        <div className="receipt-line-meta">
          {item.batch_number} · {item.quantity} {item.unit_name} ×{" "}
          {money(receipt, item.unit_price)}
        </div>
        {receipt.show_discount_lines &&
        item.discount_amount !== "0.00" ? (
          <div className="receipt-line-meta">
            {t("receipt.print.discount")} {item.discount_percent}% −{" "}
            {money(receipt, item.discount_amount)}
          </div>
        ) : null}
        {receipt.show_tax_breakdown && item.tax_amount !== "0.00" ? (
          <div className="receipt-line-meta">
            {t("receipt.print.tax")} {item.tax_amount}
          </div>
        ) : null}
      </td>
    </tr>
  );
}

/**
 * One line, at the wide widths.
 *
 * The four-column table: the medicine, the quantity and rate
 * together, and the money. At 80 mm this fits; at 58 mm it does not,
 * which is why the 58 mm layout does not use it.
 */
function TableLine({
  receipt,
  item,
}: {
  receipt: Receipt;
  item: ReceiptItem;
}) {
  const { t } = useMessages();

  return (
    <tr>
      <td>
        <div>{item.medicine_name}</div>
        <div className="receipt-line-meta">
          {t("receipt.print.batch")} {item.batch_number}
          {item.expiry_date ? ` · ${item.expiry_date}` : ""}
        </div>
        {receipt.show_discount_lines &&
        item.discount_amount !== "0.00" ? (
          <div className="receipt-line-meta">
            {t("receipt.print.discount")} {item.discount_percent}% −{" "}
            {money(receipt, item.discount_amount)}
          </div>
        ) : null}
      </td>
      <td className="receipt-money">
        {item.quantity} {item.unit_name}
        <div className="receipt-line-meta">
          @ {money(receipt, item.unit_price)}
        </div>
      </td>
      <td className="receipt-money">
        {receipt.show_tax_breakdown && item.tax_amount !== "0.00" ? (
          <span className="receipt-line-meta">
            {t("receipt.print.tax")} {item.tax_amount}
          </span>
        ) : null}
      </td>
      <td className="receipt-money receipt-strong">
        {money(receipt, item.line_total)}
      </td>
    </tr>
  );
}

/** A row of the totals block. */
function TotalRow({
  label,
  value,
  strong,
  rule,
}: {
  label: string;
  value: string;
  strong?: boolean;
  rule?: "single" | "double";
}) {
  return (
    <tr className={cn(rule === "single" && "receipt-rule")}>
      <td colSpan={2} className={cn(strong && "receipt-strong")}>
        {label}
      </td>
      <td
        colSpan={2}
        className={cn(
          "receipt-money",
          strong && "receipt-strong",
          rule === "double" && "receipt-double-rule",
        )}
      >
        {value}
      </td>
    </tr>
  );
}

/** The receipt itself. */
export function ReceiptDocument({
  receipt,
  className,
  preview = false,
}: {
  receipt: Receipt;
  className?: string;
  /** Whether this is the on-screen preview rather than the print. */
  preview?: boolean;
}) {
  const { t } = useMessages();
  const narrow = isNarrow(receipt.paper_size);

  const wrapperClass = cn(
    preview ? "receipt-preview" : "receipt",
    className,
  );

  return (
    <div className={wrapperClass} data-paper={receipt.paper_size}>
      {/* --- the header ------------------------------------------------ */}
      <header className="receipt-center">
        {receipt.show_logo && receipt.shop.logo_url ? (
          // The logo is an image the shop uploaded. It is constrained
          // in the print CSS so a printer that cannot print it cannot
          // push the total onto the next roll.
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={receipt.shop.logo_url}
            alt={receipt.shop.name}
            className="receipt-logo"
          />
        ) : null}

        <div className="receipt-strong" style={{ fontSize: "13pt" }}>
          {receipt.shop.name}
        </div>
        {receipt.shop.address ? <div>{receipt.shop.address}</div> : null}
        {receipt.shop.phone ? <div>{receipt.shop.phone}</div> : null}
        {receipt.shop.license_number ? (
          <div>Lic. {receipt.shop.license_number}</div>
        ) : null}
      </header>

      {/* The reprint marker. The staff guide is explicit that a
          reprinted receipt has to be distinguishable from a first one:
          the shop has to be able to tell the difference between a
          receipt a customer has and a receipt somebody printed twice. */}
      {receipt.is_reprint ? (
        <div className="receipt-center receipt-strong receipt-rule">
          {t("receipt.print.reprint")}
        </div>
      ) : null}

      {/* --- the details ------------------------------------------------ */}
      <dl className="receipt-rule" style={{ marginTop: "2mm" }}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            gap: "2mm",
          }}
        >
          <dt>{t("receipt.final.invoiceNumber")}</dt>
          <dd className="receipt-strong receipt-money">{receipt.sale_number}</dd>
        </div>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            gap: "2mm",
          }}
        >
          <dt>{t("receipt.print.date")}</dt>
          <dd className="receipt-money">{receipt.posted_at ?? ""}</dd>
        </div>
        {receipt.customer_name ? (
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              gap: "2mm",
            }}
          >
            <dt>{t("receipt.print.customer")}</dt>
            <dd className="receipt-money">{receipt.customer_name}</dd>
          </div>
        ) : null}
      </dl>

      {/* --- the lines ------------------------------------------------- */}
      <table style={{ marginTop: "2mm" }}>
        <thead>
          <tr>
            <th>{t("receipt.print.item")}</th>
            <th className="receipt-money">{t("receipt.print.qty")}</th>
            <th className="receipt-money">{t("receipt.print.rate")}</th>
            <th className="receipt-money">{t("receipt.print.amount")}</th>
          </tr>
        </thead>
        <tbody>
          {receipt.items.map((item, index) =>
            narrow ? (
              <StackedLine
                key={`${item.batch_number}-${index}`}
                receipt={receipt}
                item={item}
              />
            ) : (
              <TableLine
                key={`${item.batch_number}-${index}`}
                receipt={receipt}
                item={item}
              />
            ),
          )}
        </tbody>
        <tfoot>
          <TotalRow
            label={t("receipt.print.subtotal")}
            value={money(receipt, receipt.subtotal)}
          />
          {receipt.show_discount_lines &&
          receipt.line_discount_total !== "0.00" ? (
            <TotalRow
              label={t("receipt.print.discount")}
              value={`− ${money(receipt, receipt.line_discount_total)}`}
            />
          ) : null}
          {receipt.show_discount_lines &&
          receipt.invoice_discount_amount !== "0.00" ? (
            <TotalRow
              label={t("receipt.print.discount")}
              value={`− ${money(receipt, receipt.invoice_discount_amount)}`}
            />
          ) : null}
          {receipt.show_tax_breakdown && receipt.tax_total !== "0.00" ? (
            <TotalRow
              label={t("receipt.print.tax")}
              value={money(receipt, receipt.tax_total)}
            />
          ) : null}
          {receipt.rounding_amount !== "0.00" ? (
            <TotalRow
              label={t("receipt.print.rounding")}
              value={money(receipt, receipt.rounding_amount)}
            />
          ) : null}
          <TotalRow
            label={t("receipt.print.total")}
            value={money(receipt, receipt.grand_total)}
            strong
            rule="double"
          />
          <TotalRow
            label={t("receipt.print.paid")}
            value={money(receipt, receipt.paid_amount)}
          />
          {receipt.change_amount !== "0.00" ? (
            <TotalRow
              label={t("receipt.print.change")}
              value={money(receipt, receipt.change_amount)}
            />
          ) : null}
          {receipt.balance_due !== "0.00" ? (
            <TotalRow
              label={t("receipt.print.due")}
              value={money(receipt, receipt.balance_due)}
              strong
            />
          ) : null}
        </tfoot>
      </table>

      {/* --- the tenders ------------------------------------------------ */}
      {receipt.payments.length > 0 ? (
        <table style={{ marginTop: "2mm" }}>
          <tbody>
            {receipt.payments.map((payment, index) => (
              <tr key={`${payment.method_name}-${index}`}>
                <td colSpan={2}>{payment.method_name}</td>
                <td colSpan={2} className="receipt-money">
                  {money(receipt, payment.applied_amount)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}

      {/* --- the foot --------------------------------------------------- */}
      <footer style={{ marginTop: "2mm" }}>
        {receipt.receipt_terms ? (
          <div className="receipt-line-meta">{receipt.receipt_terms}</div>
        ) : null}

        {receipt.show_signature ? (
          <div style={{ marginTop: "3mm" }}>
            {receipt.shop.signature_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={receipt.shop.signature_url}
                alt={t("receipt.print.signature")}
                className="receipt-signature"
              />
            ) : null}
            <div className="receipt-line-meta">{t("receipt.print.signature")}</div>
          </div>
        ) : null}

        {receipt.receipt_footer ? (
          <div className="receipt-center" style={{ marginTop: "2mm" }}>
            {receipt.receipt_footer}
          </div>
        ) : (
          <div className="receipt-center" style={{ marginTop: "2mm" }}>
            {t("receipt.print.thanks")}
          </div>
        )}
      </footer>
    </div>
  );
}
