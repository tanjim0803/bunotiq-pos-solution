import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

export type SummaryTone =
  | "brand"
  | "positive"
  | "warning"
  | "negative"
  | "info"
  | "neutral";

const iconTones: Record<SummaryTone, string> = {
  brand: "text-brand-strong",
  positive: "text-positive",
  warning: "text-warning",
  negative: "text-negative",
  info: "text-info",
  neutral: "text-subtle",
};

const valueTones: Record<SummaryTone, string> = {
  brand: "text-foreground",
  positive: "text-positive",
  warning: "text-warning",
  negative: "text-negative",
  info: "text-info",
  neutral: "text-foreground",
};

type SummaryCardProps = {
  label: string;
  value: number | string;
  icon?: LucideIcon;
  tone?: SummaryTone;
  valueTone?: SummaryTone;
  active?: boolean;
  onClick?: () => void;
  className?: string;
};

export function SummaryCard({
  label,
  value,
  icon: Icon,
  tone = "brand",
  valueTone = "neutral",
  active = false,
  onClick,
  className,
}: SummaryCardProps) {
  const body = (
    <>
      <span className="flex items-center gap-2 text-[12.5px] font-medium text-subtle">
        {Icon ? (
          <Icon
            className={cn("size-[15px] shrink-0", iconTones[tone])}
            strokeWidth={1.9}
          />
        ) : null}
        <span className="truncate">{label}</span>
      </span>
      <span
        className={cn(
          "mt-2.5 block text-[26px] leading-none font-semibold tracking-tight tabular-nums",
          valueTones[valueTone]
        )}
      >
        {value}
      </span>
    </>
  );

  const classes = cn(
    "dash-in w-full rounded-xl border p-4 text-left transition-colors outline-none",
    active
      ? "border-brand/45 bg-brand/[0.06] ring-1 ring-brand/15"
      : "border-line bg-panel hover:border-line-strong hover:bg-panel-raised",
    onClick && "cursor-pointer focus-visible:ring-2 focus-visible:ring-brand/40",
    className
  );

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        aria-pressed={active}
        className={classes}
      >
        {body}
      </button>
    );
  }

  return <div className={classes}>{body}</div>;
}
