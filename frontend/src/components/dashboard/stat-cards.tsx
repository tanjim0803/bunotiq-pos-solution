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
  note: string;
  icon: LucideIcon;
  tone: "lime" | "green" | "blue" | "amber" | "rose";
};

const stats: Stat[] = [
  {
    title: "Today's Sales",
    value: "$4,280",
    delta: "12.5%",
    direction: "up",
    note: "vs yesterday",
    icon: ShoppingBag,
    tone: "lime",
  },
  {
    title: "Total Revenue",
    value: "$128,450",
    delta: "8.2%",
    direction: "up",
    note: "vs last month",
    icon: DollarSign,
    tone: "green",
  },
  {
    title: "Total Purchases",
    value: "$89,320",
    delta: "3.1%",
    direction: "down",
    note: "vs last month",
    icon: ChartNoAxesCombined,
    tone: "blue",
  },
  {
    title: "Total Medicines",
    value: "1,248",
    delta: "5 new",
    direction: "up",
    note: "this month",
    icon: Pill,
    tone: "lime",
  },
  {
    title: "Low Stock",
    value: "23",
    delta: "15%",
    direction: "up",
    note: "needs attention",
    icon: TriangleAlert,
    tone: "amber",
  },
  {
    title: "Expiring Soon",
    value: "18",
    delta: "5%",
    direction: "down",
    note: "vs last week",
    icon: Clock,
    tone: "amber",
  },
  {
    title: "Out of Stock",
    value: "7",
    delta: "2%",
    direction: "up",
    note: "new items",
    icon: PackageX,
    tone: "rose",
  },
  {
    title: "Pending POs",
    value: "5",
    delta: "0%",
    direction: "flat",
    note: "no change",
    icon: ClipboardList,
    tone: "blue",
  },
];

const tones: Record<Stat["tone"], string> = {
  lime: "bg-brand/10 text-brand-strong",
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
        const deltaColor =
          stat.direction === "up"
            ? "text-positive"
            : stat.direction === "down"
              ? "text-negative"
              : "text-muted-foreground";

        return (
          <article
            key={stat.title}
            className="dash-in group rounded-2xl border border-line bg-panel p-4 transition-colors duration-200 hover:border-line-strong hover:bg-panel-raised sm:p-[18px]"
            style={{ animationDelay: `${60 + index * 35}ms` }}
          >
            <div className="flex items-start justify-between gap-3">
              <h3 className="pt-0.5 text-[13px] font-medium text-subtle">
                {stat.title}
              </h3>
              <span
                className={cn(
                  "grid size-[30px] shrink-0 place-items-center rounded-lg",
                  tones[stat.tone]
                )}
              >
                <Icon className="size-[15px]" strokeWidth={1.9} />
              </span>
            </div>

            <p className="mt-3 text-[26px] leading-none font-semibold tracking-tight text-foreground tabular-nums">
              {stat.value}
            </p>

            <p className="mt-3.5 flex items-center gap-1.5 text-[11.5px]">
              <span
                className={cn(
                  "inline-flex items-center gap-0.5 font-medium",
                  deltaColor
                )}
              >
                <DeltaIcon direction={stat.direction} />
                {stat.direction === "up"
                  ? `+${stat.delta}`
                  : stat.direction === "down"
                    ? `-${stat.delta}`
                    : stat.delta}
              </span>
              <span className="text-faint">{stat.note}</span>
            </p>
          </article>
        );
      })}
    </div>
  );
}
