import { Pill } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { useDashboard } from "@/components/dashboard/dashboard-provider";
import { useMessages } from "@/components/offline/message-provider";
import { formatCurrency, formatQuantity } from "@/lib/format";

/**
 * The best-selling medicines this month.
 *
 * The names come from the sale line's **snapshot**, so the list says
 * what was sold, under the name it was sold under. A medicine renamed
 * since the sale does not rewrite last month's list.
 */

export function TopSelling() {
  const { t } = useMessages();
  const { data } = useDashboard();

  const medicines = data?.top_medicines ?? [];

  return (
    <SectionCard className="h-full overflow-hidden">
      <div className="px-4 pt-4 pb-3 sm:px-5 sm:pt-5">
        <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
          {t("dashboard.topSelling.title")}
        </h2>
        <p className="mt-0.5 text-[12.5px] text-muted-foreground">
          {t("dashboard.topSelling.subtitle")}
        </p>
      </div>

      {medicines.length === 0 ? (
        <p className="px-5 py-10 text-center text-[12.5px] text-faint">
          {t("dashboard.noTopSelling")}
        </p>
      ) : (
        <ul className="scrollbar-thin max-h-[420px] overflow-y-auto">
          {medicines.map((medicine, index) => (
            <li
              key={medicine.medicine_id}
              className="flex items-center gap-2.5 border-t border-line-soft px-4 py-2.5 transition-colors hover:bg-surface-hover sm:px-5"
            >
              <span className="w-4 shrink-0 text-[11px] font-medium text-faint tabular-nums">
                #{index + 1}
              </span>

              <span className="grid size-8 shrink-0 place-items-center rounded-sm bg-info/12 text-info">
                <Pill className="size-[15px]" strokeWidth={1.9} />
              </span>

              <div className="min-w-0 flex-1">
                <p className="truncate text-[12.5px] font-medium text-strong">
                  {medicine.name}
                </p>
                <p className="truncate text-[10.5px] text-faint">
                  {medicine.generic_name ?? t("dashboard.noGenericName")}
                </p>
              </div>

              <div className="shrink-0 text-right">
                <p className="text-[12px] font-semibold whitespace-nowrap text-strong tabular-nums">
                  {formatCurrency(medicine.total_sales)}
                </p>
                <p className="text-[10.5px] whitespace-nowrap text-faint">
                  {formatQuantity(medicine.quantity_sold)}{" "}
                  {t("dashboard.topSelling.units")}
                </p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </SectionCard>
  );
}
