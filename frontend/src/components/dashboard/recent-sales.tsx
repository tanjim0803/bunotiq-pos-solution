import Link from "next/link";
import { MoreHorizontal } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { useDashboard } from "@/components/dashboard/dashboard-provider";
import { useMessages } from "@/components/offline/message-provider";
import { formatCurrency, formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

/**
 * The most recent sales.
 *
 * The rows are the server's, newest first. A sale with no customer is
 * shown as **"Walk-in"** rather than as an empty cell, because a blank
 * reads as "the name did not load" and "walk-in" is what it means.
 */

const statusStyles: Record<string, string> = {
  paid: "border-positive/25 bg-positive/10 text-positive",
  partial: "border-warning/25 bg-warning/10 text-warning",
  unpaid: "border-negative/25 bg-negative/10 text-negative",
  refunded: "border-info/25 bg-info/10 text-info",
};

export function RecentSales() {
  const { t } = useMessages();
  const { data } = useDashboard();

  const sales = data?.recent_sales ?? [];

  return (
    <SectionCard className="h-full overflow-hidden">
      <div className="px-4 pt-4 pb-3 sm:px-5 sm:pt-5">
        <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
          {t("dashboard.recentSales.title")}
        </h2>
        <p className="mt-0.5 text-[12.5px] text-muted-foreground">
          {t("dashboard.recentSales.subtitle")}
        </p>
      </div>

      {sales.length === 0 ? (
        <p className="px-5 pb-6 text-[12.5px] text-faint">
          {t("dashboard.noRecentSales")}
        </p>
      ) : (
        <div className="scrollbar-thin overflow-x-auto">
          <table className="w-full min-w-[620px] border-collapse">
            <thead>
              <tr className="border-y border-line-soft bg-surface-soft text-left text-[11px] font-medium text-subtle">
                <th className="py-2.5 pr-2 pl-4 font-medium sm:pl-5">
                  {t("sales.invoice")}
                </th>
                <th className="px-2 py-2.5 font-medium">{t("common.customer")}</th>
                <th className="px-2 py-2.5 font-medium">{t("common.date")}</th>
                <th className="px-2 py-2.5 text-right font-medium">
                  {t("common.total")}
                </th>
                <th className="px-2 py-2.5 text-center font-medium">
                  {t("common.status")}
                </th>
                <th className="py-2.5 pr-4 pl-2 text-right font-medium sm:pr-5">
                  {t("common.actions")}
                </th>
              </tr>
            </thead>
            <tbody>
              {sales.map((sale) => (
                <tr
                  key={sale.sale_id}
                  className="border-b border-line-soft transition-colors last:border-b-0 hover:bg-surface-hover"
                >
                  <td className="py-3 pr-2 pl-4 text-[12.5px] font-medium whitespace-nowrap text-strong sm:pl-5">
                    {sale.sale_number}
                  </td>
                  <td className="px-2 py-3 text-[12.5px] whitespace-nowrap text-body">
                    {sale.customer_name ?? t("dashboard.walkIn")}
                  </td>
                  <td className="px-2 py-3 text-[12px] whitespace-nowrap text-faint">
                    {formatDateTime(sale.posted_at)}
                  </td>
                  <td className="px-2 py-3 text-right text-[12.5px] font-semibold whitespace-nowrap text-strong tabular-nums">
                    {formatCurrency(sale.grand_total)}
                  </td>
                  <td className="px-2 py-3 text-center">
                    <span
                      className={cn(
                        "inline-flex h-[20px] items-center rounded-sm border px-2 text-[10.5px] font-medium",
                        statusStyles[sale.payment_status] ??
                          "border-line bg-surface-soft text-subtle"
                      )}
                    >
                      {t(`dashboard.paymentStatus.${sale.payment_status}`)}
                    </span>
                  </td>
                  <td className="py-2.5 pr-4 pl-2 text-right sm:pr-5">
                    <Link
                      href={`/sales/${sale.sale_id}`}
                      className="inline-grid size-8 place-items-center rounded-sm text-faint transition-colors hover:bg-surface-hover hover:text-foreground"
                      aria-label={t("dashboard.recentSales.open", {
                        number: sale.sale_number,
                      })}
                    >
                      <MoreHorizontal className="size-4" />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </SectionCard>
  );
}
