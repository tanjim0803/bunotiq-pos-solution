import { cn } from "@/lib/utils";

export type CustomerStatTone =
  | "neutral"
  | "positive"
  | "info"
  | "warning"
  | "negative"
  | "brand";

const valueTones: Record<CustomerStatTone, string> = {
  neutral: "text-foreground",
  positive: "text-positive",
  info: "text-info",
  warning: "text-warning",
  negative: "text-negative",
  brand: "text-brand-strong",
};

type CustomerStatProps = {
  label: string;
  value: number | string;
  tone?: CustomerStatTone;
  className?: string;
};

export function CustomerStat({
  label,
  value,
  tone = "neutral",
  className,
}: CustomerStatProps) {
  return (
    <div
      className={cn(
        "dash-in rounded-xl border border-line bg-panel p-5",
        className
      )}
    >
      <p className="text-[12.5px] font-medium text-subtle">{label}</p>
      <p
        className={cn(
          "mt-2.5 text-[24px] leading-none font-semibold tracking-tight tabular-nums",
          valueTones[tone]
        )}
      >
        {value}
      </p>
    </div>
  );
}
