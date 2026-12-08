"use client";

/**
 * The stock adjustments page.
 *
 * **There is no endpoint for this yet.** The contract specifies stock
 * adjustments (api-contracts §4.3) and the vocabulary is fixed — five
 * types and six reason codes — but the backend has no
 * `stock_adjustments` table and no endpoint to call. The page says so
 * rather than showing invented rows.
 *
 * The old page showed eight fake adjustments with made-up quantities
 * and dates, and its type filter offered four types when the contract
 * fixes **five** — it was missing `restock` (defect #14). The five
 * types are listed here so the operator can see what the contract
 * fixes, and they are marked as not yet writable.
 */

import { PageHeader } from "@/components/layout/page-header";
import { UnavailablePanel } from "@/components/ui/unavailable-panel";
import { useMessages } from "@/components/offline/message-provider";
import { ADJUSTMENT_TYPES, UNAVAILABLE_ENDPOINTS } from "@/lib/api/stock";

/** The label for each adjustment type the contract fixes. */
const TYPE_LABELS: Record<string, string> = {
  addition: "Addition",
  subtraction: "Subtraction",
  expiry: "Expiry",
  damage: "Damage",
  restock: "Restock",
};

export default function StockAdjustmentsPage() {
  const { t } = useMessages();

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.adjustments.title")}
        description={t("inventory.adjustments.subtitle")}
      />

      <UnavailablePanel endpoint={UNAVAILABLE_ENDPOINTS.stockAdjustments} />

      <div className="rounded-lg border border-line bg-panel p-5">
        <h2 className="text-[13.5px] font-semibold text-strong">
          {t("inventory.adjustments.title")}
        </h2>

        <ul className="mt-3 flex flex-wrap gap-2">
          {ADJUSTMENT_TYPES.map((type) => (
            <li
              key={type}
              className="rounded-sm border border-line bg-surface-soft px-2.5 py-1 text-[12px] text-body"
            >
              {TYPE_LABELS[type] ?? type}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
