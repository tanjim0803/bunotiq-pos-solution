"use client";

import { AlertTriangle, CheckCircle2, Clock } from "lucide-react";
import { useMessages } from "@/components/offline/message-provider";
import { ActionButton } from "@/components/ui/action-button";
import type { LocalSaleRecord } from "@/lib/db/schema";
import { isProvisional } from "@/lib/offline/local-sale";
import { cn } from "@/lib/utils";

/**
 * The receipt of a locally created sale (spec §8, skill step 7).
 *
 * The rule this component exists to enforce: **the UI never shows a
 * plain "success" for a locally stored sale.** A sale the server has
 * not confirmed shows *"Pending sync — provisional receipt"* and a
 * **local** reference — never a server invoice number.
 *
 * After the sync, the same component shows the server's final invoice
 * number, and **both** references are kept, so the trail from
 * provisional to final stays auditable.
 */
export function ProvisionalReceipt({
  sale,
  onPrint,
}: {
  sale: LocalSaleRecord;
  onPrint?: () => void;
}) {
  const { t } = useMessages();
  const provisional = isProvisional(sale);

  return (
    <div
      className={cn(
        "rounded-lg border p-5",
        provisional
          ? "border-warning/40 bg-warning/[0.05]"
          : "border-line bg-panel",
      )}
      role="status"
    >
      <div className="flex items-start gap-3">
        <span
          className={cn(
            "mt-0.5 grid size-9 shrink-0 place-items-center rounded-full",
            provisional
              ? "bg-warning/12 text-warning"
              : "bg-success/12 text-success",
          )}
        >
          {provisional ? (
            <Clock className="size-[18px]" strokeWidth={1.9} />
          ) : (
            <CheckCircle2 className="size-[18px]" strokeWidth={1.9} />
          )}
        </span>

        <div className="min-w-0 flex-1">
          <h2
            className={cn(
              "text-sm font-semibold",
              provisional ? "text-warning" : "text-foreground",
            )}
          >
            {provisional
              ? t("receipt.provisional.title")
              : t("receipt.final.title")}
          </h2>

          <p className="mt-1 text-[13px] text-muted-foreground">
            {provisional
              ? t("receipt.provisional.body")
              : t("receipt.final.invoiceNumber")}
          </p>

          <dl className="mt-4 space-y-2 text-[13px]">
            {provisional ? (
              <div className="flex items-baseline justify-between gap-4">
                <dt className="text-muted-foreground">
                  {t("receipt.provisional.reference")}
                </dt>
                <dd className="font-mono font-semibold text-foreground">
                  {sale.local_reference}
                </dd>
              </div>
            ) : (
              <>
                <div className="flex items-baseline justify-between gap-4">
                  <dt className="text-muted-foreground">
                    {t("receipt.final.invoiceNumber")}
                  </dt>
                  <dd className="font-mono font-semibold text-foreground">
                    {sale.sale_number}
                  </dd>
                </div>
                <div className="flex items-baseline justify-between gap-4">
                  <dt className="text-muted-foreground">
                    {t("receipt.localReference")}
                  </dt>
                  <dd className="font-mono text-muted-foreground">
                    {sale.local_reference}
                  </dd>
                </div>
              </>
            )}

            <div className="flex items-baseline justify-between gap-4">
              <dt className="text-muted-foreground">{t("common.grandTotal")}</dt>
              <dd className="font-semibold text-foreground">
                {sale.currency} {sale.server_grand_total ?? sale.local_grand_total}
              </dd>
            </div>
          </dl>

          {provisional && (
            <p className="mt-4 flex items-start gap-2 rounded-md bg-warning/[0.08] px-3 py-2 text-[12.5px] text-warning">
              <AlertTriangle className="mt-0.5 size-3.5 shrink-0" strokeWidth={2} />
              <span>{t("receipt.provisional.notice")}</span>
            </p>
          )}

          {onPrint && (
            <ActionButton
              type="button"
              variant="outline"
              size="sm"
              className="mt-4"
              onClick={onPrint}
            >
              {provisional
                ? t("receipt.printProvisional")
                : t("receipt.printFinal")}
            </ActionButton>
          )}
        </div>
      </div>
    </div>
  );
}
