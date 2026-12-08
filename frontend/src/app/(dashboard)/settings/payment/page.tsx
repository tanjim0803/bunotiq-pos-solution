"use client";

/**
 * The payment settings page.
 *
 * **The tenders come from the server.** `GET /api/v1/payment-methods`
 * returns the shop's own tender configuration, and the list below is
 * that answer. The old page held five invented rows in local state and
 * offered a toggle that wrote to nowhere.
 *
 * **The bank details are a gap.** The old page typed in "National Bank",
 * an account number `**** 4507`, and a routing number of **`021000021`**
 * — which is a real **United States** routing number, for a bank that
 * is not this shop's, on a screen belonging to a pharmacy in Dhaka.
 * There is no endpoint for the shop's bank account, so the fields are
 * gone rather than filled with a stranger's bank details. A bank
 * account number is not something to guess at.
 */

import { PageHeader } from "@/components/layout/page-header";
import { UnavailablePanel } from "@/components/ui/unavailable-panel";
import { ErrorState } from "@/components/ui/resource-state";
import { useResource } from "@/hooks/use-resource";
import { useMessages } from "@/components/offline/message-provider";
import { listPaymentMethods } from "@/lib/api/sales";
import { UNAVAILABLE_ENDPOINTS } from "@/lib/api/stock";
import { PaymentMethods } from "@/components/settings/payment-methods";

export default function PaymentSettingsPage() {
  const { t } = useMessages();
  const methods = useResource(() => listPaymentMethods(), []);

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("settings.payment.title")}
        description={t("settings.payment.subtitle")}
      />

      {methods.error ? (
        <ErrorState message={methods.error.message} onRetry={methods.reload} />
      ) : (
        <div className="rounded-lg border border-line bg-panel p-5">
          <h2 className="text-[13.5px] font-semibold text-strong">
            {t("settings.payment.tenders.title")}
          </h2>

          {methods.data ? (
            <div className="mt-3">
              <PaymentMethods methods={methods.data} />
            </div>
          ) : (
            <p className="mt-2 text-[12.5px] text-muted-foreground">
              {t("common.loading")}
            </p>
          )}

          <p className="mt-4 text-[11.5px] leading-relaxed text-faint">
            {t("settings.payment.tenders.note")}
          </p>
        </div>
      )}

      <UnavailablePanel endpoint={UNAVAILABLE_ENDPOINTS.bankAccount} />
    </div>
  );
}
