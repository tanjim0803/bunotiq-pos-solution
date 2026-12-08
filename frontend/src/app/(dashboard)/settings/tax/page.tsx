"use client";

/**
 * The tax settings page.
 *
 * **There is no endpoint for this yet.** The `tax_rules` **table** and
 * model exist — migration `0003_catalogue_and_stock.py` creates them,
 * deliberately empty, and `medicines.tax_rule_id` and
 * `sale_items.tax_rule_id` both point at them — and `pricing_service`
 * reads the active rule internally when it prices a sale. But there is
 * **no schema and no route**, so there is nothing for a list to read.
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
 * What the page says instead: the endpoint is missing, and the tax
 * actually in effect is **zero**, because an empty `tax_rules` table
 * resolves to zero tax — which is a valid, tested configuration, not an
 * error.
 */

import { PageHeader } from "@/components/layout/page-header";
import { UnavailablePanel } from "@/components/ui/unavailable-panel";
import { useMessages } from "@/components/offline/message-provider";
import { UNAVAILABLE_ENDPOINTS } from "@/lib/api/stock";

export default function TaxSettingsPage() {
  const { t } = useMessages();

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("settings.tax.title")}
        description={t("settings.tax.subtitle")}
      />

      <UnavailablePanel endpoint={UNAVAILABLE_ENDPOINTS.taxRules} />

      <div className="rounded-lg border border-line bg-panel p-5">
        <h2 className="text-[13.5px] font-semibold text-strong">
          {t("settings.tax.whatIsInEffect.title")}
        </h2>

        <p className="mt-2 text-[12.5px] leading-relaxed text-muted-foreground">
          {t("settings.tax.whatIsInEffect.detail")}
        </p>
      </div>
    </div>
  );
}
