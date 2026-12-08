import {
  ChartNoAxesCombined,
  ClipboardList,
  Clock,
  PackageX,
  ShoppingBag,
  TriangleAlert,
  Wallet,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useDashboard } from "@/components/dashboard/dashboard-provider";
import { useMessages } from "@/components/offline/message-provider";
import { formatCurrency, formatQuantity } from "@/lib/format";
import { cn } from "@/lib/utils";

/**
 * The dashboard's headline figures.
 *
 * Every number here comes from the server's answer. There is no
 * hardcoded figure anywhere in this file, and there is no comparison
 * against "last month" — the server does not compute one, and a delta
 * invented on the client is a delta nobody can check.
 */

type Stat = {
  title: string;
  value: string;
  note: string;
  icon: LucideIcon;
  tone: "lime" | "green" | "blue" | "amber" | "rose";
  /** Whether the figure is one that needs somebody's attention. */
  attention?: boolean;
};

const tones: Record<Stat["tone"], string> = {
  lime: "bg-signal/25 text-[#546f17] dark:bg-signal/15 dark:text-signal",
  green: "bg-positive/12 text-positive",
  blue: "bg-info/12 text-info",
  amber: "bg-warning/12 text-warning",
  rose: "bg-negative/12 text-negative",
};

export function StatCards() {
  const { t } = useMessages();
  const { data, loading } = useDashboard();

  if (!data) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 8 }, (_, index) => (
          <div
            key={index}
            aria-hidden="true"
            className="h-[132px] animate-pulse rounded-lg border border-line bg-panel"
          />
        ))}
        {loading ? (
          <p className="sr-only" role="status">
            {t("dashboard.loading")}
          </p>
        ) : null}
      </div>
    );
  }

  const stats = data.stats;

  /** The "3 sales" note. */
  const saleCount = (count: number) =>
    t(
      count === 1 ? "dashboard.stats.salesCount.one" : "dashboard.stats.salesCount.many",
      { count: formatQuantity(count) },
    );

  const cards: Stat[] = [
    {
      title: t("dashboard.stats.todaySales"),
      value: formatCurrency(stats.today_sales),
      note: saleCount(stats.today_sales_count),
      icon: ShoppingBag,
      tone: "lime",
    },
    {
      title: t("dashboard.stats.averageSale"),
      value: formatCurrency(stats.today_average_ticket),
      note: t("dashboard.stats.note.perTransaction"),
      icon: ChartNoAxesCombined,
      tone: "green",
    },
    {
      title: t("dashboard.stats.revenueThisMonth"),
      value: formatCurrency(stats.month_sales),
      note: saleCount(stats.month_sales_count),
      icon: Wallet,
      tone: "green",
    },
    {
      title: t("dashboard.stats.outstandingBalance"),
      value: formatCurrency(stats.outstanding_balance),
      note: t("dashboard.stats.note.creditNotRevenue"),
      icon: ChartNoAxesCombined,
      tone: "blue",
    },
    {
      title: t("dashboard.stats.lowStock"),
      value: formatQuantity(stats.low_stock_count),
      note: t("dashboard.stats.note.atOrBelowReorder"),
      icon: TriangleAlert,
      tone: "amber",
      attention: stats.low_stock_count > 0,
    },
    {
      title: t("dashboard.stats.expiringSoon"),
      value: formatQuantity(stats.expiring_soon),
      note: t("dashboard.stats.note.within30Days", {
        count: formatQuantity(stats.expiring_batches),
      }),
      icon: Clock,
      tone: "amber",
      attention: stats.expiring_soon > 0,
    },
    {
      title: t("dashboard.stats.outOfStock"),
      value: formatQuantity(stats.out_of_stock_count),
      note: t("dashboard.stats.note.nothingOnShelf"),
      icon: PackageX,
      tone: "rose",
      attention: stats.out_of_stock_count > 0,
    },
    {
      title: t("dashboard.stats.pendingPurchaseOrders"),
      value: formatQuantity(stats.pending_purchase_orders),
      note: t("dashboard.stats.note.waitingForReview"),
      icon: ClipboardList,
      tone: "blue",
    },
  ];

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map((stat, index) => {
        const Icon = stat.icon;
        const featured = index === 0;

        return (
          <article
            key={stat.title}
            className={cn(
              "rounded-lg border p-4 transition-colors sm:p-[18px]",
              featured
                ? "border-[#173b2a] bg-[#173b2a] text-[#eef3e6] dark:border-[#1f5c3a] dark:bg-[linear-gradient(135deg,#123a26,#0a2517)] dark:shadow-[0_6px_16px_-12px_rgba(74,222,128,0.18)] sm:col-span-2 xl:col-span-1"
                : "border-line bg-panel hover:border-line-strong"
            )}
          >
            <div className="flex items-start justify-between gap-3">
              <h3
                className={cn(
                  "pt-0.5 text-[12.5px] font-medium",
                  featured ? "text-[#b9cfb2]" : "text-subtle"
                )}
              >
                {stat.title}
              </h3>
              <span
                className={cn(
                  "grid size-[30px] shrink-0 place-items-center rounded-sm",
                  featured ? "bg-white/10 text-signal" : tones[stat.tone]
                )}
              >
                <Icon className="size-[15px]" strokeWidth={1.9} />
              </span>
            </div>

            <p
              className={cn(
                "mt-3 leading-none tracking-tight tabular-nums",
                featured
                  ? "font-display text-[38px] font-medium text-[#f3f7ec]"
                  : "text-[26px] font-semibold text-foreground"
              )}
            >
              {stat.value}
            </p>

            <p
              className={cn(
                "mt-3.5 flex items-center gap-1.5 text-[11.5px]",
                featured ? "text-[#a9bca6]" : "text-faint"
              )}
            >
              {stat.attention ? (
                <TriangleAlert
                  className={cn(
                    "size-3.5 shrink-0",
                    featured ? "text-[#f3b4ae]" : "text-warning"
                  )}
                  strokeWidth={2.2}
                  aria-hidden="true"
                />
              ) : null}
              <span>{stat.note}</span>
            </p>
          </article>
        );
      })}
    </div>
  );
}
