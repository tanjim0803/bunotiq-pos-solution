import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export type StatusTone =
  | "positive"
  | "warning"
  | "negative"
  | "info"
  | "neutral"
  | "brand"
  | "violet";

const tones: Record<StatusTone, string> = {
  positive: "border-positive/25 bg-positive/10 text-positive",
  warning: "border-warning/25 bg-warning/10 text-warning",
  negative: "border-negative/25 bg-negative/10 text-negative",
  info: "border-info/25 bg-info/10 text-info",
  neutral: "border-line-strong/70 bg-surface-hover text-muted-foreground",
  brand: "border-brand/30 bg-brand/10 text-brand-strong",
  violet:
    "border-[#8b5cf6]/30 bg-[#8b5cf6]/10 text-[#7c3aed] dark:text-[#b39dfb]",
};

type StatusBadgeProps = {
  tone?: StatusTone;
  children: ReactNode;
  className?: string;
};

export function StatusBadge({
  tone = "positive",
  children,
  className,
}: StatusBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex h-[22px] items-center justify-center gap-1 rounded-full border px-2.5 text-[10.5px] font-medium whitespace-nowrap",
        tones[tone],
        className
      )}
    >
      {children}
    </span>
  );
}
