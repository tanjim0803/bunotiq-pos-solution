import { Clock, TriangleAlert } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { useDashboard } from "@/components/dashboard/dashboard-provider";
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
            Expiry alerts
          </h2>
          <p className="mt-0.5 text-[12.5px] text-muted-foreground">
            Batches nearing their expiry date
          </p>
        </div>
        <span className="ml-auto rounded-sm border border-negative/25 bg-negative/10 px-2.5 py-1 text-[11px] font-medium text-negative">
          {formatQuantity(total)} alert{total === 1 ? "" : "s"}
        </span>
      </div>

      {batches.length === 0 ? (
        <p className="px-5 py-8 text-center text-[12.5px] text-faint">
          No batch is expiring within thirty days.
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
                    Batch: <span className="text-subtle">{batch.batch_number}</span>{" "}
                    · {formatQuantity(batch.quantity_on_hand)} on hand
                  </p>
                </div>

                <div className="shrink-0 text-right">
                  <p
                    className={cn(
                      "text-[11.5px] font-medium",
                      urgent ? "text-negative" : "text-warning"
                    )}
                  >
                    {batch.days_remaining} day{batch.days_remaining === 1 ? "" : "s"}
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
          {formatQuantity(soon)} expiring within 7 days ·{" "}
          {formatCurrency(value)} at cost
        </span>
      </div>
    </SectionCard>
  );
}
