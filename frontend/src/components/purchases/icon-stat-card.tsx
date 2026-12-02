import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

export type IconStatTone = "positive" | "warning" | "info" | "neutral";

const tileTones: Record<IconStatTone, string> = {
  positive: "bg-positive/12 text-positive",
  warning: "bg-warning/12 text-warning",
  info: "bg-info/12 text-info",
  neutral: "bg-surface-hover text-subtle",
};

const valueTones: Record<IconStatTone, string> = {
  positive: "text-foreground",
  warning: "text-foreground",
  info: "text-foreground",
  neutral: "text-foreground",
};

type IconStatCardProps = {
  label: string;
  value: number | string;
  icon: LucideIcon;
  tone?: IconStatTone;
  active?: boolean;
  onClick?: () => void;
  className?: string;
};

export function IconStatCard({
  label,
  value,
  icon: Icon,
  tone = "positive",
  active = false,
  onClick,
  className,
}: IconStatCardProps) {
  const body = (
    <>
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
        <span
          className={cn(
            "mt-1.5 block text-[26px] leading-none font-semibold tracking-tight tabular-nums",
            valueTones[tone]
          )}
        >
          {value}
        </span>
      </span>
    </>
  );

  const classes = cn(
    "dash-in flex w-full items-center gap-3.5 rounded-xl border p-4 text-left transition-colors outline-none",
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
