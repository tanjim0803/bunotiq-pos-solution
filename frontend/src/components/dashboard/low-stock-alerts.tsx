import Link from "next/link";
import { PackageX, Pill } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { useDashboard } from "@/components/dashboard/dashboard-provider";
import { useMessages } from "@/components/offline/message-provider";
import { formatQuantity } from "@/lib/format";
import { cn } from "@/lib/utils";

/**
 * The items at or below their reorder level.
 *
 * The **count** in the corner is the server's count of *every* such
 * item, not of the rows that happen to fit on the screen. A badge that
 * says "5" because only five fit would be a lie about the shop's
 * stock, and it is the number the manager reads.
 */

export function LowStockAlerts() {
  const { t } = useMessages();
  const { data } = useDashboard();

  const items = data?.low_stock ?? [];
  const total = data?.stats.low_stock_count ?? 0;

  return (
    <SectionCard className="overflow-hidden">
      <div className="flex items-center gap-3 px-4 pt-4 pb-3 sm:px-5 sm:pt-5">
        <span className="grid size-8 shrink-0 place-items-center rounded-md bg-warning/12 text-warning">
          <PackageX className="size-[17px]" strokeWidth={1.9} />
        </span>
        <div>
          <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
            {t("dashboard.lowStock.title")}
          </h2>
          <p className="mt-0.5 text-[12.5px] text-muted-foreground">
            {t("dashboard.lowStock.subtitle")}
          </p>
        </div>
        <span className="ml-auto rounded-sm border border-warning/25 bg-warning/10 px-2.5 py-1 text-[11px] font-medium text-warning">
          {formatQuantity(total)}{" "}
          {t("dashboard.lowStock.items")}
        </span>
      </div>

      {items.length === 0 ? (
        <p className="px-5 py-8 text-center text-[12.5px] text-faint">
          {t("dashboard.noLowStock")}
        </p>
      ) : (
        <ul className="scrollbar-thin max-h-[292px] overflow-y-auto border-t border-line-soft">
          {items.map((item) => {
            const left = Number(item.quantity_available);
            const reorder = Number(item.reorder_level);
            const critical = left <= 0;
            const fill =
              reorder > 0
                ? Math.min(100, Math.round((left / reorder) * 100))
                : 0;

            return (
              <li
                key={item.medicine_id}
                className="flex items-center gap-3 border-b border-line-soft px-4 py-3 transition-colors last:border-b-0 hover:bg-surface-hover sm:px-5"
              >
                <span
                  className={cn(
                    "grid size-8 shrink-0 place-items-center rounded-sm",
                    critical ? "bg-negative/12 text-negative" : "bg-warning/12 text-warning"
                  )}
                >
                  <Pill className="size-[15px]" strokeWidth={1.9} />
                </span>

                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <p className="truncate text-[13px] font-medium text-strong">
                      {item.name}
                    </p>
                    <span
                      className={cn(
                        "shrink-0 text-[11.5px] font-semibold tabular-nums",
                        critical ? "text-negative" : "text-warning"
                      )}
                    >
                      {formatQuantity(item.quantity_available)}{" "}
                      {t("dashboard.lowStock.left")}
                    </span>
                  </div>
                  <p className="mt-0.5 truncate text-[11px] text-faint">
                    {item.generic_name ?? t("dashboard.noGenericName")} ·{" "}
                    {t("dashboard.reorderAt")} {formatQuantity(item.reorder_level)}
                  </p>
                  <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-line-soft">
                    <div
                      className={cn(
                        "h-full rounded-full",
                        critical ? "bg-negative" : "bg-warning"
                      )}
                      style={{ width: `${fill}%` }}
                    />
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <div className="border-t border-line-soft px-4 py-2.5 sm:px-5">
        <Link
          href="/inventory/stock"
          className="text-[12px] font-medium text-brand-strong transition-colors hover:text-brand"
        >
          {t("dashboard.lowStock.manage")} →
        </Link>
      </div>
    </SectionCard>
  );
}
