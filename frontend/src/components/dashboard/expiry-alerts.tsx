import { Clock, TriangleAlert } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { useDashboard } from "@/components/dashboard/dashboard-provider";
import { useMessages } from "@/components/offline/message-provider";
import { formatCurrency, formatDate, formatQuantity } from "@/lib/format";
import { cn } from "@/lib/utils";

/**
 * The batches that are about to expire.
 *
 * The count in the corner is the server's count of **every** batch
 * expiring within thirty days, not of the rows on screen. A batch
 * expiring within seven days is marked, because that is the one the
 * shop has to act on this week.
 */

export function ExpiryAlerts() {
  const { t } = useMessages();
  const { data } = useDashboard();

  const batches = data?.expiring ?? [];
  const total = data?.stats.expiring_batches ?? 0;
  const soon = data?.stats.expiring_soon ?? 0;
  const value = data?.stats.expiring_value ?? "0";

  return (
    <SectionCard className="overflow-hidden">
      <div className="flex items-center gap-3 px-4 pt-4 pb-3 sm:px-5 sm:pt-5">
        <span className="grid size-8 shrink-0 place-items-center rounded-md bg-brand/10 text-brand-strong">
          <TriangleAlert className="size-[17px]" strokeWidth={1.9} />
        </span>
        <div>
          <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
            {t("dashboard.expiryAlerts.title")}
          </h2>
          <p className="mt-0.5 text-[12.5px] text-muted-foreground">
            {t("dashboard.expiryAlerts.subtitle")}
          </p>
        </div>
        <span className="ml-auto rounded-sm border border-negative/25 bg-negative/10 px-2.5 py-1 text-[11px] font-medium text-negative">
          {formatQuantity(total)} {t("dashboard.expiryAlerts.alerts")}
        </span>
      </div>

      {batches.length === 0 ? (
        <p className="px-5 py-8 text-center text-[12.5px] text-faint">
          {t("dashboard.noExpiring")}
        </p>
      ) : (
        <ul className="scrollbar-thin max-h-[292px] overflow-y-auto border-t border-line-soft">
          {batches.map((batch) => {
            const urgent = batch.days_remaining <= 7;

            return (
              <li
                key={batch.batch_id}
                className="flex items-center gap-3 border-b border-line-soft px-4 py-3 transition-colors last:border-b-0 hover:bg-surface-hover sm:px-5"
              >
                <span
                  className={cn(
                    "grid size-8 shrink-0 place-items-center rounded-sm border",
                    urgent
                      ? "border-negative/25 bg-negative/10 text-negative"
                      : "border-warning/25 bg-warning/10 text-warning"
                  )}
                >
                  <Clock className="size-[15px]" strokeWidth={1.8} />
                </span>

                <div className="min-w-0 flex-1">
                  <p className="truncate text-[13px] font-medium text-strong">
                    {batch.medicine_name}
                  </p>
                  <p className="mt-0.5 truncate text-[11px] text-faint">
                    {t("dashboard.expiryAlerts.batch")}:{" "}
                    <span className="text-subtle">{batch.batch_number}</span> ·{" "}
                    {formatQuantity(batch.quantity_on_hand)}{" "}
                    {t("dashboard.expiryAlerts.onHand")}
                  </p>
                </div>

                <div className="shrink-0 text-right">
                  <p
                    className={cn(
                      "text-[11.5px] font-medium",
                      urgent ? "text-negative" : "text-warning"
                    )}
                  >
                    {t(
                      batch.days_remaining === 1
                        ? "dashboard.expiryAlerts.days.one"
                        : "dashboard.expiryAlerts.days.many",
                      { count: batch.days_remaining },
                    )}
                  </p>
                  <p className="mt-0.5 text-[11px] whitespace-nowrap text-faint">
                    {formatDate(batch.expiry_date)}
                  </p>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line-soft px-4 py-2.5 sm:px-5">
        <span className="text-[12px] text-faint">
          {t("dashboard.expiryAlerts.footer", {
            soon: formatQuantity(soon),
            value: formatCurrency(value),
          })}
        </span>
      </div>
    </SectionCard>
  );
}
