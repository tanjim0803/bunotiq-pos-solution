"use client";

/**
 * The receipt's print dialog.
 *
 * **The receipt is fetched from the server, not assembled from what is
 * on the screen.** Spec §5.9: *"Renders from the server's returned
 * values, never from local cart state."* The dialog asks for the sale's
 * receipt and prints exactly what comes back.
 *
 * **The preview is the print.** The preview is shown at the width the
 * receipt will print at, so a clipping problem is visible before the
 * paper is used. A preview that is a different shape from the printout
 * cannot show a clipping problem at all.
 *
 * **The dialog never closes the sale.** It reads and prints; it does
 * not change anything, so it does not need a permission beyond the one
 * the sale's own read needs.
 */

import { useEffect, useState } from "react";
import { Loader2, Printer, TriangleAlert, X } from "lucide-react";
import { useMessages } from "@/components/offline/message-provider";
import { ReceiptDocument } from "@/components/receipt/receipt-document";
import { fetchReceipt, type Receipt } from "@/lib/api/receipt";

export function ReceiptPrintDialog({
  saleId,
  reprint = false,
  autoPrint = false,
  onClose,
}: {
  saleId: string;
  /** Whether this receipt is a reprint, which is marked as one. */
  reprint?: boolean;
  /**
   * Whether the receipt prints by itself once it has loaded.
   *
   * The print is **deferred until the receipt has arrived**. Printing
   * on the dialog's first render would print the loading spinner, and
   * a cashier who has walked away from the till would get a blank
   * sheet of paper instead of the customer's receipt.
   */
  autoPrint?: boolean;
  onClose: () => void;
}) {
  const { t } = useMessages();

  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // The receipt is fetched from the server. The effect's body does
  // nothing but start the request — every state change happens in the
  // promise's own callback, so the render that shows the receipt is
  // never a cascading one.
  useEffect(() => {
    let cancelled = false;

    void (async () => {
      try {
        const result = await fetchReceipt(saleId, { reprint });
        if (!cancelled) setReceipt(result);
      } catch (caught) {
        if (!cancelled) {
          setError(
            caught instanceof Error
              ? caught.message
              : t("receipt.print.error"),
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [saleId, reprint, t]);

  // The automatic print. The receipt has to be **on the page** before
  // the browser is asked to print, and the browser needs a moment to
  // lay the page out — printing on the same tick would print the
  // previous receipt, or the loading spinner.
  useEffect(() => {
    if (!autoPrint || !receipt) return;

    const timer = window.setTimeout(() => window.print(), 100);
    return () => window.clearTimeout(timer);
  }, [autoPrint, receipt]);

  return (
    <div
      className="fixed inset-0 z-50 flex flex-col bg-black/40 p-4 print:bg-transparent print:p-0"
      role="dialog"
      aria-modal="true"
      aria-label={t("receipt.print.preview")}
    >
      <div className="mx-auto flex max-h-full w-full max-w-4xl flex-col overflow-auto rounded-lg border border-line bg-panel shadow-xl print:max-w-none print:overflow-visible print:border-0 print:bg-transparent print:shadow-none">
        {/* The action bar is on screen and off paper. */}
        <div className="receipt-actions flex items-center justify-between gap-3 border-b border-line px-4 py-3 print:hidden">
          <h2 className="font-display text-[17px] font-medium text-foreground">
            {t("receipt.print.preview")}
          </h2>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => window.print()}
              disabled={!receipt}
              className="inline-flex h-9 items-center gap-1.5 rounded-md border border-primary bg-primary px-3.5 text-[12.5px] font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-50"
            >
              <Printer className="size-3.5" strokeWidth={2} />
              {t("receipt.print.action")}
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label={t("common.close")}
              className="grid size-9 place-items-center rounded-md border border-line text-body transition-colors hover:bg-surface-hover"
            >
              <X className="size-4" strokeWidth={2} />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-auto bg-surface-soft p-4 print:overflow-visible print:bg-transparent print:p-0">
          {loading ? (
            <p className="flex items-center justify-center gap-2 py-10 text-[12.5px] text-faint">
              <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
              {t("receipt.print.preview")}…
            </p>
          ) : error ? (
            <div className="rounded-md border border-negative/25 bg-negative/10 p-3">
              <p className="flex items-center gap-1.5 text-[12.5px] font-semibold text-negative">
                <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
                {error}
              </p>
            </div>
          ) : receipt ? (
            <ReceiptDocument receipt={receipt} preview />
          ) : null}
        </div>
      </div>
    </div>
  );
}
