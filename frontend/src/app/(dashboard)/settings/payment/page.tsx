"use client";

/**
 * The payment settings page.
 *
 * **The tenders come from the server.** `GET /api/v1/payment-methods`
 * returns the shop's own tender configuration, and the list below is
 * that answer. The old page held five invented rows in local state and
 * offered a toggle that wrote to nowhere.
 *
 * **The switch is real.** `PATCH /api/v1/payment-methods/{id}` turns a
 * tender on or off, and the row is re-read from the server afterwards.
 * A tender used on a posted sale is **switched off, never deleted** —
 * the sale's paper keeps its reference.
 *
 * **The bank details are the shop's own.** `GET/POST
 * /api/v1/settings/bank-accounts` and `PATCH/DELETE
 * /api/v1/settings/bank-accounts/{id}` carry them. The old page typed in
 * "National Bank", an account number `**** 4507`, and a routing number
 * of **`021000021`** — which is a real **United States** routing
 * number, for a bank that is not this shop's, on a screen belonging to
 * a pharmacy in Dhaka. A bank account number is not something to
 * guess at, so those fields are gone and the shop's own details are
 * asked for instead.
 */

import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/ui/resource-state";
import { useResource } from "@/hooks/use-resource";
import { useMessages } from "@/components/offline/message-provider";
import { listPaymentMethods } from "@/lib/api/sales";
import { fetchBankAccounts } from "@/lib/api/settings";
import { PaymentMethods } from "@/components/settings/payment-methods";
import { BankAccounts } from "@/components/settings/bank-accounts";

export default function PaymentSettingsPage() {
  const { t } = useMessages();
  const methods = useResource(() => listPaymentMethods(), []);
  const accounts = useResource(() => fetchBankAccounts(), []);

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("settings.payment.title")}
        description={t("settings.payment.subtitle")}
      />

      <div className="rounded-lg border border-line bg-panel p-5">
        <h2 className="text-[13.5px] font-semibold text-strong">
          {t("settings.payment.tenders.title")}
        </h2>

        {methods.error ? (
          <div className="mt-3">
            <ErrorState message={methods.error.message} onRetry={methods.reload} />
          </div>
        ) : methods.data ? (
          <div className="mt-3">
            <PaymentMethods
              methods={methods.data}
              onChanged={methods.reload}
            />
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

      <div className="rounded-lg border border-line bg-panel p-5">
        {accounts.error ? (
          <ErrorState message={accounts.error.message} onRetry={accounts.reload} />
        ) : accounts.data ? (
          <BankAccounts
            accounts={accounts.data}
            onChanged={accounts.reload}
          />
        ) : (
          <p className="text-[12.5px] text-muted-foreground">
            {t("common.loading")}
          </p>
        )}

        <p className="mt-4 text-[11.5px] leading-relaxed text-faint">
          {t("settings.payment.bank.note")}
        </p>
      </div>
    </div>
  );
}
