"use client";

/**
 * The tax settings page.
 *
 * **The rules are the server's.** `GET /api/v1/tax-rules` returns the
 * shop's own tax configuration, and the list below is that answer.
 *
 * The table, the model and the migration have always existed —
 * migration `0003_catalogue_and_stock.py` creates them deliberately
 * empty — and `pricing_service` read the active rule internally when
 * it priced a sale. What was missing was the schema and the route, so
 * there was nothing for a list to read.
 *
 * The old page was worse than empty: it showed four **invented** rules
 * at 10%, 5%, 0% and 10%, with a "Default Tax Rate (%)" field holding
 * `10` — a rate the server never chose and DEC-7 explicitly leaves
 * provisional until the pilot pharmacy sets it. Its "Add rule" button
 * pushed a row onto local state and its pencil button did nothing at
 * all. A pharmacist reading "Tax Exempt — 0% — Active" would believe the
 * shop's tax position was configured. It was not configured; it was
 * **typed in**.
 *
 * **An empty list is a valid answer.** It means the shop has not
 * configured a tax rate, and every sale resolves to zero tax — a valid,
 * tested configuration rather than an error.
 */

import { PageHeader } from "@/components/layout/page-header";
import { ResourceState } from "@/components/ui/resource-state";
import { TaxRules } from "@/components/settings/tax-rules";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { listTaxRules } from "@/lib/api/tax-rules";

export default function TaxSettingsPage() {
  const { t } = useMessages();
  const rules = useResource(() => listTaxRules(), []);

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("settings.tax.title")}
        description={t("settings.tax.subtitle")}
      />

      <div className="rounded-lg border border-line bg-panel p-5">
        {/*
          The **list** is what the resource state covers. The create
          form is not: a shop with no rules yet is exactly the shop
          that needs to add one, so the button that opens the form is
          offered even when the list is empty.
        */}
        <ResourceState
          loading={rules.loading}
          error={rules.error}
          onRetry={rules.reload}
        >
          {rules.data ? (
            <TaxRules rules={rules.data} onChanged={rules.reload} />
          ) : null}
        </ResourceState>

        <p className="mt-4 text-[11.5px] leading-relaxed text-faint">
          {t("settings.tax.whatIsInEffect.detail")}
        </p>
      </div>
    </div>
  );
}
