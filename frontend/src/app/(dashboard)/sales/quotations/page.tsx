"use client";

/**
 * The quotations page.
 *
 * **There is no endpoint for this yet.** The backend holds a
 * `sales.manage_quotations` permission and a `quotation` row in the
 * number-sequence table, but there is no router, no model, no schema
 * and no `/quotations` path anywhere in the server. The page says so
 * rather than showing invented quotes.
 *
 * The old page showed five fabricated quotations with made-up
 * customers, totals and dates, and its "View" button did nothing at
 * all — a button that invites a click and has no handler behind it
 * (defect #17). There is no button now, because there is nothing for
 * it to open.
 *
 * The contract that will eventually fix this is api-contracts §5.7.
 */

import { PageHeader } from "@/components/layout/page-header";
import { UnavailablePanel } from "@/components/ui/unavailable-panel";
import { useMessages } from "@/components/offline/message-provider";
import { UNAVAILABLE_ENDPOINTS } from "@/lib/api/stock";

export default function QuotationsPage() {
  const { t } = useMessages();

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("quotations.title")}
        description={t("quotations.subtitle")}
      />

      <UnavailablePanel endpoint={UNAVAILABLE_ENDPOINTS.quotations} />
    </div>
  );
}
