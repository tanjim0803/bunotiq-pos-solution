import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

export type StaffStatTone =
  | "positive"
  | "negative"
  | "brand"
  | "warning"
  | "info";

const tileTones: Record<StaffStatTone, string> = {
  positive: "bg-positive/12 text-positive",
  negative: "bg-negative/12 text-negative",
  brand: "bg-brand/12 text-brand-strong",
  warning: "bg-warning/12 text-warning",
  info: "bg-info/12 text-info",
};

type StaffStatProps = {
  label: string;
  value: number | string;
  icon: LucideIcon;
  tone?: StaffStatTone;
  className?: string;
};

export function StaffStat({
  label,
  value,
  icon: Icon,
  tone = "brand",
  className,
}: StaffStatProps) {
  return (
    <div
      className={cn(
        "dash-in flex items-center gap-3.5 rounded-xl border border-line bg-panel p-4",
        className
      )}
    >
      <span
        className={cn(
          "grid size-11 shrink-0 place-items-center rounded-[11px]",
          tileTones[tone]
        )}
      >
        <Icon className="size-[19px]" strokeWidth={1.9} />
      </span>
      <span className="min-w-0">
        <span className="block truncate text-[12.5px] font-medium text-subtle">
          {label}
        </span>
        <span className="mt-1.5 block text-[26px] leading-none font-semibold tracking-tight text-foreground tabular-nums">
          {value}
        </span>
      </span>
    </div>
  );
}
