import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

type DetailCardProps = {
  title: string;
  icon?: LucideIcon;
  children: ReactNode;
  className?: string;
  contentClassName?: string;
};

export function DetailCard({
  title,
  icon: Icon,
  children,
  className,
  contentClassName,
}: DetailCardProps) {
  return (
    <section
      className={cn(
        "dash-in overflow-hidden rounded-xl border border-line bg-panel",
        className
      )}
    >
      <header className="flex items-center gap-2.5 border-b border-line px-5 py-3.5">
        {Icon ? (
          <Icon
            className="size-[17px] shrink-0 text-brand-strong"
            strokeWidth={1.9}
          />
        ) : null}
        <h2 className="text-[14px] font-semibold tracking-tight text-strong">
          {title}
        </h2>
      </header>
      <div className={cn("px-5 py-4", contentClassName)}>{children}</div>
    </section>
  );
}

type InfoFieldProps = {
  label: string;
  value: ReactNode;
  className?: string;
};

export function InfoField({ label, value, className }: InfoFieldProps) {
  return (
    <div className={cn("min-w-0", className)}>
      <dt className="text-[11.5px] text-faint">{label}</dt>
      <dd className="mt-1 text-[13px] font-medium break-words text-strong">
        {value}
      </dd>
    </div>
  );
}

type SummaryRowProps = {
  label: string;
  value: ReactNode;
  valueTone?: "neutral" | "positive" | "warning";
  emphasis?: boolean;
};

const summaryValueTones = {
  neutral: "text-strong",
  positive: "text-positive",
  warning: "text-warning",
} as const;

export function SummaryRow({
  label,
  value,
  valueTone = "neutral",
  emphasis = false,
}: SummaryRowProps) {
  return (
    <div
      className={cn(
        "flex items-center justify-between gap-3",
        emphasis && "border-t border-line pt-3"
      )}
    >
      <dt
        className={cn(
          "text-muted-foreground",
          emphasis ? "text-[13px] font-semibold text-strong" : "text-[12.5px]"
        )}
      >
        {label}
      </dt>
      <dd
        className={cn(
          "tabular-nums",
          emphasis
            ? "text-[15px] font-semibold text-strong"
            : cn("text-[13px] font-semibold", summaryValueTones[valueTone])
        )}
      >
        {value}
      </dd>
    </div>
  );
}
