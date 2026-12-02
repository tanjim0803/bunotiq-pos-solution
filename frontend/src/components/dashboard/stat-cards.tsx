import {
  ArrowDownRight,
  ArrowUpRight,
  ChartNoAxesCombined,
  ClipboardList,
  Clock,
  DollarSign,
  Minus,
  PackageX,
  Pill,
  ShoppingBag,
  TriangleAlert,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

type Stat = {
  title: string;
  value: string;
  delta: string;
  direction: "up" | "down" | "flat";
  polarity: "good" | "bad" | "neutral";
  note: string;
  icon: LucideIcon;
  tone: "lime" | "green" | "blue" | "amber" | "rose";
};

const stats: Stat[] = [
  {
    title: "Today's sales",
    value: "$4,280",
    delta: "12.5%",
    direction: "up",
    polarity: "good",
    note: "vs yesterday",
    icon: ShoppingBag,
    tone: "lime",
  },
  {
    title: "Revenue this month",
    value: "$128,450",
    delta: "8.2%",
    direction: "up",
    polarity: "good",
    note: "vs last month",
    icon: DollarSign,
    tone: "green",
  },
  {
    title: "Purchases this month",
    value: "$89,320",
    delta: "3.1%",
    direction: "down",
    polarity: "good",
    note: "vs last month",
    icon: ChartNoAxesCombined,
    tone: "blue",
  },
  {
    title: "Medicines listed",
    value: "1,248",
    delta: "5 new",
    direction: "up",
    polarity: "good",
    note: "this month",
    icon: Pill,
    tone: "lime",
  },
  {
    title: "Low stock",
    value: "23",
    delta: "15%",
    direction: "up",
    polarity: "bad",
    note: "needs attention",
    icon: TriangleAlert,
    tone: "amber",
  },
  {
    title: "Expiring soon",
    value: "18",
    delta: "5%",
    direction: "down",
    polarity: "good",
    note: "vs last week",
    icon: Clock,
    tone: "amber",
  },
  {
    title: "Out of stock",
    value: "7",
    delta: "2%",
    direction: "up",
    polarity: "bad",
    note: "new items",
    icon: PackageX,
    tone: "rose",
  },
  {
    title: "Pending purchase orders",
    value: "5",
    delta: "0%",
    direction: "flat",
    polarity: "neutral",
    note: "no change",
    icon: ClipboardList,
    tone: "blue",
  },
];

const tones: Record<Stat["tone"], string> = {
  lime: "bg-signal/25 text-[#546f17] dark:bg-signal/15 dark:text-signal",
  green: "bg-positive/12 text-positive",
  blue: "bg-info/12 text-info",
  amber: "bg-warning/12 text-warning",
  rose: "bg-negative/12 text-negative",
};

function DeltaIcon({ direction }: { direction: Stat["direction"] }) {
  if (direction === "flat") {
    return <Minus className="size-3" strokeWidth={2.4} />;
  }
  if (direction === "down") {
    return <ArrowDownRight className="size-3" strokeWidth={2.4} />;
  }
  return <ArrowUpRight className="size-3" strokeWidth={2.4} />;
}

export function StatCards() {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {stats.map((stat, index) => {
        const Icon = stat.icon;
        const featured = index === 0;
        const deltaClass = featured
          ? stat.polarity === "good"
            ? "text-signal"
            : stat.polarity === "bad"
              ? "text-[#f3b4ae]"
              : "text-[#b9cfb2]"
          : stat.polarity === "good"
            ? "text-positive"
            : stat.polarity === "bad"
              ? "text-negative"
              : "text-muted-foreground";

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

            <p className="mt-3.5 flex items-center gap-1.5 text-[11.5px]">
              <span
                className={cn(
                  "inline-flex items-center gap-0.5 font-medium",
                  deltaClass
                )}
              >
                <DeltaIcon direction={stat.direction} />
                {stat.direction === "up"
                  ? `+${stat.delta}`
                  : stat.direction === "down"
                    ? `-${stat.delta}`
                    : stat.delta}
              </span>
              <span className={featured ? "text-[#a9bca6]" : "text-faint"}>
                {stat.note}
              </span>
            </p>
          </article>
        );
      })}
    </div>
  );
}