"use client";

/**
 * The stock transfers page.
 *
 * **There is no endpoint for this yet.** The contract specifies
 * transfers between locations (api-contracts §4.5) and the backend has
 * a `locations` table, but there is no `stock_transfers` table and no
 * endpoint to call. The page says so rather than showing invented rows.
 *
 * The old page showed five fake transfers with invented staff names and
 * routes between branches that do not exist.
 */

import { PageHeader } from "@/components/layout/page-header";
import { UnavailablePanel } from "@/components/ui/unavailable-panel";
import { useMessages } from "@/components/offline/message-provider";
import { UNAVAILABLE_ENDPOINTS } from "@/lib/api/stock";

export default function StockTransfersPage() {
  const { t } = useMessages();

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.transfers.title")}
        description={t("inventory.transfers.subtitle")}
      />

      <UnavailablePanel endpoint={UNAVAILABLE_ENDPOINTS.stockTransfers} />
    </div>
  );
}
