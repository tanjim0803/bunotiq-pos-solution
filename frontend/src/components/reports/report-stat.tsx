import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

export type ReportTone =
  | "brand"
  | "positive"
  | "warning"
  | "negative"
  | "info"
  | "violet"
  | "neutral";

const iconStyles: Record<ReportTone, string> = {
  brand: "bg-brand/12 text-brand-strong",
  positive: "bg-positive/12 text-positive",
  warning: "bg-warning/12 text-warning",
  negative: "bg-negative/12 text-negative",
  info: "bg-info/12 text-info",
  violet: "bg-[#8b5cf6]/12 text-[#8b5cf6] dark:text-[#b39dfb]",
  neutral: "bg-surface-hover text-subtle",
};

const valueStyles: Record<ReportTone, string> = {
  brand: "text-foreground",
  positive: "text-positive",
  warning: "text-warning",
  negative: "text-negative",
  info: "text-foreground",
  violet: "text-foreground",
  neutral: "text-foreground",
};

type ReportStatProps = {
  label: string;
  value: number | string;
  icon: LucideIcon;
  tone?: ReportTone;
  valueTone?: ReportTone;
  delay?: number;
};

export function ReportStat({
  label,
  value,
  icon: Icon,
  tone = "brand",
  valueTone = "neutral",
  delay = 0,
}: ReportStatProps) {
  return (
    <article
      className="dash-in flex items-center gap-3.5 rounded-2xl border border-line bg-panel p-4 transition-colors hover:border-line-strong hover:bg-panel-raised"
      style={{ animationDelay: `${delay}ms` }}
    >
      <span
        className={cn(
          "grid size-10 shrink-0 place-items-center rounded-xl",
          iconStyles[tone]
        )}
      >
        <Icon className="size-[18px]" strokeWidth={1.9} />
      </span>

      <div className="min-w-0">
        <p className="truncate text-[12.5px] font-medium text-subtle">
          {label}
        </p>
        <p
          className={cn(
            "mt-1 text-[22px] leading-none font-semibold tracking-tight tabular-nums",
            valueStyles[valueTone]
          )}
        >
          {value}
        </p>
      </div>
    </article>
  );
}
